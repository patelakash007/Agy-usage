#!/usr/bin/env python3
"""
Antigravity CLI (Google AI Pro) Usage & Quota Tracker
- 100% Antigravity CLI only, pure Python stdlib, 0 tokens used.
- Reads live quota via `agy usage --json` and exact token/cache/thinking stats
  from ~/.gemini/antigravity-cli/conversations/*.db + conversation_summaries.db.
- Appends a timestamped row to ~/Agy-usage/history.csv
- Regenerates ~/Agy-usage/report.html (mobile-friendly dashboard)

Usage:
  python3 ~/Agy-usage/check_usage.py
  python3 ~/Agy-usage/check_usage.py --no-log
  python3 ~/Agy-usage/check_usage.py --changelog
  python3 ~/Agy-usage/check_usage.py --paid-inr 489
"""

import argparse
import records
import insights
import dashboard
import math
import csv
import glob
import html
import json
import os
import re
import sqlite3
import statistics
import subprocess
import tempfile
import fcntl
import urllib.request
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_CSV = os.path.join(OUT_DIR, "history.csv")
REPORT_HTML = os.path.join(OUT_DIR, "report.html")
AGY_DIR = os.path.expanduser("~/.gemini/antigravity-cli")

# Reference caps from earlier local calibrations
CAPS = {
    "gemini_5h": 30.00,
    "gemini_weekly": 120.00,
    "3p_5h": 2.22,
    "3p_weekly": 4.45,
}

# Verified API list prices per 1M tokens: (fresh_in, cache_read, output_and_thinking)
# Specific patterns come first; bare slug exact matches handled separately so new models flag cleanly.
MODEL_PRICES = [
    ("gemini-4-neon", (3.00, 0.15, 15.00), "gemini"),
    ("gemini 4 neon", (3.00, 0.15, 15.00), "gemini"),
    ("orchestrator (neon)", (3.00, 0.15, 15.00), "gemini"),
    ("gemini-pro-orchestrator-neon", (3.00, 0.15, 15.00), "gemini"),
    ("gemini-4-hydrogen", (1.50, 0.075, 7.50), "gemini"),
    ("gemini 4 hydrogen", (1.50, 0.075, 7.50), "gemini"),
    ("gemini-flash-worker", (1.50, 0.075, 7.50), "gemini"),
    ("gemini-4-carbon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini 4 carbon", (4.00, 0.20, 20.00), "gemini"),
    ("orchestrator (carbon)", (4.00, 0.20, 20.00), "gemini"),
    ("gemini-4-argon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini 4 argon", (4.00, 0.20, 20.00), "gemini"),
    ("orchestrator (argon)", (4.00, 0.20, 20.00), "gemini"),
    ("gemini-pro-orchestrator-argon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini-3.8-flash", (0.50, 0.05, 3.00), "gemini"),
    ("gemini 3.8 flash", (0.50, 0.05, 3.00), "gemini"),
    ("gemini-3.5-flash-lite", (0.10, 0.01, 0.40), "gemini"),
    ("gemini 3.5 flash lite", (0.10, 0.01, 0.40), "gemini"),
    ("claude opus 5.5", (4.00, 0.20, 20.00), "3p"),
    ("claude-opus-5-5", (4.00, 0.20, 20.00), "3p"),
    ("claude sonnet 5.5", (2.00, 0.10, 10.00), "3p"),
    ("claude-sonnet-5-5", (2.00, 0.10, 10.00), "3p"),
    ("gpt-oss-120b", (0.15, 0.015, 0.60), "3p"),
]

EXACT_SLUG_PRICES = {
    "gemini-pro-orchestrator": ((4.00, 0.20, 20.00), "gemini"),
}

# Fallback model enum -> (label, slug) for steps-only calls (e.g. context compaction)
# Dynamic mappings learned from gen_metadata take priority over this fallback table.
MODEL_ENUM_FALLBACK = {
    342: ("GPT-OSS 120B (Medium)", "gpt-oss-120b-medium"),
    1198: ("Gemini 3.5 Flash Lite", "gemini-3.5-flash-lite"),
    1318: ("Gemini 3.8 Flash (High)", "gemini-3.8-flash-n"),
    1401: ("Claude Opus 5.5 (Medium)", "claude-opus-5-5-medium"),
    1402: ("Claude Opus 5.5 (High)", "claude-opus-5-5-high"),
    1403: ("Claude Sonnet 5.5 (Low)", "claude-sonnet-5-5-low"),
    1404: ("Claude Sonnet 5.5 (Medium)", "claude-sonnet-5-5-medium"),
    1418: ("Gemini 4 Argon (Medium)", "gemini-4-argon-trial"),
    1437: ("Gemini 4 Carbon (Medium)", "gemini-4-carbon"),
    1525: ("Gemini 4 Hydrogen (High)", "gemini-4-hydrogen"),
    1526: ("Gemini 4 Hydrogen (Medium)", "gemini-4-hydrogen"),
    1527: ("Gemini 4 Hydrogen (Low)", "gemini-4-hydrogen"),
    1530: ("Gemini 4 Hydrogen (High)", "gemini-4-hydrogen-tiered-high"),
    1531: ("Gemini 4 Hydrogen (XHigh)", "gemini-4-hydrogen-tiered-xhigh"),
    1532: ("Gemini 4 Neon (High)", "gemini-4-neon"),
    1533: ("Gemini 4 Neon (Medium)", "gemini-4-neon"),
    1535: ("Gemini 4 Neon (XHigh)", "gemini-4-neon"),
    1537: ("Orchestrator (Neon)", "gemini-pro-orchestrator-neon"),
    1667: ("Orchestrator (Carbon)", "gemini-pro-orchestrator"),
    1669: ("Gemini 4 Hydrogen (Orchestrator)", "gemini-flash-worker-agy"),
    1681: ("Orchestrator (Argon)", "gemini-pro-orchestrator-argon"),
}


def get_model_price_and_pool(label, slug):
    key = f"{label} {slug}".lower()
    for pat, rates, pool in MODEL_PRICES:
        if pat.startswith("claude"):
            if not re.search(r"\b" + re.escape(pat) + r"(?![\w.]|-[0-9])", key):
                continue
        if pat in key:
            return rates, pool, True
    slug_l = (slug or "").strip().lower()
    if slug_l in EXACT_SLUG_PRICES:
        rates, pool = EXACT_SLUG_PRICES[slug_l]
        return rates, pool, True
    pool = "3p" if any(k in key for k in ("claude", "gpt", "opus", "sonnet", "haiku")) else "gemini"
    return (3.00, 0.15, 15.00), pool, False


# --- Minimal Protobuf Wire Decoder (stdlib only) ---
def _read_varint(buf, i):
    shift = 0
    val = 0
    n = len(buf)
    while i < n:
        b = buf[i]
        i += 1
        if shift == 63 and b > 1:
            raise ValueError("protobuf varint exceeds 64 bits")
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, i
        shift += 7
    raise ValueError("unexpected EOF in varint")


def _decode_shallow(buf):
    i = 0
    n = len(buf)
    res = []
    while i < n:
        tag, i = _read_varint(buf, i)
        fn = tag >> 3
        if not 1 <= fn < 2**29:
            raise ValueError("invalid protobuf field number")
        wt = tag & 7
        if wt == 0:
            v, i = _read_varint(buf, i)
            res.append((fn, "v", v))
        elif wt == 1:
            if i + 8 > n:
                raise ValueError("truncated protobuf field")
            res.append((fn, "f64", buf[i : i + 8]))
            i += 8
        elif wt == 2:
            ln, i = _read_varint(buf, i)
            if i + ln > n:
                raise ValueError("truncated protobuf field")
            res.append((fn, "b", buf[i : i + ln]))
            i += ln
        elif wt == 5:
            if i + 4 > n:
                raise ValueError("truncated protobuf field")
            res.append((fn, "f32", buf[i : i + 4]))
            i += 4
        else:
            raise ValueError("unsupported protobuf wire type")
    return res


def _parse_pb_ts(buf):
    sec = 0
    nanos = 0
    for fn, wt, v in _decode_shallow(buf):
        if fn == 1 and wt == "v":
            sec = v
        elif fn == 2 and wt == "v":
            nanos = v
    return sec + nanos / 1e9 if sec else None


# --- Live CLI Queries (0 tokens) ---
def get_agy_version():
    try:
        out = subprocess.run(
            ["agy", "--version"], capture_output=True, text=True, timeout=15
        ).stdout
        for line in reversed(out.splitlines()):
            line = line.strip()
            if re.match(r"^\d+\.\d+\.\d+", line):
                return line
    except Exception:
        pass
    return "unknown"


def get_live_quota():
    data = {
        "gemini_5h": None,
        "gemini_5h_reset": "",
        "gemini_weekly": None,
        "gemini_weekly_reset": "",
        "3p_5h": None,
        "3p_5h_reset": "",
        "3p_weekly": None,
        "3p_weekly_reset": "",
        "gemini_models_desc": "",
        "3p_models_desc": "",
        "extra_groups": [],
        "ok": False,
    }
    try:
        proc = subprocess.run(
            ["agy", "usage", "--json"], capture_output=True, text=True, timeout=25
        )
        if proc.returncode != 0:
            return data
        raw = proc.stdout
        idx = raw.find("{")
        if idx < 0:
            return data
        payload = json.loads(raw[idx:])
        groups = payload.get("command", {}).get("data", {}).get("groups", [])
        readings = {}
        for g in groups:
            gname = g.get("name", "")
            gdesc = g.get("description", "")
            gname_l = gname.lower()
            if "gemini" in gname_l:
                data["gemini_models_desc"] = gdesc
            elif "claude" in gname_l or "gpt" in gname_l or "3p" in gname_l:
                data["3p_models_desc"] = gdesc
            else:
                data["extra_groups"].append(gname)
            for b in g.get("buckets", []):
                bid = b.get("id", "")
                key = bid.replace("-", "_")
                if key not in CAPS:
                    continue
                raw_frac = b.get("remaining_fraction")
                if key in readings or isinstance(raw_frac, bool):
                    return data
                frac = float(raw_frac)
                if not 0 <= frac <= 1:
                    return data
                readings[key] = frac
                readings[key + "_reset"] = b.get("reset_time") or ""
        if CAPS.keys() <= readings.keys():
            data.update(readings)
            data["ok"] = True
    except Exception:
        pass
    return data


def check_remote_changelog():
    url = "https://antigravity.google/docs/changelog.md"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AgyUsage/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            text = resp.read().decode("utf-8", "replace")
        headings = [ln.strip() for ln in text.splitlines() if ln.startswith("## ")][:5]
        return headings
    except Exception as e:
        return [f"Error fetching changelog: {e}"]


# --- Local DB Scanner ---
def load_conversation_meta():
    meta = {}
    meta_error = None
    dbp = os.path.join(AGY_DIR, "conversation_summaries.db")
    if not os.path.exists(dbp):
        return meta, meta_error
    try:
        with closing(sqlite3.connect(f"file:{dbp}?mode=ro", uri=True)) as conn:
            for cid, title, pid, depth, aname, lmt in conn.execute(
                "SELECT conversation_id, title, parent_conversation_id, nesting_depth, agent_name, last_modified_time FROM conversation_summaries"
            ):
                meta[cid] = {
                    "title": title or "",
                    "parent_id": pid or "",
                    "nesting_depth": int(depth or 0),
                    "agent_name": aname or "",
                    "last_modified": lmt or "",
                }
    except Exception as e:
        meta_error = str(e)
    return meta, meta_error


def _build_call_record(ts, cid, is_sub, label, slug, u_v, ctx_used=0):
    in_t = int(u_v.get(2, 0))
    out_t = int(u_v.get(3, 0))
    ca_t = int(u_v.get(5, 0))
    th_t = int(u_v.get(9, 0))
    vi_t = int(u_v.get(10, 0))
    if in_t + ca_t + out_t == 0:
        return None
    # Total output is authoritative when the optional split is incomplete.
    if th_t + vi_t != out_t:
        if 9 not in u_v and 10 in u_v:
            th_t = max(0, out_t - vi_t)
        th_t = min(th_t, out_t)
        vi_t = out_t - th_t

    model_name = label or slug or "Unknown Model"
    (r_in, r_ca, r_out), pool, known_price = get_model_price_and_pool(label, slug)
    cost_fresh = (in_t * r_in) / 1_000_000.0
    cost_cache = (ca_t * r_ca) / 1_000_000.0
    cost_thinking = (th_t * r_out) / 1_000_000.0
    cost_visible = (vi_t * r_out) / 1_000_000.0
    cost_cached = cost_fresh + cost_cache + cost_thinking + cost_visible
    cost_uncached = ((in_t + ca_t) * r_in + out_t * r_out) / 1_000_000.0

    return {
        "ts": ts,
        "cid": cid,
        "is_sub": is_sub,
        "model": model_name,
        "slug": slug,
        "pool": pool,
        "known_price": known_price,
        "fresh_in": in_t,
        "cache_read": ca_t,
        "out": out_t,
        "thinking": th_t,
        "visible": vi_t,
        "total": in_t + ca_t + out_t,
        "cost": cost_cached,
        "cost_fresh": cost_fresh,
        "cost_cache": cost_cache,
        "cost_thinking": cost_thinking,
        "cost_visible": cost_visible,
        "cost_uncached": cost_uncached,
        "ctx_used": ctx_used,
        "rates": (r_in, r_ca, r_out),
        "timed": False,
    }


def scan_all_calls(conv_meta):
    calls = []
    seen_resp = set()
    seen_unkeyed = Counter()
    enum_to_model = {}
    step_usage_candidates = []
    scan_diag = {
        "db_errors": 0,
        "row_errors": 0,
        "skipped_zero_tok": 0,
        "steps_only_calls": 0,
    }
    db_files = sorted(glob.glob(os.path.join(AGY_DIR, "conversations", "*.db")))

    for dbp in db_files:
        cid = os.path.basename(dbp)[:-3]
        fallback_ts = os.path.getmtime(dbp)
        is_sub = bool(conv_meta.get(cid, {}).get("parent_id"))
        try:
            with closing(sqlite3.connect(f"file:{dbp}?mode=ro", uri=True)) as conn:
                resp_ts = {}
                step_ts_list = []
                for idx, meta in conn.execute(
                    "SELECT idx, metadata FROM steps WHERE metadata IS NOT NULL ORDER BY idx"
                ):
                    try:
                        m = _decode_shallow(meta)
                        ts = None
                        rid = None
                        u_blob = None
                        for fn, wt, v in m:
                            if fn == 1 and wt == "b" and ts is None:
                                ts = _parse_pb_ts(v)
                            elif fn == 7 and wt == "b":
                                t7 = _parse_pb_ts(v)
                                if t7:
                                    ts = t7
                            elif fn == 35 and wt == "b":
                                rid = v.decode("utf-8", "replace")
                            elif fn == 9 and wt == "b":
                                u_blob = v
                                if not rid:
                                    for ufn, uwt, uv in _decode_shallow(v):
                                        if ufn == 7 and uwt == "b":
                                            rid = uv.decode("utf-8", "replace")
                        if rid and ts:
                            resp_ts[rid] = ts
                        if u_blob and ts:
                            step_ts_list.append(ts)
                        if u_blob:
                            step_usage_candidates.append(
                                (cid, is_sub, ts or fallback_ts, rid or "", u_blob, bool(ts))
                            )
                    except Exception:
                        scan_diag["row_errors"] += 1

                gm_rows = conn.execute(
                    "SELECT idx, data FROM gen_metadata ORDER BY idx"
                ).fetchall()

            for gidx, data in gm_rows:
                try:
                    top = _decode_shallow(data)
                    f1 = [v for fn, wt, v in top if fn == 1 and wt == "b"]
                    if not f1:
                        continue
                    inner = _decode_shallow(f1[0])
                    slug = ""
                    label = ""
                    u_blob = None
                    ctx_used = 0
                    for ifn, iwt, iv in inner:
                        if ifn == 4 and iwt == "b":
                            u_blob = iv
                        elif ifn == 19 and iwt == "b":
                            slug = iv.decode("utf-8", "replace")
                        elif ifn == 21 and iwt == "b":
                            label = iv.decode("utf-8", "replace")
                        elif ifn == 9 and iwt == "b":
                            for cfn, cwt, cv in _decode_shallow(iv):
                                if cfn == 10 and cwt == "b":
                                    for kfn, kwt, kv in _decode_shallow(cv):
                                        if kfn == 1 and kwt == "v":
                                            ctx_used = kv
                    if not u_blob:
                        continue
                    u_v = {}
                    rid = ""
                    for ufn, uwt, uv in _decode_shallow(u_blob):
                        if uwt == "v":
                            u_v[ufn] = uv
                        elif ufn == 7 and uwt == "b":
                            rid = uv.decode("utf-8", "replace")

                    eid = u_v.get(1)
                    if eid and (label or slug):
                        prev_m = enum_to_model.get(eid)
                        if not prev_m or (slug and not prev_m[1]):
                            enum_to_model[eid] = (label, slug)

                    in_t = int(u_v.get(2, 0))
                    out_t = int(u_v.get(3, 0))
                    ca_t = int(u_v.get(5, 0))
                    if in_t + ca_t + out_t == 0:
                        scan_diag["skipped_zero_tok"] += 1
                        continue

                    if rid and rid in seen_resp:
                        continue
                    if rid:
                        seen_resp.add(rid)
                    else:
                        sig = (cid, eid, in_t, out_t, ca_t, int(u_v.get(9, 0)), int(u_v.get(10, 0)))
                        seen_unkeyed[sig] += 1

                    ts = resp_ts.get(rid)
                    if not ts and len(step_ts_list) == len(gm_rows) and gidx < len(step_ts_list):
                        ts = step_ts_list[gidx]
                    if not ts:
                        ts = fallback_ts

                    rec = _build_call_record(ts, cid, is_sub, label, slug, u_v, ctx_used=ctx_used)
                    if rec:
                        rec["timed"] = bool(resp_ts.get(rid))
                        calls.append(rec)
                except Exception:
                    scan_diag["row_errors"] += 1
        except Exception:
            scan_diag["db_errors"] += 1

    # Capture real billed calls recorded only in steps.metadata (e.g. context compaction steps)
    for cid, is_sub, ts, rid, u_blob, timed in step_usage_candidates:
        try:
            u_v = {}
            for ufn, uwt, uv in _decode_shallow(u_blob):
                if uwt == "v":
                    u_v[ufn] = uv
                elif ufn == 7 and uwt == "b" and not rid:
                    rid = uv.decode("utf-8", "replace")
            if rid and rid in seen_resp:
                continue
            in_t = int(u_v.get(2, 0))
            out_t = int(u_v.get(3, 0))
            ca_t = int(u_v.get(5, 0))
            if in_t + ca_t + out_t == 0:
                continue
            eid = u_v.get(1)
            if not rid:
                sig = (cid, eid, in_t, out_t, ca_t, int(u_v.get(9, 0)), int(u_v.get(10, 0)))
                if seen_unkeyed[sig] > 0:
                    seen_unkeyed[sig] -= 1
                    continue
            else:
                seen_resp.add(rid)
            label, slug = enum_to_model.get(eid) or MODEL_ENUM_FALLBACK.get(eid) or (
                f"Model #{eid}" if eid else "Unknown Model",
                "",
            )
            rec = _build_call_record(ts, cid, is_sub, label, slug, u_v)
            if rec:
                rec["timed"] = timed
                calls.append(rec)
                scan_diag["steps_only_calls"] += 1
        except Exception:
            scan_diag["row_errors"] += 1

    calls.sort(key=lambda x: x["ts"])
    return calls, len(db_files), scan_diag


def agg(calls):
    s = {
        "calls": len(calls),
        "chats": len({c["cid"] for c in calls}),
        "fresh_in": sum(c["fresh_in"] for c in calls),
        "cache_read": sum(c["cache_read"] for c in calls),
        "out": sum(c["out"] for c in calls),
        "thinking": sum(c["thinking"] for c in calls),
        "visible": sum(c["visible"] for c in calls),
        "total": sum(c["total"] for c in calls),
        "cost": sum(c["cost"] for c in calls),
        "cost_fresh": sum(c["cost_fresh"] for c in calls),
        "cost_cache": sum(c["cost_cache"] for c in calls),
        "cost_thinking": sum(c["cost_thinking"] for c in calls),
        "cost_visible": sum(c["cost_visible"] for c in calls),
        "cost_uncached": sum(c["cost_uncached"] for c in calls),
        "gemini_cost": sum(c["cost"] for c in calls if c["pool"] == "gemini"),
        "3p_cost": sum(c["cost"] for c in calls if c["pool"] == "3p"),
    }
    tot_in = s["fresh_in"] + s["cache_read"]
    s["total_in"] = tot_in
    s["cache_hit_pct"] = (s["cache_read"] / tot_in * 100.0) if tot_in else 0.0
    s["thinking_pct"] = (s["thinking"] / s["out"] * 100.0) if s["out"] else 0.0
    s["cache_saved"] = max(0.0, s["cost_uncached"] - s["cost"])
    return s


def sliding_peak(calls, window_sec, pool_filter="gemini"):
    filtered = [c for c in calls if (pool_filter is None or c["pool"] == pool_filter)]
    best = {"cost": 0.0, "tokens": 0, "calls": 0, "start": None, "end": None}
    j = 0
    cur_cost = 0.0
    cur_tok = 0
    for i, c in enumerate(filtered):
        cur_cost += c["cost"]
        cur_tok += c["total"]
        while filtered[j]["ts"] <= c["ts"] - window_sec:
            cur_cost -= filtered[j]["cost"]
            cur_tok -= filtered[j]["total"]
            j += 1
        if cur_cost > best["cost"]:
            best = {
                "cost": cur_cost,
                "tokens": cur_tok,
                "calls": i - j + 1,
                "start": filtered[j]["ts"],
                "end": c["ts"],
            }
    return best


def parse_iso_utc(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def fmt_num(n):
    if n >= 1_000_000_000:
        return f"{n/1e9:.2f}B"
    if n >= 1_000_000:
        return f"{n/1e6:.2f}M"
    if n >= 1_000:
        return f"{n/1e3:.1f}K"
    return f"{int(n):,d}"


def fmt_local(ts):
    if not ts:
        return "—"
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().strftime("%b %d, %H:%M")


def fmt_reset(iso_str, now_ts, rem_frac=None):
    ts = parse_iso_utc(iso_str)
    if not ts:
        if rem_frac is not None and rem_frac >= 0.9999:
            return "Full (idle)"
        return "—"
    dt = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone()
    rem = max(0, int(ts - now_ts))
    days, rem = divmod(rem, 86400)
    hrs, rem = divmod(rem, 3600)
    mins = rem // 60
    if days > 0:
        rel = f"in {days}d {hrs}h"
    elif hrs > 0:
        rel = f"in {hrs}h {mins}m"
    else:
        rel = f"in {mins}m"
    return f"{dt.strftime('%b %d, %H:%M')} ({rel})"


# --- History CSV Logging & Diff ---
CSV_FIELDS = [
    "timestamp_local",
    "cli_version",
    "gemini_5h_rem",
    "gemini_weekly_rem",
    "gemini_5h_reset",
    "gemini_weekly_reset",
    "3p_5h_rem",
    "3p_weekly_rem",
    "3p_5h_reset",
    "3p_weekly_reset",
    "lifetime_calls",
    "lifetime_total_tokens",
    "lifetime_fresh_in",
    "lifetime_cache_read",
    "lifetime_cache_hit_pct",
    "lifetime_output",
    "lifetime_thinking",
    "lifetime_thinking_pct",
    "lifetime_api_usd",
    "lifetime_gemini_usd",
    "lifetime_3p_usd",
    "last_5h_tokens",
    "last_5h_usd",
    "last_7d_tokens",
    "last_7d_usd",
    "last_7d_cache_hit_pct",
    "last_30d_tokens",
    "last_30d_usd",
    "gemini_models",
    "3p_models",
    "rate_id", "quality", "source", "alerts", "model_ids",
    "gemini_cache_usd", "3p_cache_usd", "gemini_discount_usd", "3p_discount_usd",
]


def load_history():
    if not os.path.exists(HISTORY_CSV):
        return []
    with open(HISTORY_CSV, "r", newline="") as f:
        return list(csv.DictReader(f))


def append_history(row):
    directory = os.path.dirname(os.path.abspath(HISTORY_CSV))
    # Keep the lock on a stable inode while replacing the CSV.
    with open(HISTORY_CSV + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        fields = list(CSV_FIELDS)
        rows = []
        if os.path.exists(HISTORY_CSV):
            with open(HISTORY_CSV, newline="", encoding="utf-8") as src:
                reader = csv.DictReader(src, strict=True)
                old = reader.fieldnames or []
                if len(set(old)) != len(old):
                    raise ValueError("Duplicate history columns")
                fields.extend(k for k in old if k not in fields)
                rows = list(reader)
        with tempfile.NamedTemporaryFile(mode="w", dir=directory, newline="",
                                         encoding="utf-8", delete=False) as tmp:
            try:
                writer = csv.DictWriter(tmp, fieldnames=fields, lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
                writer.writerow(row)
                tmp.flush()
                os.fsync(tmp.fileno())
                os.replace(tmp.name, HISTORY_CSV)
            finally:
                if os.path.exists(tmp.name):
                    os.unlink(tmp.name)


def _parse_pool_models(desc):
    if not desc:
        return set()
    s = desc.split(":", 1)[1] if ":" in desc else desc
    return {m.strip() for m in s.split(",") if m.strip()}


def _safe_float(val):
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _check_pool_window(
    notes,
    pool_label,
    prev,
    cur,
    k_5h,
    k_wk,
    k_5h_rst,
    k_wk_rst,
    k_loc_usd,
    cap_5h,
    cap_wk,
    allow_idle_5h_start=False,
):
    alert = False
    verified = False
    p5 = _safe_float(prev.get(k_5h))
    c5 = _safe_float(cur.get(k_5h))
    pw = _safe_float(prev.get(k_wk))
    cw = _safe_float(cur.get(k_wk))
    if p5 is None or c5 is None or pw is None or cw is None:
        return alert, verified

    pr_wk = prev.get(k_wk_rst, "")
    cr_wk = cur.get(k_wk_rst, "")
    pr_5h = prev.get(k_5h_rst, "")
    cr_5h = cur.get(k_5h_rst, "")
    same_week = bool(pr_wk and cr_wk and pr_wk == cr_wk)

    same_5h = bool(pr_5h and cr_5h and pr_5h == cr_5h)
    started_fresh_5h = allow_idle_5h_start and records.idle_start(prev, cur)
    same_short = same_5h or started_fresh_5h
    p_loc = _safe_float(prev.get(k_loc_usd))
    c_loc = _safe_float(cur.get(k_loc_usd))
    if p_loc is not None and c_loc is not None and c_loc < p_loc:
        notes.append(f"{pool_label} local cost fell since the last scan. Skipping this comparison.")
        return True, False
    exhausted = []
    if c5 <= 0:
        exhausted.append("five-hour")
        same_short = False
    if cw <= 0:
        exhausted.append("weekly")
        same_week = False
    if exhausted:
        notes.append(f"{pool_label} {' and '.join(exhausted)} quota reached zero. "
                     "Excluded the exhausted meter from the estimate.")
    if not (same_week and same_short):
        for valid, name, diff, remaining, cap in (
                (same_week, "weekly", pw - cw, cw, cap_wk), (same_short, "five-hour", p5 - c5, c5, cap_5h)):
            if valid and diff < -1e-6:
                notes.append(f"{pool_label} {name} quota increased within the same window — possible early reset or adjustment. Skipped limit comparison.")
                continue
            # Use the same minimum dollar movement as the paired check.
            if valid and remaining > 0 and diff * cap >= .005 * cap_5h - 1e-9 and p_loc is not None and c_loc is not None:
                delta = c_loc - p_loc
                if delta >= .05 - 1e-9:
                    estimate = delta / diff
                    alert = abs(estimate / cap - 1) > .08
                    notes.append(
                        f"{pool_label} {name} only · implied ${estimate:.2f} vs ${cap:g} reference. "
                        + ("Possible Cloud Agent usage, meter lag, or pricing/limit difference." if alert else "Matches the reference.")
                    )
        return alert, verified

    d5 = p5 - c5
    dw = pw - cw
    exp_ratio = cap_wk / cap_5h

    # Remaining quota increased inside the same window — treat as early reset or adjustment, not a cut.
    if d5 < -1e-6 or dw < -1e-6:
        notes.append(
            f"{pool_label} remaining quota increased within the same window — possible early reset or quota adjustment. Skipped limit comparison."
        )
        return False, False

    if (p_loc is not None and c_loc is not None and abs(d5) < 1e-8 and abs(dw) < 1e-8
            and c_loc - p_loc >= max(.05, .005 * cap_5h) - 1e-9):
        notes.append(f"{pool_label} phone usage rose by ${c_loc-p_loc:.2f} while both meters stayed flat. "
                     "Likely a delayed quota update — check again later.")
        return True, False

    # Guard against one-sided drains (extreme ratio shifts)
    if d5 > 0.002 and dw <= 0.0001:
        notes.append(
            f"{pool_label} 5h meter dropped {d5*100:.2f}% while weekly barely moved (usually {exp_ratio:.2f}:1) — possible temporary meter sync delay, Cloud Agent usage, or ratio shift."
        )
        return True, False
    if dw > 0.001 and d5 <= 0.0005:
        notes.append(
            f"{pool_label} weekly meter dropped {dw*100:.2f}% while 5h barely moved (usually {exp_ratio:.2f}:1) — possible temporary meter sync delay, Cloud Agent usage, or ratio shift."
        )
        return True, False

    if d5 > 0.001 and dw > 0.0002:
        ratio = d5 / dw
        if abs(ratio - exp_ratio) > 0.25:
            notes.append(
                f"{pool_label} 5h vs weekly ratio was {ratio:.2f}:1 (usually {exp_ratio:.2f}:1) — single checks can reflect temporary meter lag or Cloud Agent usage."
            )
            alert = True
        else:
            notes.append(
                f"{pool_label} usage ratio matched ({ratio:.2f}:1) — 5h fell {d5*100:.2f}% and weekly fell {dw*100:.2f}%."
            )

        pool = k_5h.split("_")[0]
        off_dev = (
            p_loc is not None and c_loc is not None
            and records._off_device((d5, dw, c_loc - p_loc), pool)
            and (d5 * cap_5h >= 0.05 or c_loc - p_loc < 1e-6)
        )
        if off_dev:
            notes.append(
                f"{pool_label} live meter dropped ~${d5 * cap_5h:.2f} with ~${c_loc - p_loc:.2f} on this phone — likely Cloud Agent or other-device usage."
            )
            alert = True
        elif not alert and (p_loc is None or c_loc is None or d5 < .005 - 1e-9 or c_loc-p_loc < .05 - 1e-9):
            notes.append(f"{pool_label} needs a bit more phone usage in this window to estimate dollar limits.")
        # Compare the two dollar limits separately, even when the ratio matches.
        if not off_dev and p_loc is not None and c_loc is not None and d5 >= 0.005 - 1e-9:
            d_loc = c_loc - p_loc
            live_5h_usd = d5 * cap_5h
            if d_loc >= 0.05 - 1e-9:
                implied_5h = d_loc / d5
                implied_wk = d_loc / dw
                rel_diff = (implied_5h - cap_5h) / cap_5h
                weekly_diff = implied_wk / cap_wk - 1
                # Test how far the two meters depart from the assumed cache price.
                read = insights.delta(prev, cur, pool+"_cache_usd")
                saved = insights.delta(prev, cur, pool+"_discount_usd")
                if read is not None and saved is not None and read >= .05 and saved > 0:
                    extra = live_5h_usd - d_loc
                    if abs(live_5h_usd-dw*cap_wk) < .02*live_5h_usd and abs(extra) > max(.03, .20*read):
                        discount = (saved-extra)/(saved+read)
                        if 0 <= discount <= 1:
                            notes.append(f"{pool_label} cache check · if only the cache discount changed, the meters "
                                         f"would imply {discount:.1%} off versus {saved/(saved+read):.1%} assumed. "
                                         "Cloud Agent usage or different limits can produce the same gap.")
                            alert = True
                if abs(rel_diff) <= 0.08 and abs(weekly_diff) > 0.08:
                    notes.append(f"{pool_label} implied weekly cap (${implied_wk:.2f}) differed from ${cap_wk:g} — check again before concluding a change.")
                    alert = True
                elif rel_diff < -0.08:
                    gap = live_5h_usd - d_loc
                    notes.append(
                        f"{pool_label} quota dropped more than phone logs explain (live -${live_5h_usd:.2f} vs phone +${d_loc:.2f}, gap ${gap:.2f}; "
                        f"implied ~${implied_5h:.2f}/5h · ~${implied_wk:.2f}/wk vs ${cap_5h:g}/${cap_wk:g}) — possible Cloud Agent / other-device usage, meter lag, or reduced limits."
                    )
                    alert = True
                elif rel_diff > 0.08:
                    notes.append(
                        f"{pool_label} phone usage (${d_loc:.2f}) exceeded live meter drop (${live_5h_usd:.2f}) "
                        f"(implied ~${implied_5h:.2f}/5h · ~${implied_wk:.2f}/wk vs ${cap_5h:g}/${cap_wk:g}) — possible temporary meter sync delay, increased limits, or rate difference."
                    )
                    alert = True
                elif not alert:
                    verified = True
                    notes.append(
                        f"{pool_label} limits match reference: ~${implied_5h:.2f}/5h · ~${implied_wk:.2f}/wk (phone +${d_loc:.2f} vs live -${live_5h_usd:.2f})."
                    )
            elif live_5h_usd >= 0.25:
                notes.append(
                    f"{pool_label} live meter dropped ~${live_5h_usd:.2f} with ~${d_loc:.2f} on this phone — likely Cloud Agent or other-device usage."
                )
                alert = True
    return alert, verified


def detect_changes(
    prev,
    cur,
    unknown_models=None,
    quota=None,
    logged=True,
    history=None,
    scan_diag=None,
    meta_error=None,
):
    notes = []
    has_alert = False
    quota_ok = bool(quota and quota.get("ok"))

    if not quota_ok:
        notes.append("Live quota missing or incomplete (`agy usage --json` unavailable) — could not verify live caps.")
        has_alert = True
    elif quota.get("extra_groups"):
        notes.append("New quota pool detected: " + ", ".join(quota["extra_groups"]))
        has_alert = True

    if meta_error:
        notes.append(f"Warning: could not read conversation_summaries.db ({meta_error}).")
        has_alert = True
    if scan_diag:
        if scan_diag.get("db_errors"):
            notes.append(f"Warning: {scan_diag['db_errors']} local conversation DB(s) failed to open/read.")
            has_alert = True
        if scan_diag.get("row_errors"):
            notes.append(f"Warning: {scan_diag['row_errors']} protobuf row(s) failed to decode.")
            has_alert = True

    if unknown_models:
        notes.append(
            "New unpriced model(s) seen in DBs (using Est. rate): "
            + ", ".join(sorted(unknown_models))
        )
        has_alert = True

    if not prev:
        if logged:
            notes.append("First baseline snapshot recorded in history.csv.")
        else:
            notes.append("No previous snapshot in history.csv yet (run without --no-log to save a baseline).")
        return notes, has_alert, []

    if prev.get("cli_version") and cur.get("cli_version") and prev.get("cli_version") != cur.get("cli_version"):
        notes.append(f"CLI version updated: {prev.get('cli_version')} -> {cur.get('cli_version')}")
        has_alert = True

    for key, label in (("gemini_models", "Gemini pool"), ("3p_models", "Claude/GPT pool")):
        if prev.get(key) and cur.get(key) and prev.get(key) != cur.get(key):
            old_m = _parse_pool_models(prev.get(key, ""))
            new_m = _parse_pool_models(cur.get(key, ""))
            added = sorted(new_m - old_m)
            removed = sorted(old_m - new_m)
            parts = []
            if added:
                parts.append("added: " + ", ".join(added))
            if removed:
                parts.append("removed: " + ", ".join(removed))
            notes.append(f"{label} models changed ({'; '.join(parts) or 'description updated'})")
            has_alert = True

    # Cache regression checks: rolling 7d (fast detection) + baseline drift (prevents boiling-frog dilution)
    cur_7d_cache = _safe_float(cur.get("last_7d_cache_hit_pct"))
    prev_7d_cache = _safe_float(prev.get("last_7d_cache_hit_pct"))
    cur_life_cache = _safe_float(cur.get("lifetime_cache_hit_pct"))
    cur_7d_tok = _safe_float(cur.get("last_7d_tokens")) or 0.0

    if cur_7d_cache is not None and cur_7d_tok >= 1_000_000:
        if prev_7d_cache is not None and abs(cur_7d_cache - prev_7d_cache) >= 5.0:
            notes.append(
                f"Rolling 7d cache hit rate shifted by {cur_7d_cache - prev_7d_cache:+.2f} pts (now {cur_7d_cache:.1f}%)"
            )
            has_alert = True
        elif cur_life_cache is not None and (cur_life_cache - cur_7d_cache) >= 6.0:
            notes.append(
                f"Rolling 7d cache hit rate ({cur_7d_cache:.1f}%) dropped {cur_life_cache - cur_7d_cache:.1f} pts below lifetime avg ({cur_life_cache:.1f}%)"
            )
            has_alert = True

    baseline = history[0] if history else prev
    base_life_cache = _safe_float(baseline.get("lifetime_cache_hit_pct"))
    if cur_life_cache is not None and base_life_cache is not None:
        d_base = cur_life_cache - base_life_cache
        if abs(d_base) >= 3.0:
            notes.append(
                f"Lifetime cache hit rate drifted {d_base:+.2f} pts since baseline ({base_life_cache:.1f}% -> {cur_life_cache:.1f}%)"
            )
            has_alert = True

    verified = []
    if prev.get("rate_id") != cur.get("rate_id") and (prev.get("rate_id") or cur.get("rate_id")):
        notes.append("Reference rates changed. A new comparison starts with this reading.")
        has_alert = True
        quota_ok = False
    if "partial" in (prev.get("quality"), cur.get("quality")):
        notes.append("Skipping limit estimates because one scan was incomplete or used unknown prices.")
        quota_ok = False
    if quota_ok:
        for pool, label in (("gemini", "Gemini"), ("3p", "3P")):
            short, week = pool + "_5h", pool + "_weekly"
            def assess(start):
                details = []
                alert, checked = _check_pool_window(
                    details, label, start, cur, short + "_rem", week + "_rem",
                    short + "_reset", week + "_reset", f"lifetime_{pool}_usd",
                    CAPS[short], CAPS[week], allow_idle_5h_start=(pool == "3p"),
                )
                return alert, checked, details

            alert, checked, details = assess(prev)
            start = records.comparison_start(history, prev, cur, pool)
            if start is not prev:
                cumulative, confirmed, combined = assess(start)
                if (not alert and (cumulative or confirmed)) or (alert and not cumulative and confirmed):
                    alert, checked = cumulative, confirmed
                    details = [f"{label} combined readings since {start.get('timestamp_local', 'the earlier check')}."]
                    details.extend(combined)
            notes.extend(details)
            has_alert |= alert
            if checked:
                verified.append(label)
            elif not alert and not details:
                notes.append(f"{label} limits not re-checked yet — waiting for a bit more phone usage before the next reset.")
    return notes, has_alert, verified


# --- Mobile-Friendly HTML Generator ---
def render_html(
    now_dt,
    version,
    quota,
    stats_all,
    stats_5h,
    stats_7d,
    stats_30d,
    peak_5h,
    peak_7d,
    monthly_pace_usd,
    monthly_pace_gemini_usd,
    monthly_pace_tok,
    span_days,
    root_chats,
    sub_chats,
    by_model,
    by_day,
    daily_stats,
    history_rows,
    changes,
    has_alert,
    verified=(),
    paid_inr=None,
    trends="",
    analysis=None,
    fx=85,
    status_verdict=None,
    all_calls=None,
):
    now_ts = now_dt.timestamp()
    g5 = quota["gemini_5h"]
    gw = quota["gemini_weekly"]
    p5 = quota["3p_5h"]
    pw = quota["3p_weekly"]

    g5_cap = CAPS["gemini_5h"]
    gw_cap = CAPS["gemini_weekly"]
    p5_cap = CAPS["3p_5h"]
    pw_cap = CAPS["3p_weekly"]
    g_ratio = gw_cap / g5_cap
    p_ratio = pw_cap / p5_cap
    gem_daily_budget = gw_cap / 7.0
    plan_mo_cap = gw_cap * (30.0 / 7.0)

    def fmt_cap(v):
        return f"${v:.0f}" if abs(v - round(v)) < 1e-6 else f"${v:.2f}"

    def pct_str(v):
        return f"{v*100:.1f}%" if v is not None else "N/A"

    def usd_left(v, cap):
        if v is None:
            return "—"
        return f"${v*cap:.2f} of {fmt_cap(cap)}"

    def bar_w(v):
        return f"{max(0.0, min(100.0, (v or 0.0)*100.0)):.1f}%"

    level, banner_title, banner_sub = status_verdict or records.verdict(
        quota, has_alert, verified, [], CAPS, changes=changes
    )
    banner_cls = {"ok": "banner-ok", "info": "banner-info", "warn": "banner-warn"}.get(level, "banner-info")
    banner_notes_html = "".join(f"<li>{html.escape(c)}</li>" for c in changes)

    saved_alerts = [r for r in history_rows if r.get("alerts")]
    saved_notices_html = ""
    if saved_alerts:
        items = "".join(
            f'<p><strong>{html.escape(r["timestamp_local"])}</strong><br>{html.escape(r["alerts"])}</p>'
            for r in reversed(saved_alerts[-10:])
        )
        saved_notices_html = f'<details class="insight"><summary>Saved notices (last {min(10, len(saved_alerts))})</summary>{items}</details>'

    # Daily bars (up to last 16 days, zero-height bar on $0 rest days, safe against 0 max)
    day_items = sorted(by_day.items())[-16:]
    chart_label = f"Last {len(day_items)} Days" if len(by_day) > 16 else f"All {len(day_items)} Days"
    max_day_tok = max((v["total"] for _, v in day_items), default=0) or 1
    daily_bars_html = []
    for day, d in day_items:
        h_pct = 0.0 if d["total"] == 0 else max(4.0, d["total"] / max_day_tok * 100.0)
        short_d = day[5:]
        hit = d["cache_hit_pct"]
        cost_lbl = f"${d['cost']:.1f}" if d["cost"] >= 0.05 else "$0"
        daily_bars_html.append(
            f"""<div class="dbar-col" title="{day}: {fmt_num(d['total'])} tok · {d['calls']} calls · {hit:.1f}% cache · ${d['cost']:.2f}">
              <div class="dbar-val">{fmt_num(d['total'])}</div>
              <div class="dbar-cost">{cost_lbl}</div>
              <div class="dbar-hit">{hit:.0f}%c</div>
              <div class="dbar-track"><div class="dbar-fill" style="height:{h_pct:.1f}%"></div></div>
              <div class="dbar-lbl">{short_d}</div>
            </div>"""
        )

    # Visual insight charts (24h rhythm, model mix & thinking split, cache donut, cumulative value vs $20 plan)
    hour_counts = [0] * 24
    for c in (all_calls or ()):
        if c.get("timed", True) and c.get("ts"):
            ts = c["ts"] / 1000.0 if c["ts"] > 1e12 else float(c["ts"])
            hour_counts[datetime.fromtimestamp(ts).astimezone().hour] += 1
    hourly_html = dashboard.hourly_rhythm(hour_counts, unit="calls")
    model_mix_items = [
        (mname, ms["cost"], ms["calls"], ms["thinking"], ms["visible"])
        for mname, ms in by_model
    ]
    model_mix_html = dashboard.model_mix_visual(model_mix_items, stats_all["cost"], stats_all["calls"])
    cache_gauge_html = dashboard.cache_gauge(
        stats_all["cache_hit_pct"], stats_all["cost"], stats_all["cost_uncached"], stats_all["cache_saved"]
    )
    cum_chart_html = dashboard.cumulative_value_chart(
        [(day, d["cost"]) for day, d in sorted(by_day.items())], plan_cost=20.0
    )

    # Full Per-Model table rows (ALL models ever used)
    tot_cost_all = max(1e-9, stats_all["cost"])
    model_rows_html = []
    for mname, ms in by_model:
        avg_cost = ms["cost"] / ms["calls"] if ms["calls"] else 0.0
        spend_pct = ms["cost"] / tot_cost_all * 100.0
        pool_badge = '<span class="tag tag-g">Gemini</span>' if ms["pool"] == "gemini" else '<span class="tag tag-p">3P</span>'
        est_badge = '' if ms.get("known_price", True) else ' <span class="tag tag-est">Est. rate</span>'
        think_cell = f"{fmt_num(ms['thinking'])} <span class='muted-sm'>({ms['thinking_pct']:.0f}%)</span>" if ms["thinking"] > 0 else "—"
        model_rows_html.append(
            f"""<tr>
              <td><strong>{html.escape(mname)}</strong> {pool_badge}{est_badge}</td>
              <td class="num">{ms['calls']:,d}</td>
              <td class="num">{fmt_num(ms['fresh_in'])}</td>
              <td class="num">{fmt_num(ms['cache_read'])}</td>
              <td class="num">{ms['cache_hit_pct']:.1f}%</td>
              <td class="num">{think_cell}</td>
              <td class="num">{fmt_num(ms['visible'])}</td>
              <td class="num">${avg_cost:.4f}</td>
              <td class="num"><strong>${ms['cost']:.2f}</strong> <span class="muted-sm">({spend_pct:.1f}%)</span></td>
            </tr>"""
        )

    # Plan subsidy / value multiples (anchored to official $20/mo Google AI Pro)
    cap_mult_pro = plan_mo_cap / 20.0
    pace_mult_pro = monthly_pace_usd / 20.0
    if paid_inr and paid_inr > 0:
        paid_usd = paid_inr / fx
        sub_extra = f" · At ₹{paid_inr:g} (@ ₹{fx:g}/$): ~{plan_mo_cap/paid_usd:.0f}× cap / ~{monthly_pace_usd/paid_usd:.0f}× pace"
    else:
        sub_extra = ""

    # Composition bar widths — TOKENS vs DOLLAR COST
    tot_t = max(1, stats_all["total"])
    w_cache = stats_all["cache_read"] / tot_t * 100.0
    w_fresh = stats_all["fresh_in"] / tot_t * 100.0
    w_think = stats_all["thinking"] / tot_t * 100.0
    w_vis = stats_all["visible"] / tot_t * 100.0

    c_tot = max(1e-9, stats_all["cost"])
    wc_cache = stats_all["cost_cache"] / c_tot * 100.0
    wc_fresh = stats_all["cost_fresh"] / c_tot * 100.0
    wc_think = stats_all["cost_thinking"] / c_tot * 100.0
    wc_vis = stats_all["cost_visible"] / c_tot * 100.0

    # History rows (latest 12)
    def _fmt_hist_pct(val):
        f = _safe_float(val)
        return f"{f*100:.1f}%" if f is not None else "—"

    hist_html = []
    for r in reversed(history_rows[-12:]):
        g5r = _fmt_hist_pct(r.get("gemini_5h_rem"))
        gwr = _fmt_hist_pct(r.get("gemini_weekly_rem"))
        pwr = _fmt_hist_pct(r.get("3p_weekly_rem"))
        ltok = int(_safe_float(r.get("lifetime_total_tokens")) or 0)
        lcache = _safe_float(r.get("lifetime_cache_hit_pct")) or 0.0
        lusd = _safe_float(r.get("lifetime_api_usd")) or 0.0
        hist_html.append(
            f"""<tr>
              <td>{html.escape(r.get('timestamp_local','')[:16])}</td>
              <td>{html.escape(r.get('cli_version',''))}</td>
              <td class="num">{g5r}</td>
              <td class="num">{gwr}</td>
              <td class="num">{pwr}</td>
              <td class="num">{fmt_num(ltok)}</td>
              <td class="num">{lcache:.1f}%</td>
              <td class="num">${lusd:.2f}</td>
            </tr>"""
        )

    s7_pool_note = f"${stats_7d['gemini_cost']:.2f} Gemini + ${stats_7d['3p_cost']:.2f} 3P" if stats_7d["3p_cost"] >= 0.01 else f"${stats_7d['gemini_cost']:.2f} Gemini"
    s5_pool_note = f"${stats_5h['gemini_cost']:.2f} Gemini + ${stats_5h['3p_cost']:.2f} 3P" if stats_5h["3p_cost"] >= 0.01 else f"${stats_5h['gemini_cost']:.2f} Gemini"
    partial_note = " (excl. partial today)" if daily_stats.get("today_excluded") else ""

    changes_card = analysis.get("changes_card", analysis.get("top", "")) if analysis else ""
    score_html = analysis.get("score", "") if analysis else ""
    model_history_html = analysis.get("model_history", "") if analysis else ""
    cache_card = analysis.get("cache_card", "") if analysis else ""
    value_card = analysis.get("value_card", "") if analysis else ""

    all_models_table = f"""<details class="insight"><summary>All models used ({len(by_model)} models · tokens, cache, thinking &amp; cost)</summary>
  <div class="tbl-wrap">
    <table>
      <thead>
        <tr>
          <th>Model</th>
          <th class="num">Calls</th>
          <th class="num">Fresh (Miss)</th>
          <th class="num">Cache (Hit)</th>
          <th class="num">Cache %</th>
          <th class="num">Thinking</th>
          <th class="num">Visible</th>
          <th class="num">Avg/Call</th>
          <th class="num">API $ (% Share)</th>
        </tr>
      </thead>
      <tbody>{''.join(model_rows_html)}</tbody>
    </table>
  </div>
</details>"""

    def pool(name, prefix, ratio):
        readings = []
        for label, suffix in (("5 hours", "_5h"), ("Weekly", "_weekly")):
            key = prefix + suffix
            value = quota[key]
            reset = fmt_reset(quota[key + "_reset"], now_ts, value)
            if reset not in ("—", "Full (idle)"):
                reset = "Resets " + reset.split(" (")[0]
            readings.append((label, pct_str(value), bar_w(value), usd_left(value, CAPS[key]), reset))
        return dashboard.pool(name, f"{ratio:.0f}:1", readings)

    pools = pool("Gemini", "gemini", g_ratio) + pool("Claude & GPT", "3p", p_ratio)
    metadata = f"CLI {version} · {len(by_day)} days · {root_chats} chats + {sub_chats} sub-agents"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Antigravity — Usage Report</title>
{dashboard.header("Google AI Pro", now_dt.strftime('%d %b %Y · %H:%M %Z'), metadata)}
{dashboard.overview(pools, banner_cls, banner_title, banner_sub, banner_notes_html)}
<div class="grid">
  <div class="card">
    <div class="kpi-lbl">Last 5 Hours (Phone)</div>
    <div class="kpi-val">{fmt_num(stats_5h['total'])}</div>
    <div class="kpi-sub">${stats_5h['cost']:.2f} ({s5_pool_note}) · {stats_5h['calls']} calls</div>
  </div>
  <div class="card">
    <div class="kpi-lbl">Peak 5-Hour Gemini</div>
    <div class="kpi-val">${peak_5h['cost']:.2f}</div>
    <div class="kpi-sub">{peak_5h['cost']/g5_cap*100:.1f}% of {fmt_cap(g5_cap)} cap · {fmt_local(peak_5h['start'])}</div>
  </div>
  <div class="card">
    <div class="kpi-lbl">Last 7 Days (Phone)</div>
    <div class="kpi-val">${stats_7d['cost']:.2f}</div>
    <div class="kpi-sub">{s7_pool_note} · Peak 7d: ${peak_7d['cost']:.2f} ({peak_7d['cost']/gw_cap*100:.0f}%)</div>
  </div>
  <div class="card">
    <div class="kpi-lbl">30-Day Pace</div>
    <div class="kpi-val">${monthly_pace_usd:.0f}/mo</div>
    <div class="kpi-sub">${monthly_pace_gemini_usd:.0f}/mo Gemini vs ${plan_mo_cap:.0f} cap ({span_days:.1f}d span)</div>
  </div>
</div>

</section>
{dashboard.heading("changes", "What changed and why?")}
<div class="card">
  {changes_card}
  {hourly_html}
</div>

</section>
{dashboard.heading("models", "Will my usual pace fit?")}
<div class="card">
  {score_html}
  {model_mix_html}
  {all_models_table}
  {model_history_html}
</div>

</section>
{dashboard.heading("value", "Value and cache")}
<div class="grid">
  <div class="card">
    <div class="kpi-lbl">Lifetime Tokens</div>
    <div class="kpi-val">{fmt_num(stats_all['total'])}</div>
    <div class="kpi-sub">{stats_all['calls']:,d} model calls</div>
  </div>
  <div class="card">
    <div class="kpi-lbl">Cache Hit Rate</div>
    <div class="kpi-val">{stats_all['cache_hit_pct']:.1f}%</div>
    <div class="kpi-sub">{fmt_num(stats_all['cache_read'])} hit · {fmt_num(stats_all['fresh_in'])} miss</div>
  </div>
  <div class="card">
    <div class="kpi-lbl">API-Equivalent Value</div>
    <div class="kpi-val">${stats_all['cost']:.2f}</div>
    <div class="kpi-sub">Cache saved ${stats_all['cache_saved']:.2f}</div>
  </div>
  <div class="card">
    <div class="kpi-lbl">Value vs. $20/mo Plan</div>
    <div class="kpi-val">{pace_mult_pro:.1f}× <span class="muted-sm">Pace</span></div>
    <div class="kpi-sub">{cap_mult_pro:.1f}× theoretical Gemini cap (${plan_mo_cap:.0f}/mo){sub_extra}</div>
  </div>
</div>

<div class="card">
  <div class="row-between"><strong>Tokens % vs. Estimated Cost % (Lifetime)</strong><span class="kpi-sub">Fresh misses + output/thinking drive {wc_fresh+wc_think+wc_vis:.1f}% of spend</span></div>
  <div style="margin-top:10px" class="row-between kpi-sub"><span><strong>By Token Volume</strong> ({fmt_num(stats_all['total'])} tokens)</span><span>Cache is {w_cache:.1f}% of volume</span></div>
  <div class="stack-bar">
    <div class="seg-cache" style="width:{w_cache:.2f}%" title="Cache Hit"></div>
    <div class="seg-fresh" style="width:{w_fresh:.2f}%" title="Fresh Input (Cache Miss)"></div>
    <div class="seg-think" style="width:{w_think:.2f}%" title="Hidden Thinking"></div>
    <div class="seg-vis" style="width:{w_vis:.2f}%" title="Visible Output"></div>
  </div>
  <div class="row-between kpi-sub"><span><strong>By Estimated Cost</strong> (${stats_all['cost']:.2f} API-equiv)</span><span>Output + Thinking = {wc_think+wc_vis:.1f}% of cost (from {w_think+w_vis:.2f}% of tokens)</span></div>
  <div class="stack-bar">
    <div class="seg-cache" style="width:{wc_cache:.2f}%" title="Cache Hit Cost"></div>
    <div class="seg-fresh" style="width:{wc_fresh:.2f}%" title="Fresh Input Cost"></div>
    <div class="seg-think" style="width:{wc_think:.2f}%" title="Hidden Thinking Cost"></div>
    <div class="seg-vis" style="width:{wc_vis:.2f}%" title="Visible Output Cost"></div>
  </div>
  <div class="legend">
    <span><span class="dot" style="background:var(--green)"></span>Cache Hit: <strong>{fmt_num(stats_all['cache_read'])}</strong> ({w_cache:.1f}% tok · <strong>${stats_all['cost_cache']:.2f}</strong> / {wc_cache:.1f}% $)</span>
    <span><span class="dot" style="background:var(--accent)"></span>Fresh Miss: <strong>{fmt_num(stats_all['fresh_in'])}</strong> ({w_fresh:.1f}% tok · <strong>${stats_all['cost_fresh']:.2f}</strong> / {wc_fresh:.1f}% $)</span>
    <span><span class="dot" style="background:var(--purple)"></span>Thinking: <strong>{fmt_num(stats_all['thinking'])}</strong> ({w_think:.1f}% tok · <strong>${stats_all['cost_thinking']:.2f}</strong> / {wc_think:.1f}% $)</span>
    <span><span class="dot" style="background:var(--amber)"></span>Visible Out: <strong>{fmt_num(stats_all['visible'])}</strong> ({w_vis:.1f}% tok · <strong>${stats_all['cost_visible']:.2f}</strong> / {wc_vis:.1f}% $)</span>
  </div>
</div>

<div class="card">
  {cache_gauge_html}
  <strong>How much did caching help?</strong>
  {cache_card}
</div>

<div class="card">
  <div class="row-between"><strong>Daily Pace ({chart_label}{partial_note})</strong><span class="kpi-sub">Gemini budget ≈ ${gem_daily_budget:.2f}/day</span></div>
  <div class="grid" style="margin:10px 0">
    <div class="card"><div class="kpi-lbl">Avg / Day</div><div class="kpi-val">${daily_stats['mean_cal_usd']:.2f}</div><div class="kpi-sub">${daily_stats['mean_cal_gem_usd']:.2f} Gemini ({daily_stats['mean_cal_gem_usd']/gem_daily_budget*100:.0f}% of budget)</div></div>
    <div class="card"><div class="kpi-lbl">Avg / Active Day</div><div class="kpi-val">${daily_stats['mean_act_usd']:.2f}</div><div class="kpi-sub">{daily_stats['active_days']} active · {daily_stats['rest_days']} rest days</div></div>
    <div class="card"><div class="kpi-lbl">Typical Day</div><div class="kpi-val">${daily_stats['med_cal_usd']:.2f}</div><div class="kpi-sub">{fmt_num(daily_stats['med_cal_tok'])} tok · {daily_stats['med_cal_calls']:.0f} calls</div></div>
    <div class="card"><div class="kpi-lbl">Busiest Day</div><div class="kpi-val">${daily_stats['peak_usd']:.2f}</div><div class="kpi-sub">{daily_stats['peak_day']} ({fmt_num(daily_stats['peak_tok'])})</div></div>
  </div>
  <div class="dbar-chart">{''.join(daily_bars_html)}</div>
  {cum_chart_html}
  {value_card}
</div>

</section>
{dashboard.heading("limits", "Limit history")}
{trends}
<div class="card">
  <details class="insight"><summary>Recent checks (last {min(12, len(history_rows))} of {len(history_rows)})</summary>
    <div class="tbl-wrap">
      <table>
        <thead>
          <tr>
            <th>Date</th>
            <th>CLI</th>
            <th class="num">Gem 5h</th>
            <th class="num">Gem Wk</th>
            <th class="num">3P Wk</th>
            <th class="num">Lifetime Tok</th>
            <th class="num">Cache %</th>
            <th class="num">API $</th>
          </tr>
        </thead>
        <tbody>{''.join(hist_html)}</tbody>
      </table>
    </div>
  </details>
  {saved_notices_html}
  <details class="insight"><summary>How to read this report</summary>
    <ul class="tips">
      <li>Live quota percentages come from Antigravity; dollar values are estimates using saved API list rates.</li>
      <li>Cloud Agents and other devices use your live quota without writing logs to your phone, which can cause a one-off mismatch on that check.</li>
      <li>Resets naturally start a new comparison window without losing any saved history.</li>
      <li>A single odd reading is rarely a nerf — look for repeated shifts in the same direction across 2 or more checks.</li>
    </ul>
  </details>
</div>

</section>
<footer>Run <code>agy-watch refresh</code> to update · <code>agy-watch open</code> to open this page · Manual only</footer>
</main>
</body>
</html>
"""

def main():
    with open(os.path.join(OUT_DIR, ".refresh.lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        refresh()


def refresh():
    parser = argparse.ArgumentParser(description="Antigravity CLI Usage & Quota Checker")
    parser.add_argument("--no-log", action="store_true", help="Do not append a row to history.csv")
    parser.add_argument("--changelog", action="store_true", help="Also fetch latest Antigravity CLI changelog headings")
    parser.add_argument("--paid-inr", type=float, default=None, help="Optional: your personal monthly bill in INR to show custom value multiple")
    parser.add_argument("--inr-per-usd", type=float, default=85, help="INR conversion assumption for --paid-inr")
    args = parser.parse_args()
    if any(v is not None and (not math.isfinite(v) or v <= 0) for v in (args.inr_per_usd,args.paid_inr)):
        parser.error("Prices and conversion rates must be positive finite numbers.")

    version = get_agy_version()
    quota = get_live_quota()
    now_dt = datetime.now().astimezone()
    now_ts = now_dt.timestamp()
    conv_meta, meta_error = load_conversation_meta()
    calls, db_count, scan_diag = scan_all_calls(conv_meta)

    stats_all = agg(calls)
    stats_5h = agg([c for c in calls if c["ts"] > now_ts - 5 * 3600])
    stats_7d = agg([c for c in calls if c["ts"] > now_ts - 7 * 86400])
    stats_30d = agg([c for c in calls if c["ts"] > now_ts - 30 * 86400])

    peak_5h = sliding_peak(calls, 5 * 3600, pool_filter="gemini")
    peak_7d = sliding_peak(calls, 7 * 86400, pool_filter="gemini")

    first_ts = calls[0]["ts"] if calls else now_ts
    span_days = min(30.0, max(1.0, (now_ts - first_ts) / 86400.0))
    monthly_pace_usd = stats_30d["cost"] * (30.0 / span_days)
    monthly_pace_gemini_usd = stats_30d["gemini_cost"] * (30.0 / span_days)
    monthly_pace_tok = stats_30d["total"] * (30.0 / span_days)

    root_chats = sum(1 for m in conv_meta.values() if not m["parent_id"])
    sub_chats = sum(1 for m in conv_meta.values() if m["parent_id"])

    # Group by model
    m_buckets = defaultdict(list)
    unknown_models = set()
    for c in calls:
        m_buckets[c["model"]].append(c)
        if not c["known_price"]:
            unknown_models.add(c["model"])
    by_model = []
    for mname, mcalls in m_buckets.items():
        ms = agg(mcalls)
        ms["pool"] = mcalls[0]["pool"]
        ms["known_price"] = all(c["known_price"] for c in mcalls)
        by_model.append((mname, ms))
    by_model.sort(key=lambda x: -x[1]["cost"])

    # Group by local day (avoid partial-day bias before 18:00 when today's spend is still a small stub)
    d_buckets = defaultdict(list)
    for c in calls:
        day = datetime.fromtimestamp(c["ts"], tz=timezone.utc).astimezone().strftime("%Y-%m-%d")
        d_buckets[day].append(c)
    by_day = {day: agg(dc) for day, dc in d_buckets.items()}

    today_str = now_dt.strftime("%Y-%m-%d")
    if by_day:
        first_day_str = min(by_day.keys())
        last_active_str = max(by_day.keys())
        chart_end_str = max(today_str, last_active_str)
    else:
        first_day_str = today_str
        chart_end_str = today_str

    d_cur = datetime.strptime(first_day_str, "%Y-%m-%d")
    d_end = datetime.strptime(chart_end_str, "%Y-%m-%d")
    all_cal_entries = []
    while d_cur <= d_end:
        ds = d_cur.strftime("%Y-%m-%d")
        st = by_day.get(ds) or agg([])
        by_day.setdefault(ds, st)
        all_cal_entries.append((ds, st))
        d_cur += timedelta(days=1)

    # Exclude an early partial today (< 18:00) from averages/median/quietest unless today already reached the prior median
    today_excluded = False
    stats_cal_entries = all_cal_entries
    if len(all_cal_entries) > 1 and all_cal_entries[-1][0] == today_str and now_dt.hour < 18:
        prior_entries = all_cal_entries[:-1]
        prior_med_usd = statistics.median([st["cost"] for _, st in prior_entries])
        if all_cal_entries[-1][1]["cost"] < prior_med_usd:
            stats_cal_entries = prior_entries
            today_excluded = True

    act_entries = [(ds, st) for ds, st in stats_cal_entries if st["calls"] > 0]
    cal_costs = [st["cost"] for _, st in stats_cal_entries] or [0.0]
    cal_gem_costs = [st["gemini_cost"] for _, st in stats_cal_entries] or [0.0]
    cal_toks = [st["total"] for _, st in stats_cal_entries] or [0]
    cal_calls = [st["calls"] for _, st in stats_cal_entries] or [0]
    act_costs = [st["cost"] for _, st in act_entries] or [0.0]
    # Peak always checks all_cal_entries so a record-breaking day shows immediately
    peak_entry = max(all_cal_entries, key=lambda x: x[1]["cost"]) if all_cal_entries else (today_str, agg([]))
    low_entry = min(act_entries, key=lambda x: x[1]["cost"]) if act_entries else (today_str, agg([]))

    daily_stats = {
        "cal_days": len(stats_cal_entries),
        "active_days": len(act_entries),
        "rest_days": len(stats_cal_entries) - len(act_entries),
        "today_excluded": today_excluded,
        "mean_cal_usd": statistics.mean(cal_costs),
        "mean_cal_gem_usd": statistics.mean(cal_gem_costs),
        "mean_cal_tok": statistics.mean(cal_toks),
        "mean_cal_calls": statistics.mean(cal_calls),
        "mean_act_usd": statistics.mean(act_costs),
        "med_cal_usd": statistics.median(cal_costs),
        "med_cal_tok": statistics.median(cal_toks),
        "med_cal_calls": statistics.median(cal_calls),
        "peak_day": peak_entry[0][5:],
        "peak_usd": peak_entry[1]["cost"],
        "peak_tok": peak_entry[1]["total"],
        "low_day": low_entry[0][5:],
        "low_usd": low_entry[1]["cost"],
    }

    row = {
        "timestamp_local": now_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "cli_version": version,
        "gemini_5h_rem": f"{quota['gemini_5h']:.8f}" if quota["gemini_5h"] is not None else "",
        "gemini_weekly_rem": f"{quota['gemini_weekly']:.8f}" if quota["gemini_weekly"] is not None else "",
        "gemini_5h_reset": quota["gemini_5h_reset"],
        "gemini_weekly_reset": quota["gemini_weekly_reset"],
        "3p_5h_rem": f"{quota['3p_5h']:.8f}" if quota["3p_5h"] is not None else "",
        "3p_weekly_rem": f"{quota['3p_weekly']:.8f}" if quota["3p_weekly"] is not None else "",
        "3p_5h_reset": quota["3p_5h_reset"],
        "3p_weekly_reset": quota["3p_weekly_reset"],
        "lifetime_calls": stats_all["calls"],
        "lifetime_total_tokens": stats_all["total"],
        "lifetime_fresh_in": stats_all["fresh_in"],
        "lifetime_cache_read": stats_all["cache_read"],
        "lifetime_cache_hit_pct": f"{stats_all['cache_hit_pct']:.2f}",
        "lifetime_output": stats_all["out"],
        "lifetime_thinking": stats_all["thinking"],
        "lifetime_thinking_pct": f"{stats_all['thinking_pct']:.2f}",
        "lifetime_api_usd": f"{stats_all['cost']:.4f}",
        "lifetime_gemini_usd": f"{stats_all['gemini_cost']:.4f}",
        "lifetime_3p_usd": f"{stats_all['3p_cost']:.4f}",
        "last_5h_tokens": stats_5h["total"],
        "last_5h_usd": f"{stats_5h['cost']:.4f}",
        "last_7d_tokens": stats_7d["total"],
        "last_7d_usd": f"{stats_7d['cost']:.4f}",
        "last_7d_cache_hit_pct": f"{stats_7d['cache_hit_pct']:.2f}",
        "last_30d_tokens": stats_30d["total"],
        "last_30d_usd": f"{stats_30d['cost']:.4f}",
        "gemini_models": quota["gemini_models_desc"],
        "3p_models": quota["3p_models_desc"],
    }

    rate, rate_text = records.rates(CAPS, MODEL_PRICES, EXACT_SLUG_PRICES, MODEL_ENUM_FALLBACK)
    history = load_history()
    prev = history[-1] if history else None
    scan_ok = bool(db_count and calls and not scan_diag["row_errors"] and not scan_diag["db_errors"])
    dropped = bool(prev and len(calls) < (_safe_float(prev.get("lifetime_calls")) or 0))
    row.update(rate_id=rate, source="manual",
               quality="complete" if scan_ok and not dropped and not unknown_models else "partial")
    ids = sorted({c["slug"] for c in calls if c["slug"]})
    row["model_ids"] = "|".join(ids)
    for pool in ("gemini","3p"):
        poolstats = agg([c for c in calls if c["pool"] == pool])
        row[pool+"_cache_usd"] = f'{poolstats["cost_cache"]:.8f}'
        row[pool+"_discount_usd"] = f'{poolstats["cache_saved"]:.8f}'
    analysis = insights.analyze(calls,by_day,by_model,now_ts,agg,CAPS,monthly_pace_usd,
                                args.paid_inr,args.inr_per_usd)
    will_log = (not args.no_log) and quota["ok"]
    changes, has_alert, verified = detect_changes(
        prev,
        row,
        unknown_models,
        quota=quota,
        logged=will_log,
        history=history,
        scan_diag=scan_diag,
        meta_error=meta_error,
    )

    if prev and prev.get("model_ids") and scan_ok:
        added_ids = set(ids)-set(prev["model_ids"].split("|"))
        if added_ids:
            changes.append("New model identifiers in local records · " + ", ".join(sorted(added_ids)))
            has_alert = True
    price_note = insights.repricing(calls, prev.get("rate_id") if prev else None, rate, records.ROOT)
    if price_note:
        changes.append(price_note)
    if not scan_ok or dropped:
        analysis["summary"].insert(0, "Some records are missing. Interpret local comparisons cautiously.")
        analysis["facts"].insert(0, analysis["summary"][0])
        changes.append("Local data missing or fewer calls than before. Check conversation retention.")
        has_alert = True
    stamp = row["timestamp_local"]
    if not args.no_log:
        records.save(records.ROOT / "archive" / "rates" / (rate + ".json"), rate_text)
        if scan_ok:
            preserved = records.daily(by_day, stamp, rate)
            if preserved:
                changes.append(f"Kept earlier, more complete daily records for {preserved} days.")
    if will_log:
        row["alerts"] = " | ".join(changes) if has_alert else ""
        append_history(row)
        history.append(row)

    points = list(records.comparisons(history))
    status_verdict = records.verdict(
        quota, has_alert, verified, points, CAPS, rate_id=rate,
        scan_ok=(scan_ok and not dropped), changes=changes,
    )
    v_level, v_title, v_detail = status_verdict

    # Build a crisp 5-line "At a glance" summary for FINDINGS.md and agy-watch status.
    if quota["ok"]:
        g_line = (f"Gemini {quota['gemini_5h']*100:.1f}% 5h ({fmt_reset(quota['gemini_5h_reset'], now_ts, quota['gemini_5h'])}) · "
                  f"{quota['gemini_weekly']*100:.1f}% week ({fmt_reset(quota['gemini_weekly_reset'], now_ts, quota['gemini_weekly'])})")
        p_line = (f"Claude & GPT {quota['3p_5h']*100:.1f}% 5h ({fmt_reset(quota['3p_5h_reset'], now_ts, quota['3p_5h'])}) · "
                  f"{quota['3p_weekly']*100:.1f}% week ({fmt_reset(quota['3p_weekly_reset'], now_ts, quota['3p_weekly'])})")
        quota_glance = f"**Quota left:** {g_line} | {p_line}"
    else:
        quota_glance = "**Quota left:** Unavailable (offline or CLI login issue)."

    cache_mult = (stats_all["cost_uncached"] / stats_all["cost"]) if stats_all["cost"] else 1.0
    value_glance = (f"**Value & cache:** {fmt_num(stats_all['total'])} tokens · ${stats_all['cost']:.2f} API value "
                    f"(${monthly_pace_usd:.0f}/mo pace = {monthly_pace_usd/20:.1f}× $20 plan) · "
                    f"{stats_all['cache_hit_pct']:.1f}% cache saved ${stats_all['cache_saved']:.2f} ({cache_mult:.1f}× budget stretch)")
    if args.paid_inr and args.paid_inr > 0:
        value_glance += f" · {monthly_pace_usd * args.inr_per_usd / args.paid_inr:.1f}× ₹{args.paid_inr:g}"

    top_models = analysis.get("simulations", [])[:2]
    model_glance = "**Most-used models:** " + (" | ".join(top_models) if top_models else "Not enough recent data yet.")
    change_glance = "**What changed:** " + (analysis["summary"][0] if analysis["summary"] else "Waiting for two full weeks of history.")

    glance = [
        f"**Status:** {v_title} — {v_detail}",
        quota_glance,
        value_glance,
        model_glance,
        change_glance,
    ]

    if not args.no_log:
        records.save_csv(records.ROOT / "cap_history.csv", points)
        if will_log:
            records.save(records.ROOT / "archive" / "snapshots" / now_dt.strftime("%Y-%m") /
                         (now_dt.strftime("%d-%H%M%S-%f") + ".json"),
                         json.dumps(dict(reading=row, notes=changes), indent=2))
        records.findings(
            stamp, version, quota, stats_all,
            [("Last 5 hours", stats_5h), ("Last 7 days", stats_7d), ("Last 30 days", stats_30d)],
            first_day_str, history, changes, points, rate, CAPS, analysis["facts"],
            glance=glance,
            summary_lines=analysis["summary"] + analysis.get("shifts", []),
            model_lines=analysis.get("simulations", []),
            value_lines=analysis.get("worth", []) + analysis.get("reuse", []),
        )
    html_doc = render_html(
        now_dt,
        version,
        quota,
        stats_all,
        stats_5h,
        stats_7d,
        stats_30d,
        peak_5h,
        peak_7d,
        monthly_pace_usd,
        monthly_pace_gemini_usd,
        monthly_pace_tok,
        span_days,
        root_chats,
        sub_chats,
        by_model,
        by_day,
        daily_stats,
        history,
        changes,
        has_alert,
        verified=verified,
        analysis=analysis,
        fx=args.inr_per_usd,
        trends=records.trend_html(points, CAPS),
        paid_inr=args.paid_inr,
        status_verdict=status_verdict,
        all_calls=calls,
    )
    records.save(REPORT_HTML, html_doc)

    # Clean, plain-English terminal output
    g5_cap = CAPS["gemini_5h"]
    gw_cap = CAPS["gemini_weekly"]
    p5_cap = CAPS["3p_5h"]
    pw_cap = CAPS["3p_weekly"]

    print(f"=== Antigravity Usage ({now_dt.strftime('%Y-%m-%d %H:%M %Z')} · CLI {version}) ===")
    print(f"Status: {v_title}")
    print(f"  {v_detail}")
    if quota["ok"]:
        print(f"Gemini (${g5_cap:g}/5h · ${gw_cap:g}/wk): {quota['gemini_5h']*100:.1f}% 5h ({fmt_reset(quota['gemini_5h_reset'], now_ts, quota['gemini_5h'])}) | {quota['gemini_weekly']*100:.1f}% wk ({fmt_reset(quota['gemini_weekly_reset'], now_ts, quota['gemini_weekly'])})")
        print(f"3P    (~${p5_cap:.2f}/5h · ~${pw_cap:.2f}/wk): {quota['3p_5h']*100:.1f}% 5h ({fmt_reset(quota['3p_5h_reset'], now_ts, quota['3p_5h'])}) | {quota['3p_weekly']*100:.1f}% wk ({fmt_reset(quota['3p_weekly_reset'], now_ts, quota['3p_weekly'])})")
    else:
        print("Live quota: unavailable (skipped appending to history.csv)")

    print(f"\nPhone totals ({len(by_day)}d, {stats_all['calls']:,d} calls): {fmt_num(stats_all['total'])} tok · ${stats_all['cost']:.2f} API value · {stats_all['cache_hit_pct']:.1f}% cache (saved ${stats_all['cache_saved']:.2f}, {cache_mult:.1f}× stretch)")
    print(f"Recent: 5h ${stats_5h['cost']:.2f} ({stats_5h['calls']} calls) | 7d ${stats_7d['cost']:.2f} ({stats_7d['calls']} calls) | 30d pace ${monthly_pace_usd:.0f}/mo ({monthly_pace_usd/20:.1f}× $20)")

    if analysis["summary"]:
        print("\nWhat changed:")
        for insight in analysis["summary"]:
            print("  -", insight)
    if top_models:
        print("\nMost-used models:")
        for line in top_models:
            print("  -", line)
    if changes:
        print("\nCheck notes:")
        for n in changes:
            print("  -", n)
    if args.changelog:
        print("\nLatest Antigravity changelog:")
        for h in check_remote_changelog():
            print(f"  {h}")

    print("\nView charts: agy-watch open")


if __name__ == "__main__":
    main()

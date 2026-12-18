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

# Plan defaults & reference caps from earlier local calibrations
PLAN_NAME = "Google AI Pro"
PLAN_USD = 20.0
CAPS = dict(records.DEFAULT_CAPS)

# Verified API list prices per 1M tokens: (fresh_in, cache_read, output_and_thinking)
# Specific patterns come first; bare slug exact matches handled separately so new models flag cleanly.
MODEL_PRICES = [
    ("gemini-4-neon", (3.00, 0.15, 15.00), "gemini"),
    ("gemini 4 neon", (3.00, 0.15, 15.00), "gemini"),
    ("orchestrator (neon)", (3.00, 0.15, 15.00), "gemini"),
    ("gemini-pro-orchestrator-neon", (3.00, 0.15, 15.00), "gemini"),
    ("gemini-4-helium", (1.50, 0.075, 7.50), "gemini"),
    ("gemini 4 helium", (1.50, 0.075, 7.50), "gemini"),
    ("gemini-helium", (1.50, 0.075, 7.50), "gemini"),
    ("gemini helium", (1.50, 0.075, 7.50), "gemini"),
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
    1556: ("Gemini Helium (High)", "gemini-4-helium"),
    1667: ("Orchestrator (Carbon)", "gemini-pro-orchestrator"),
    1669: ("Gemini 4 Hydrogen (Orchestrator)", "gemini-flash-worker-agy"),
    1681: ("Orchestrator (Argon)", "gemini-pro-orchestrator-argon"),
}


def get_model_price_and_pool(label, slug):
    key = f"{label} {slug}".lower()
    for pat, rates, pool in MODEL_PRICES:
        if insights.match_model_pattern(pat, key):
            return rates, pool, True
    slug_l = (slug or "").strip().lower()
    if slug_l in EXACT_SLUG_PRICES:
        rates, pool = EXACT_SLUG_PRICES[slug_l]
        return rates, pool, True
    is_3p = (
        any(k in key for k in ("claude", "gpt", "opus", "sonnet", "haiku", "deepseek", "qwen", "llama", "mistral", "grok"))
        or bool(re.search(r"\bo[134]\b", key))
    )
    pool = "3p" if is_3p else "gemini"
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


def _parse_pb_dur(buf):
    sec = 0
    nanos = 0
    for fn, wt, v in _decode_shallow(buf):
        if fn == 1 and wt == "v":
            sec = v
        elif fn == 2 and wt == "v":
            nanos = v
    return sec + nanos / 1e9 if (sec or nanos) else None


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
        "extra_pools": [],
        "reason": "offline",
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
        tp_descs = []
        for g in groups:
            gname = g.get("name", "")
            gdesc = g.get("description", "")
            gname_l = gname.lower()
            is_extra = False
            if "gemini" in gname_l:
                data["gemini_models_desc"] = gdesc
            elif "claude" in gname_l or "gpt" in gname_l or "3p" in gname_l:
                if gdesc:
                    tp_descs.append(gdesc)
            else:
                is_extra = True
                data["extra_groups"].append(gname)
            extra_entry = {"name": gname, "rem_5h": None, "reset_5h": "", "rem_weekly": None, "reset_weekly": ""}
            for b in g.get("buckets", []):
                bid = b.get("id", "")
                key = bid.replace("-", "_")
                raw_frac = b.get("remaining_fraction")
                if key not in CAPS:
                    if is_extra and not isinstance(raw_frac, bool) and raw_frac is not None:
                        try:
                            ef = float(raw_frac)
                            if 0 <= ef <= 1:
                                if "5h" in key or "short" in key:
                                    extra_entry["rem_5h"], extra_entry["reset_5h"] = ef, b.get("reset_time") or ""
                                elif "week" in key or "wk" in key:
                                    extra_entry["rem_weekly"], extra_entry["reset_weekly"] = ef, b.get("reset_time") or ""
                                elif extra_entry["rem_5h"] is None:
                                    extra_entry["rem_5h"], extra_entry["reset_5h"] = ef, b.get("reset_time") or ""
                        except (TypeError, ValueError):
                            pass
                    continue
                if key in readings or isinstance(raw_frac, bool):
                    data["reason"] = "schema"
                    return data
                frac = float(raw_frac)
                if not 0 <= frac <= 1:
                    data["reason"] = "schema"
                    return data
                readings[key] = frac
                readings[key + "_reset"] = b.get("reset_time") or ""
            if is_extra and (extra_entry["rem_5h"] is not None or extra_entry["rem_weekly"] is not None):
                data["extra_pools"].append(extra_entry)
        if tp_descs:
            data["3p_models_desc"] = " · ".join(tp_descs)
        if CAPS.keys() <= readings.keys():
            data.update(readings)
            data["reason"] = ""
            data["ok"] = True
        elif groups:
            data["reason"] = "schema"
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
            for cid, pid in conn.execute(
                "SELECT conversation_id, parent_conversation_id FROM conversation_summaries"
            ):
                meta[cid] = {"parent_id": pid or ""}
    except Exception as e:
        meta_error = str(e)
    return meta, meta_error


def _build_call_record(ts, cid, is_sub, label, slug, u_v, ctx_used=0, ctx_limit=0, ttft_s=None, gen_s=None):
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
        "ctx_limit": ctx_limit,
        "ttft_s": ttft_s,
        "gen_s": gen_s,
        "rates": (r_in, r_ca, r_out),
        "timed": False,
    }


def scan_all_calls(conv_meta, now=None):
    calls = []
    seen_resp = set()
    seen_unkeyed = Counter()
    enum_to_model = {}
    step_usage_candidates = []
    step_stats = {
        "total_steps": 0,
        "user_prompts": 0,
        "ai_turns": 0,
        "tool_calls": 0,
        "compactions": 0,
        "error_steps": 0,
        "tool_durs": [],
        "by_day": {},
        "by_model": {},
    }
    raw_by_enum = {}
    scan_diag = {
        "db_errors": 0,
        "row_errors": 0,
        "skipped_zero_tok": 0,
        "steps_only_calls": 0,
        "step_stats": step_stats,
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
                step_cols = {r[1] for r in conn.execute("PRAGMA table_info(steps)")}
                has_full_steps = {"step_type", "error_details"}.issubset(step_cols)
                step_sql = (
                    "SELECT idx, step_type, error_details IS NOT NULL, metadata FROM steps ORDER BY idx"
                    if has_full_steps
                    else "SELECT idx, NULL, 0, metadata FROM steps WHERE metadata IS NOT NULL ORDER BY idx"
                )
                for idx, st_type, has_err, meta in conn.execute(step_sql):
                    if has_full_steps:
                        step_stats["total_steps"] += 1
                        if has_err:
                            step_stats["error_steps"] += 1
                        if st_type == 14:
                            step_stats["user_prompts"] += 1
                        elif st_type == 15:
                            step_stats["ai_turns"] += 1
                        elif st_type == 132:
                            step_stats["tool_calls"] += 1
                        elif st_type == 23:
                            step_stats["compactions"] += 1
                    if meta is None:
                        continue
                    try:
                        m = _decode_shallow(meta)
                        t1 = None
                        t7 = None
                        rid = None
                        u_blob = None
                        step_eid = None
                        for fn, wt, v in m:
                            if fn == 1 and wt == "b" and t1 is None:
                                t1 = _parse_pb_ts(v)
                            elif fn == 7 and wt == "b":
                                parsed_7 = _parse_pb_ts(v)
                                if parsed_7:
                                    t7 = parsed_7
                            elif fn == 11 and wt == "v":
                                step_eid = v
                            elif fn == 35 and wt == "b":
                                rid = v.decode("utf-8", "replace")
                            elif fn == 9 and wt == "b":
                                u_blob = v
                                if not rid:
                                    for ufn, uwt, uv in _decode_shallow(v):
                                        if ufn == 7 and uwt == "b":
                                            rid = uv.decode("utf-8", "replace")
                        ts = t7 or t1
                        if rid and ts:
                            resp_ts[rid] = ts
                        if u_blob and ts:
                            step_ts_list.append(ts)
                        if u_blob:
                            step_usage_candidates.append(
                                (cid, is_sub, ts or fallback_ts, rid or "", u_blob, bool(ts))
                            )
                        if has_full_steps:
                            dur = (t7 - t1) if (t1 and t7 and 0.0 <= (t7 - t1) <= 600.0) else None
                            if st_type == 132 and dur is not None:
                                step_stats["tool_durs"].append(dur)
                            if step_eid and st_type in (15, 132):
                                em = raw_by_enum.setdefault(step_eid, {"turns": 0, "tools": 0, "errors": 0, "tool_durs": []})
                                if now is not None and ts and now - 2 * insights.WEEK < ts <= now:
                                    period = "prior" if ts <= now - insights.WEEK else "recent"
                                    bucket = em.setdefault(period, Counter())
                                    bucket["turns" if st_type == 15 else "tools"] += 1
                                if st_type == 15:
                                    em["turns"] += 1
                                elif st_type == 132:
                                    em["tools"] += 1
                                    if dur is not None:
                                        em["tool_durs"].append(dur)
                                if has_err:
                                    em["errors"] += 1
                            if ts and st_type in (14, 15, 132):
                                day_key = datetime.fromtimestamp(ts).astimezone().strftime("%Y-%m-%d")
                                ds = step_stats["by_day"].setdefault(day_key, {"prompts": 0, "turns": 0, "tools": 0, "errors": 0})
                                if st_type == 14:
                                    ds["prompts"] += 1
                                elif st_type == 15:
                                    ds["turns"] += 1
                                elif st_type == 132:
                                    ds["tools"] += 1
                                if has_err:
                                    ds["errors"] += 1
                    except Exception:
                        scan_diag["row_errors"] += 1

                gm_rows = conn.execute(
                    "SELECT idx, data FROM gen_metadata ORDER BY idx"
                ).fetchall()

            for pos, (_gidx, data) in enumerate(gm_rows):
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
                    ctx_limit = 0
                    ttft_s = None
                    gen_s = None
                    for ifn, iwt, iv in inner:
                        if ifn == 4 and iwt == "b":
                            u_blob = iv
                        elif ifn == 11 and iwt == "b":
                            ttft_s = _parse_pb_dur(iv)
                        elif ifn == 12 and iwt == "b":
                            gen_s = _parse_pb_dur(iv)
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
                                        elif kfn == 4 and kwt == "v":
                                            ctx_limit = kv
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
                    if not ts and len(step_ts_list) == len(gm_rows):
                        ts = step_ts_list[pos]
                    if not ts:
                        ts = fallback_ts

                    rec = _build_call_record(
                        ts, cid, is_sub, label, slug, u_v,
                        ctx_used=ctx_used, ctx_limit=ctx_limit, ttft_s=ttft_s, gen_s=gen_s,
                    )
                    if rec:
                        rec["timed"] = bool(resp_ts.get(rid))
                        calls.append(rec)
                except Exception:
                    scan_diag["row_errors"] += 1
        except Exception:
            scan_diag["db_errors"] += 1

    for eid, em in raw_by_enum.items():
        lbl, slg = enum_to_model.get(eid) or MODEL_ENUM_FALLBACK.get(eid) or (f"Model #{eid}", "")
        mname = lbl or slg or f"Model #{eid}"
        dst = step_stats["by_model"].setdefault(mname, {"turns": 0, "tools": 0, "errors": 0, "tool_durs": []})
        dst["turns"] += em["turns"]
        dst["tools"] += em["tools"]
        dst["errors"] += em["errors"]
        dst["tool_durs"].extend(em["tool_durs"])
        for period in ("prior", "recent"):
            if period in em:
                dst.setdefault(period, Counter()).update(em[period])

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


def fmt_reset(iso_str, now_ts, rem_frac=None):
    ts = parse_iso_utc(iso_str)
    if not ts:
        if rem_frac is not None and rem_frac >= 0.9999:
            return "Full · idle"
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
    return f"{dt.strftime('%b %d, %H:%M')} · {rel}"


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
    pool = k_5h.split("_")[0]
    started_fresh_5h = allow_idle_5h_start and records.idle_start(prev, cur, pool)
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

        off_dev = (
            p_loc is not None and c_loc is not None
            and records._off_device((d5, dw, c_loc - p_loc), pool, CAPS)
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
    unknown_pools=None,
):
    notes = []
    has_alert = False
    quota_ok = bool(quota and quota.get("ok"))

    if not quota_ok:
        if quota and quota.get("reason") == "schema":
            notes.append("Live quota format changed (`agy usage --json` returned unexpected bucket names) — update check_usage.py.")
        else:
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

    # Cache regression checks: alert only on drops (never false-alarm on improvements!)
    cur_7d_cache = _safe_float(cur.get("last_7d_cache_hit_pct"))
    prev_7d_cache = _safe_float(prev.get("last_7d_cache_hit_pct"))
    cur_life_cache = _safe_float(cur.get("lifetime_cache_hit_pct"))
    cur_7d_tok = _safe_float(cur.get("last_7d_tokens")) or 0.0

    if cur_7d_cache is not None and cur_7d_tok >= 1_000_000:
        if prev_7d_cache is not None and (cur_7d_cache - prev_7d_cache) <= -5.0:
            notes.append(
                f"Rolling 7d cache hit rate dropped {cur_7d_cache - prev_7d_cache:+.2f} pts (now {cur_7d_cache:.1f}%)"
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
        if d_base <= -3.0:
            notes.append(
                f"Lifetime cache hit rate dropped {d_base:+.2f} pts since baseline ({base_life_cache:.1f}% -> {cur_life_cache:.1f}%)"
            )
            has_alert = True

    verified = []
    if prev.get("rate_id") != cur.get("rate_id") and (prev.get("rate_id") or cur.get("rate_id")):
        notes.append("Reference rates changed. A new comparison starts with this reading.")
        has_alert = True
        quota_ok = False
    if "partial" in (prev.get("quality"), cur.get("quality")):
        notes.append("Skipping limit estimates because one scan was incomplete or missing records.")
        quota_ok = False
    if quota_ok:
        bad_pools = set(unknown_pools or ())
        for pool, label, display in (("gemini", "Gemini", "Gemini"), ("3p", "3P", "Claude & GPT")):
            if pool in bad_pools:
                notes.append(f"Skipping {display} limit estimates because an unpriced model was used in that pool.")
                continue
            short, week = pool + "_5h", pool + "_weekly"
            def assess(start):
                details = []
                alert, checked = _check_pool_window(
                    details, display, start, cur, short + "_rem", week + "_rem",
                    short + "_reset", week + "_reset", f"lifetime_{pool}_usd",
                    CAPS[short], CAPS[week], allow_idle_5h_start=True,
                )
                return alert, checked, details

            alert, checked, details = assess(prev)
            start = records.comparison_start(history, prev, cur, pool, CAPS)
            if start is not prev:
                cumulative, confirmed, combined = assess(start)
                if (not alert and (cumulative or confirmed)) or (alert and not cumulative and confirmed):
                    alert, checked = cumulative, confirmed
                    details = [f"{display} combined readings since {start.get('timestamp_local', 'the earlier check')}."]
                    details.extend(combined)
            notes.extend(details)
            has_alert |= alert
            if checked:
                verified.append(label)
            elif not alert and not details:
                notes.append(f"{display} limits not re-checked yet — waiting for a bit more phone usage before the next reset.")
    return notes, has_alert, verified


# --- Mobile-Friendly HTML Generator ---
def render_html(
    now_dt,
    version,
    quota,
    stats_all,
    monthly_pace_usd,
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
    monthly_pace_pools=None,
):
    active_budget_pools = [p for p in ("gemini", "3p") if CAPS[p + "_weekly"] > 0]
    daily_budget = sum(CAPS[p + "_weekly"] for p in active_budget_pools) / 7.0 if active_budget_pools else 0.0
    if active_budget_pools == ["gemini"]:
        budget_label = "Gemini daily budget"
    elif active_budget_pools == ["3p"]:
        budget_label = "Claude & GPT daily budget"
    else:
        budget_label = "Combined daily budget"

    level, banner_title, banner_sub = status_verdict or records.verdict(
        quota, has_alert, verified, [], CAPS, changes=changes
    )
    banner_cls = {"ok": "banner-ok", "info": "banner-info", "warn": "banner-warn"}.get(level, "banner-info")
    banner_notes_html = "".join(f"<li>{html.escape(c)}</li>" for c in changes)

    saved_notices_html = records.notice_summary(history_rows)

    # Daily chart data (up to last 16 days for spend+cache chart, full history for weekday & efficiency charts)
    all_day_items = sorted(by_day.items())
    day_items = all_day_items[-16:]
    chart_label = f"Last {len(day_items)} Days" if len(by_day) > 16 else f"All {len(day_items)} Days"
    daily_svg_html = dashboard.daily_spend_cache_chart(day_items, daily_budget=daily_budget, budget_label=budget_label)
    eff_chart_html = dashboard.cost_efficiency_chart(all_day_items)

    # Visual insight charts (weekly diff, 24h & Mon-Sun rhythm, chat fit, model donut, cache upside, cumulative value)
    hour_counts = [0] * 24
    for c in (all_calls or ()):
        if c.get("timed", True) and c.get("ts"):
            ts = c["ts"] / 1000.0 if c["ts"] > 1e12 else float(c["ts"])
            hour_counts[datetime.fromtimestamp(ts).astimezone().hour] += 1
    wd_entries = all_day_items[:-1] if (daily_stats.get("today_excluded") and len(all_day_items) > 1) else all_day_items
    wd_costs, wd_calls, wd_days = [0.0] * 7, [0] * 7, [0] * 7
    for day, d in wd_entries:
        wd = datetime.strptime(day, "%Y-%m-%d").weekday()
        wd_costs[wd] += d["cost"]
        wd_calls[wd] += d["calls"]
        wd_days[wd] += 1
    hourly_html = dashboard.hourly_rhythm(hour_counts, unit="calls")
    weekday_html = dashboard.weekday_rhythm(wd_costs, wd_calls, wd_days=wd_days)
    weekly_viz_html = dashboard.weekly_visual(analysis.get("week_viz") if analysis else None)
    chat_fit_html = dashboard.chat_fit_visual(analysis.get("chat_fit") if analysis else None)
    top_chats_html = dashboard.top_chats_visual(analysis.get("top_chats") if analysis else None)
    sub_split_html = dashboard.subagent_split_visual(analysis.get("sub_split") if analysis else None)
    ctx_depth_html = dashboard.context_depth_visual(analysis.get("ctx_depth") if analysis else None)
    speed_html = dashboard.speed_section_visual(analysis.get("speed") if analysis else None)
    tools_html = dashboard.tools_section_visual(analysis.get("tools") if analysis else None)
    plan_value_html = dashboard.plan_value_visual(
        CAPS, monthly_pace_usd, monthly_pace_pools=monthly_pace_pools, paid_inr=paid_inr, fx=fx, plan_cost=PLAN_USD
    )
    model_mix_items = [
        (mname, ms["cost"], ms["calls"], ms["thinking"], ms["visible"])
        for mname, ms in by_model
    ]
    model_mix_html = dashboard.model_mix_visual(model_mix_items, stats_all["cost"], stats_all["calls"])
    switch_note = ""
    if analysis:
        switch_note = next((s for s in analysis.get("reuse", ()) if "Staying on the same model" in s), "")
    cache_upside_html = dashboard.cache_upside_visual(
        analysis.get("cache_upside") if analysis else None, switch_note=switch_note
    )
    cum_chart_html = dashboard.cumulative_value_chart(
        [(day, d["cost"]) for day, d in all_day_items], plan_cost=PLAN_USD
    )

    # Open Model Trading-Card Deck (ALL models ever used — zero tables, zero collapsibles)
    tot_cost_all = max(1e-9, stats_all["cost"])
    recent_by_model = analysis.get("recent_by_model", {}) if analysis else {}
    max_model_cost = max((ms["cost"] for _, ms in by_model), default=0.0) or 1.0
    model_cards_html = []
    for mname, ms in by_model:
        avg_cost = ms["cost"] / ms["calls"] if ms["calls"] else 0.0
        spend_pct = ms["cost"] / tot_cost_all * 100.0
        bar_w = max(4.0, ms["cost"] / max_model_cost * 100.0) if ms["cost"] > 0 else 0.0
        is_gem = ms["pool"] == "gemini"
        pool_cls = "pool-g" if is_gem else "pool-p"
        bar_col = "var(--mint)" if is_gem else "var(--lav)"
        pool_badge = '<span class="tag tag-g">Gemini</span>' if is_gem else '<span class="tag tag-p">Claude/GPT</span>'
        est_badge = '' if ms.get("known_price", True) else '<span class="tag tag-est">Est. rate</span>'
        c7 = recent_by_model.get(mname, 0.0)
        c7_badge = f'<span class="tag">7d ${c7:.2f}</span>' if c7 >= 0.005 else ''
        out_lbl, out_val = (
            ("Think/Rep", f"{fmt_num(ms['thinking'])}/{fmt_num(ms['visible'])}")
            if ms["thinking"] > 0 else ("Reply", fmt_num(ms["visible"]))
        )
        model_cards_html.append(
            f'<div class="model-card {pool_cls}">'
            '<div class="mc-head">'
            f'<div><div class="mc-title">{html.escape(mname)}</div>'
            f'<div class="mc-badges">{pool_badge}{est_badge}{c7_badge}</div></div>'
            f'<div class="mc-cost"><strong>${ms["cost"]:.2f}</strong><span>{spend_pct:.1f}% share</span></div>'
            '</div>'
            f'<div class="stack-bar stack-xs">{f"<div style=\"width:{bar_w:.1f}%;background:{bar_col}\"></div>" if bar_w > 0 else ""}</div>'
            '<div class="mc-stats">'
            f'<div><span>Calls</span><b>{ms["calls"]:,d}</b></div>'
            f'<div><span>Cache</span><b>{ms["cache_hit_pct"]:.1f}%</b></div>'
            f'<div><span>Avg/Call</span><b>${avg_cost:.4f}</b></div>'
            f'<div><span>New in</span><b>{fmt_num(ms["fresh_in"])}</b></div>'
            f'<div><span>Cached</span><b>{fmt_num(ms["cache_read"])}</b></div>'
            f'<div><span>{out_lbl}</span><b>{out_val}</b></div>'
            '</div></div>'
        )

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

    partial_sub = " · averages exclude partial today" if daily_stats.get("today_excluded") else ""

    model_changes = dashboard.model_changes_visual(analysis.get("model_changes") if analysis else None)
    score_html = analysis.get("score", "") if analysis else ""
    cache_details_html = analysis.get("cache_details", "") if analysis else ""
    value_details_html = analysis.get("value_details", "") if analysis else ""

    all_models_deck = (
        '<div class="viz-sub">'
        f'<div class="row-between"><strong>All models used</strong>'
        f'<span class="pill pill-sun">{len(by_model)} {"model" if len(by_model) == 1 else "models"} · lifetime &amp; 7d</span></div>'
        '<div class="kpi-sub">Sorted by lifetime API-equivalent value (share bar scaled to top model).</div>'
        f'<div class="model-deck">{"".join(model_cards_html)}</div></div>'
    )

    now_ts = now_dt.timestamp()
    live_pools = [
        {
            "name": "Gemini",
            "rem_5h": quota.get("gemini_5h"),
            "reset_5h": fmt_reset(quota.get("gemini_5h_reset", ""), now_ts, quota.get("gemini_5h")),
            "rem_weekly": quota.get("gemini_weekly"),
            "reset_weekly": fmt_reset(quota.get("gemini_weekly_reset", ""), now_ts, quota.get("gemini_weekly")),
        },
        {
            "name": "Claude & GPT",
            "rem_5h": quota.get("3p_5h"),
            "reset_5h": fmt_reset(quota.get("3p_5h_reset", ""), now_ts, quota.get("3p_5h")),
            "rem_weekly": quota.get("3p_weekly"),
            "reset_weekly": fmt_reset(quota.get("3p_weekly_reset", ""), now_ts, quota.get("3p_weekly")),
        },
    ]
    for ep in quota.get("extra_pools") or ():
        live_pools.append({
            "name": ep["name"],
            "rem_5h": ep.get("rem_5h"),
            "reset_5h": fmt_reset(ep.get("reset_5h", ""), now_ts, ep.get("rem_5h")),
            "rem_weekly": ep.get("rem_weekly"),
            "reset_weekly": fmt_reset(ep.get("reset_weekly", ""), now_ts, ep.get("rem_weekly")),
        })
    live_quota = {
        "ok": bool(quota.get("ok")),
        "reason": quota.get("reason", ""),
        "pools": live_pools,
    }

    metadata = f"CLI {version} · {len(by_day)}d · {root_chats} chats + {sub_chats} subagents"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Antigravity — Usage Report</title>
{dashboard.header(PLAN_NAME, now_dt.strftime('%d %b %Y · %H:%M %Z'), metadata)}
{dashboard.overview(banner_cls, banner_title, banner_sub, banner_notes_html, heading_title="Overview")}
{dashboard.overview_cards(analysis or {}, stats_all, monthly_pace_usd, paid_inr, fx, cum_chart_html, live_quota=live_quota, plan_cost=PLAN_USD)}
</section>
{dashboard.heading("changes", "This week & rhythm")}
<div class="card">
  {weekly_viz_html}
</div>
{model_changes}
{f'<div class="card">{hourly_html}</div>' if hourly_html else ''}
{f'<div class="card">{weekday_html}</div>' if weekday_html else ''}
{f'<div class="card">{sub_split_html}</div>' if sub_split_html else ''}

</section>
{dashboard.heading("models", "Models & pace fit")}
{f'<div class="card">{chat_fit_html}</div>' if chat_fit_html else ''}
{f'<div class="card">{top_chats_html}</div>' if top_chats_html else ''}
{f'<div class="card">{model_mix_html}</div>' if model_mix_html else ''}
<div class="card">
  {score_html}
  {all_models_deck}
</div>

</section>
{dashboard.heading("value", "Cache & daily pace")}
<div class="card">
  {cache_upside_html}
  {cache_details_html}
</div>
{f'<div class="card">{ctx_depth_html}</div>' if ctx_depth_html else ''}

<div class="card">
  <div class="row-between"><strong>Token Volume % vs. Real Cost %</strong><span class="kpi-sub">New input + thinking &amp; replies drive {wc_fresh+wc_think+wc_vis:.1f}% of cost</span></div>
  <div style="margin-top:10px" class="row-between kpi-sub"><span><strong>By Token Volume</strong> ({fmt_num(stats_all['total'])} tokens)</span><span>Cache is {w_cache:.1f}% of all tokens</span></div>
  <div class="stack-bar">
    <div class="seg-cache" style="width:{w_cache:.2f}%" title="Cached Input"></div>
    <div class="seg-fresh" style="width:{w_fresh:.2f}%" title="New Input"></div>
    <div class="seg-think" style="width:{w_think:.2f}%" title="Hidden Thinking"></div>
    <div class="seg-vis" style="width:{w_vis:.2f}%" title="Visible Reply"></div>
  </div>
  <div class="row-between kpi-sub"><span><strong>By Estimated Cost</strong> (${stats_all['cost']:.2f} API value)</span><span>Thinking + Replies = {wc_think+wc_vis:.1f}% of cost (from {w_think+w_vis:.2f}% of tokens)</span></div>
  <div class="stack-bar">
    <div class="seg-cache" style="width:{wc_cache:.2f}%" title="Cached Input Cost"></div>
    <div class="seg-fresh" style="width:{wc_fresh:.2f}%" title="New Input Cost"></div>
    <div class="seg-think" style="width:{wc_think:.2f}%" title="Hidden Thinking Cost"></div>
    <div class="seg-vis" style="width:{wc_vis:.2f}%" title="Visible Reply Cost"></div>
  </div>
  <div class="vc-grid">
    <div class="vc-chip"><div class="vc-name">Cached</div><b>${stats_all['cost_cache']:.2f}</b><span>{wc_cache:.1f}% $ · {fmt_num(stats_all['cache_read'])} ({w_cache:.1f}%)</span></div>
    <div class="vc-chip"><div class="vc-name">New input</div><b>${stats_all['cost_fresh']:.2f}</b><span>{wc_fresh:.1f}% $ · {fmt_num(stats_all['fresh_in'])} ({w_fresh:.1f}%)</span></div>
    <div class="vc-chip"><div class="vc-name">Thinking</div><b>${stats_all['cost_thinking']:.2f}</b><span>{wc_think:.1f}% $ · {fmt_num(stats_all['thinking'])} ({w_think:.1f}%)</span></div>
    <div class="vc-chip"><div class="vc-name">Reply</div><b>${stats_all['cost_visible']:.2f}</b><span>{wc_vis:.1f}% $ · {fmt_num(stats_all['visible'])} ({w_vis:.1f}%)</span></div>
  </div>
</div>

<div class="card">
  <div class="row-between"><strong>Daily Pace</strong><span class="pill pill-sun">Avg ${daily_stats['mean_cal_usd']:.2f}/d · Typical ${daily_stats['med_cal_usd']:.2f}/d · Peak ${daily_stats['peak_usd']:.2f}</span></div>
  <div class="kpi-sub">Chart shows {chart_label.lower()}{partial_sub} · {daily_stats['active_days']} active / {daily_stats['rest_days']} rest days · {html.escape(budget_label)} ≈ ${daily_budget:.2f}/day (peak {daily_stats['peak_day']})</div>
  {daily_svg_html}
  {value_details_html}
</div>
{f'<div class="card">{eff_chart_html}</div>' if eff_chart_html else ''}

</section>
{dashboard.heading("speed", "Speed & latency")}
{speed_html}

</section>
{dashboard.heading("tools", "Tools & agent effort")}
{tools_html}

</section>
{dashboard.heading("limits", "Plan limits & value")}
{plan_value_html}
{trends}
<div class="card">
  {saved_notices_html}
  <div class="viz-box">
    <div class="row-between"><strong>How to read this report</strong><span class="pill pill-blue">Field guide</span></div>
    <div class="guide-grid">
      <div class="guide-card"><span class="guide-icon">{dashboard.icon("Check")}</span><div>Run <code>agy-watch status</code> for your saved check or <code>agy usage</code> for live % remaining.</div></div>
      <div class="guide-card"><span class="guide-icon">{dashboard.icon("Book")}</span><div>Dollar values use public API list prices so you can compare across models and weeks.</div></div>
      <div class="guide-card"><span class="guide-icon">{dashboard.icon("Shield")}</span><div>Cloud Agents and other devices use live quota without phone logs, which can cause a one-off mismatch.</div></div>
      <div class="guide-card"><span class="guide-icon">{dashboard.icon("Clock")}</span><div>Ignore single odd readings — look for 2+ shifts in the same direction.</div></div>
    </div>
  </div>
</div>

</section>
</main>
</div>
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
    calls, db_count, scan_diag = scan_all_calls(conv_meta, now_ts)

    stats_all = agg(calls)
    stats_5h = agg([c for c in calls if c["ts"] > now_ts - 5 * 3600])
    stats_7d = agg([c for c in calls if c["ts"] > now_ts - 7 * 86400])
    stats_30d = agg([c for c in calls if c["ts"] > now_ts - 30 * 86400])

    first_ts = calls[0]["ts"] if calls else now_ts
    span_days = min(30.0, max(1.0, (now_ts - first_ts) / 86400.0))
    monthly_pace_usd = stats_30d["cost"] * (30.0 / span_days)
    monthly_pace_pools = (
        stats_30d["gemini_cost"] * (30.0 / span_days),
        stats_30d["3p_cost"] * (30.0 / span_days),
    )

    root_chats = len({c["cid"] for c in calls if not c["is_sub"]})
    sub_chats = len({c["cid"] for c in calls if c["is_sub"]})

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
    # Peak always checks all_cal_entries so a record-breaking day shows immediately
    peak_entry = max(all_cal_entries, key=lambda x: x[1]["cost"]) if all_cal_entries else (today_str, agg([]))

    daily_stats = {
        "active_days": len(act_entries),
        "rest_days": len(stats_cal_entries) - len(act_entries),
        "today_excluded": today_excluded,
        "mean_cal_usd": statistics.mean(cal_costs),
        "med_cal_usd": statistics.median(cal_costs),
        "peak_day": peak_entry[0][5:],
        "peak_usd": peak_entry[1]["cost"],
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
    unknown_pools = {c["pool"] for c in calls if not c.get("known_price")}
    row.update(rate_id=rate, source="manual",
               quality="complete" if scan_ok and not dropped else "partial")
    ids = sorted({c["slug"] for c in calls if c["slug"]})
    row["model_ids"] = "|".join(ids)
    for pool in ("gemini","3p"):
        poolstats = agg([c for c in calls if c["pool"] == pool])
        row[pool+"_cache_usd"] = f'{poolstats["cost_cache"]:.8f}'
        row[pool+"_discount_usd"] = f'{poolstats["cache_saved"]:.8f}'
    analysis = insights.analyze(calls,by_day,by_model,now_ts,agg,CAPS,monthly_pace_usd,
                                args.paid_inr,args.inr_per_usd,step_stats=scan_diag.get("step_stats"),
                                plan_cost=PLAN_USD)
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
        unknown_pools=unknown_pools,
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

    points = list(records.comparisons(history, CAPS))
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
    value_glance = (f"**Value & cache:** {fmt_num(stats_all['total'])} tokens · ${stats_all['cost']:,.2f} API value "
                    f"(${monthly_pace_usd:,.0f}/mo pace = {monthly_pace_usd/PLAN_USD:.1f}× ${PLAN_USD:g} plan) · "
                    f"{stats_all['cache_hit_pct']:.1f}% cache saved ${stats_all['cache_saved']:,.2f} ({cache_mult:.1f}× budget stretch)")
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
        monthly_pace_usd,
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
        trends=records.trend_html(points, CAPS, rate),
        paid_inr=args.paid_inr,
        status_verdict=status_verdict,
        all_calls=calls,
        monthly_pace_pools=monthly_pace_pools,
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
        print(f"Gemini       (${g5_cap:g}/5h · ${gw_cap:g}/wk): {quota['gemini_5h']*100:.1f}% 5h ({fmt_reset(quota['gemini_5h_reset'], now_ts, quota['gemini_5h'])}) | {quota['gemini_weekly']*100:.1f}% wk ({fmt_reset(quota['gemini_weekly_reset'], now_ts, quota['gemini_weekly'])})")
        print(f"Claude & GPT (~${p5_cap:.2f}/5h · ~${pw_cap:.2f}/wk): {quota['3p_5h']*100:.1f}% 5h ({fmt_reset(quota['3p_5h_reset'], now_ts, quota['3p_5h'])}) | {quota['3p_weekly']*100:.1f}% wk ({fmt_reset(quota['3p_weekly_reset'], now_ts, quota['3p_weekly'])})")
    elif quota.get("reason") == "schema":
        print("Live quota: format changed (skipped appending to history.csv)")
    else:
        print("Live quota: unavailable (skipped appending to history.csv)")

    print(f"\nPhone totals ({len(by_day)}d, {stats_all['calls']:,d} calls): {fmt_num(stats_all['total'])} tok · ${stats_all['cost']:,.2f} API value · {stats_all['cache_hit_pct']:.1f}% cache (saved ${stats_all['cache_saved']:,.2f}, {cache_mult:.1f}× stretch)")
    print(f"Recent: 5h ${stats_5h['cost']:.2f} ({stats_5h['calls']} calls) | 7d ${stats_7d['cost']:.2f} ({stats_7d['calls']} calls) | 30d pace ${monthly_pace_usd:,.0f}/mo ({monthly_pace_usd/PLAN_USD:.1f}× ${PLAN_USD:g})")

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

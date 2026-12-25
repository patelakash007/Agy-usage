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
  python3 ~/Agy-usage/check_usage.py --no-cache
  python3 ~/Agy-usage/check_usage.py --baseline 2026-12-25
  python3 ~/Agy-usage/check_usage.py --changelog
  python3 ~/Agy-usage/check_usage.py --paid-inr 489
"""

import argparse
import hashlib
from itertools import count
import records
import observations
import insights
import answers
import daily
import dashboard
import report_views as views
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
import threading
import time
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
    ("gemini-neon", (3.00, 0.15, 15.00), "gemini"),
    ("gemini neon", (3.00, 0.15, 15.00), "gemini"),
    ("orchestrator (neon)", (3.00, 0.15, 15.00), "gemini"),
    ("gemini-pro-orchestrator-neon", (3.00, 0.15, 15.00), "gemini"),
    ("gemini-4-helium", (1.50, 0.075, 7.50), "gemini"),
    ("gemini 4 helium", (1.50, 0.075, 7.50), "gemini"),
    ("gemini-helium", (1.50, 0.075, 7.50), "gemini"),
    ("gemini helium", (1.50, 0.075, 7.50), "gemini"),
    ("gemini-4-hydrogen", (1.50, 0.075, 7.50), "gemini"),
    ("gemini 4 hydrogen", (1.50, 0.075, 7.50), "gemini"),
    ("gemini-hydrogen", (1.50, 0.075, 7.50), "gemini"),
    ("gemini hydrogen", (1.50, 0.075, 7.50), "gemini"),
    ("gemini-flash-worker", (1.50, 0.075, 7.50), "gemini"),
    ("gemini-4-carbon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini 4 carbon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini-carbon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini carbon", (4.00, 0.20, 20.00), "gemini"),
    ("orchestrator (carbon)", (4.00, 0.20, 20.00), "gemini"),
    ("gemini-4-argon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini 4 argon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini-argon", (4.00, 0.20, 20.00), "gemini"),
    ("gemini argon", (4.00, 0.20, 20.00), "gemini"),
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

# Model enum -> (label, slug) for steps-only calls (e.g. context compaction).
# Dynamic mappings learned from gen_metadata take priority over this table.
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


def canonical_model_label(label):
    """Merge labels that Antigravity shortened in later CLI versions."""
    return records.canonical_model_label(label)


_PRICE_CACHE = {}


def get_model_price_and_pool(label, slug):
    cache_key = (label, slug)
    cached = _PRICE_CACHE.get(cache_key)
    if cached is not None:
        return cached
    key = f"{label} {slug}".lower()
    for pat, rates, pool in MODEL_PRICES:
        if insights.match_model_pattern(pat, key):
            res = (rates, pool, True)
            _PRICE_CACHE[cache_key] = res
            return res
    slug_l = (slug or "").strip().lower()
    if slug_l in EXACT_SLUG_PRICES:
        rates, pool = EXACT_SLUG_PRICES[slug_l]
        res = (rates, pool, True)
        _PRICE_CACHE[cache_key] = res
        return res
    is_3p = (
        any(k in key for k in ("claude", "gpt", "opus", "sonnet", "haiku", "deepseek", "qwen", "llama", "mistral", "grok"))
        or bool(re.search(r"\bo[134]\b", key))
    )
    pool = "3p" if is_3p else "gemini"
    # Keep the pool classification for quota diagnostics, but never invent a
    # list price for a model that is not in the verified price table.
    res = (None, pool, False)
    _PRICE_CACHE[cache_key] = res
    return res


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
    except (OSError, subprocess.SubprocessError):
        # agy missing from PATH, not executable, or too slow: version stays unknown.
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
        "detail": "",
        "ok": False,
    }
    try:
        proc = subprocess.run(
            ["agy", "usage", "--json"], capture_output=True, text=True, timeout=25
        )
        if proc.returncode != 0:
            data["detail"] = f"agy exited with code {proc.returncode}"
            return data
        raw = proc.stdout
        idx = raw.find("{")
        if idx < 0:
            data["detail"] = "agy printed no JSON (not logged in?)"
            return data
        payload = json.loads(raw[idx:])
        groups = payload.get("command", {}).get("data", {}).get("groups", [])
        readings = {}
        gemini_descs = []
        tp_descs = []
        for g in groups:
            gname = g.get("name", "")
            gdesc = g.get("description", "")
            gname_l = gname.lower()
            is_extra = False
            if "gemini" in gname_l:
                if gdesc:
                    gemini_descs.append(gdesc)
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
                    if not isinstance(raw_frac, bool) and raw_frac is not None:
                        try:
                            ef = float(raw_frac)
                            if 0 <= ef <= 1:
                                if not is_extra:
                                    label = f"{gname}: {bid}" if gname else bid
                                    if label and label not in data["extra_groups"]:
                                        data["extra_groups"].append(label)
                                    is_extra = True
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
        if gemini_descs:
            data["gemini_models_desc"] = " · ".join(gemini_descs)
        if tp_descs:
            data["3p_models_desc"] = " · ".join(tp_descs)
        if CAPS.keys() <= readings.keys():
            data.update(readings)
            data["reason"] = ""
            data["ok"] = True
        elif readings:
            data.update(readings)
            data["reason"] = "partial"
            data["detail"] = "Only some quota meters were reported. Limits cannot be verified."
        else:
            data["reason"] = "schema"
            data["detail"] = ("agy usage returned no quota groups" if not groups
                              else "agy usage returned no recognized quota buckets")
    except FileNotFoundError:
        data["detail"] = "agy was not found on PATH"
    except subprocess.TimeoutExpired:
        data["detail"] = "agy usage timed out"
    except json.JSONDecodeError:
        data["detail"] = "agy usage returned invalid JSON"
    except Exception as e:  # unexpected shape: keep refreshing, but say why
        data["reason"] = "schema"
        data["detail"] = f"could not read agy usage ({type(e).__name__})"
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
        meta_error = type(e).__name__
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

    model_name = canonical_model_label(label or slug or "Unknown Model")
    rates, pool, known_price = get_model_price_and_pool(label, slug)
    r_in, r_ca, r_out = rates or (0.0, 0.0, 0.0)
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
        "split_known": 9 in u_v or 10 in u_v,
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
        "rates": rates,
        "timed": False,
    }


# Only fixed categories leave the decoder. Never export arbitrary tool names or arguments.
TOOL_TYPES = {
    b"run_command": "Terminal", b"read_file": "Read files", b"search_web": "Web research",
    b"edit_file": "Edit files", b"write_file": "Write files", b"update_steps": "Planning",
    b"manage_task": "Tasks", b"update_focus": "Planning", b"enter_plan_mode": "Planning",
    b"exit_plan_mode": "Planning", b"invoke_subagent": "Delegate", b"manage_subagents": "Delegate",
    b"define_subagent": "Delegate", b"generate_image": "Images", b"send_message": "Messages",
    b"ask_question": "Questions", b"schedule": "Scheduling", b"run_workflow": "Workflows",
    b"list_plugin_accounts": "Plugins", b"search_marketplace": "Plugins",
}
CONTEXT_TYPES = ("Other", "System instructions", "Tool definitions", "Rules", "External tools",
                 "Skills", "Helper definitions", "Messages", "Workflows", "Plugins", "Flows")


def _fields(blob):
    try:
        return {n: v for n, _, v in _decode_shallow(blob)} if isinstance(blob, bytes) else {}
    except (ValueError, IndexError):
        return {}


def _optional_time(blob, duration=False):
    if not isinstance(blob, bytes):
        return None
    try:
        value = (_parse_pb_dur if duration else _parse_pb_ts)(blob)
        if value and value < (86400 if duration else 4102444800):
            return value
    except ValueError:
        pass
    return None


def _context_split(blob, expected):
    if not expected or _fields(blob).get(2) != expected:
        return {}
    counts = Counter()
    for n, wt, value in _decode_shallow(blob):
        if n == 1 and wt == "b":
            group = _fields(value)
            code, size = group.get(2, 0), group.get(4, 0)
            if not isinstance(size, int) or not isinstance(code, int):
                return {}
            counts[CONTEXT_TYPES[code] if code < len(CONTEXT_TYPES) else "Other"] += size
    return dict(counts) if sum(counts.values()) == expected else {}


def _assignment(top):
    # Compare unordered experiment sets. Keep only a short fingerprint in memory.
    ids = set()
    for n, wt, v in top:
        if n != 8:
            continue
        if wt == "v":
            ids.add(v)
        elif wt == "b":
            pos = 0
            while pos < len(v):
                number, pos = _read_varint(v, pos)
                ids.add(number)
    if ids:
        return hashlib.blake2s(str(sorted(ids)).encode(), digest_size=12).digest()


def _enrich(rec, top, inner, ctx, runs, step):
    """Optional metadata must never cause a billed call to disappear."""
    run = next((v for n, wt, v in top if n == 4 and wt == "b" and v), None)
    key = runs[run] if run else step.get("run")
    if step.get("run") and key != step["run"]:
        key = None
    rec.update(run=key, started=step.get("started"), think_s=step.get("think_s"), preceding=step.get("preceding"),
               stage=step.get("stage"), failed=step.get("failed"), retries=None)
    if not inner:
        return
    rec["retries"] = next((v for n, wt, v in inner if n == 14 and wt == "v"), 0)
    if rec["is_sub"]:
        for n, wt, v in inner:
            if n == 20 and wt == "b":
                item = _fields(v)
                if item.get(1) == b"subagent_type":
                    rec["helper"] = {b"research": "Research", b"self": "General",
                                     b"image-generator": "Images"}.get(item.get(2), "Other")
    rec["compressed"] = ctx.get(2) == 2
    rec["context"] = _context_split(ctx.get(3), rec["ctx_used"])
    try:
        rec["assignment"] = _assignment(top)
    except ValueError:
        rec["assignment"] = None


SCAN_CACHE_VERSION = 4

_EVENT_FIELDS = (
    "kind", "state", "ts", "run", "failed", "eid", "end",
    "category", "duration", "queue", "started", "think_s", "preceding", "stage",
)
_UV_KEYS = (1, 2, 3, 5, 9, 10)


def _round_num(val):
    return round(val, 3) if isinstance(val, float) else val


def _pack_uv(u_v):
    if isinstance(u_v, list):
        return u_v
    row = [u_v.get(str(k), u_v.get(k)) for k in _UV_KEYS]
    while row and row[-1] is None:
        row.pop()
    return row


def _unpack_uv(raw):
    if isinstance(raw, dict):
        return {int(k): v for k, v in raw.items()}
    return {k: v for k, v in zip(_UV_KEYS, raw) if v is not None}


def _pack_gm(item):
    row = list(item)
    row[0] = _round_num(row[0])
    row[5] = _pack_uv(row[5])
    row[8] = _round_num(row[8])
    row[9] = _round_num(row[9])
    row[12] = "=" if row[12] == item[0] and row[12] is not None else _round_num(row[12])
    row[13] = _round_num(row[13])
    row[20] = row[20] or None
    while len(row) > 10 and row[-1] is None:
        row.pop()
    return row


def _unpack_gm(item):
    row = list(item)
    if len(row) < 22:
        row.extend([None] * (22 - len(row)))
    if row[12] == "=":
        row[12] = row[0]
    row[20] = row[20] or {}
    return row


def _cache_version_key(collect_steps=True):
    # Only bake timezone offset when collect_steps=True populates local by_day buckets.
    if collect_steps:
        offset = datetime.now().astimezone().utcoffset()
        minutes = int(offset.total_seconds() // 60) if offset is not None else 0
        return f"{SCAN_CACHE_VERSION}:{minutes}:1"
    return f"{SCAN_CACHE_VERSION}:0:0"


def _pack_event(event):
    ts = _round_num(event.get("ts"))
    row = [event.get(k) for k in _EVENT_FIELDS]
    row[2] = ts
    row[4] = int(bool(row[4]))
    for idx in (6, 10):
        val = _round_num(row[idx])
        row[idx] = "=" if val is not None and val == ts else val
    for idx in (8, 9, 11):
        row[idx] = _round_num(row[idx])
    while len(row) > 6 and row[-1] is None:
        row.pop()
    return row


def _unpack_event(row, cid, is_sub):
    event = {"cid": cid, "sub": is_sub}
    n = len(row)
    ts = row[2] if n > 2 else None
    for i, k in enumerate(_EVENT_FIELDS):
        if i < n:
            val = row[i]
            if k == "failed":
                event[k] = bool(val)
            elif val == "=" and k in ("end", "started"):
                event[k] = ts
            elif val is not None or i < 6:
                event[k] = val
        elif i < 6:
            event[k] = False if k == "failed" else None
    return event


def _local_day_key(ts):
    tm = time.localtime(ts)
    return f"{tm.tm_year:04d}-{tm.tm_mon:02d}-{tm.tm_mday:02d}"


def _db_sig(dbp, is_sub):
    st = os.stat(dbp)
    wal = dbp + "-wal"
    try:
        wst = os.stat(wal)
        ws = wst.st_size
        # An empty 0-byte WAL has no uncommitted data; ignore its mtime so
        # read-only SQLite opens on Termux don't invalidate the cache.
        wm = wst.st_mtime_ns if ws > 0 else 0
    except OSError:
        wm, ws = 0, 0
    return [st.st_mtime_ns, st.st_size, wm, ws, int(bool(is_sub))]


def _scan_one_db(dbp, cid, is_sub, collect_steps=True):
    """Extract all raw metadata from one conversation SQLite DB into a JSON-cacheable dict."""
    fallback_ts = os.path.getmtime(dbp)
    exits = Counter()
    events = []
    step_totals = [0, 0, 0, 0, 0, 0]  # total, prompts, turns, tools, compactions, errors
    tool_durs = []
    by_day = {}
    enum_steps = []
    enum_models = {}
    gm_items = []
    step_cands = []
    db_errors = 0
    row_errors = 0
    skipped_zero_tok = 0
    try:
        with closing(sqlite3.connect(f"file:{dbp}?mode=ro", uri=True)) as conn:
            resp_ts = {}
            steps_by_response = {}
            local_runs = defaultdict(count(1).__next__)
            previous = None
            turns = 0
            if any(r[1] == "data" for r in conn.execute("PRAGMA table_info(executor_metadata)")):
                for (blob,) in conn.execute("SELECT data FROM executor_metadata"):
                    reason = _fields(blob).get(1)
                    exits[reason if isinstance(reason, int) else 0] += 1
            step_ts_list = []
            step_cols = {r[1] for r in conn.execute("PRAGMA table_info(steps)")}
            has_full_steps = {"step_type", "error_details"}.issubset(step_cols)
            kind = "step_type" if "step_type" in step_cols else "NULL"
            status = "status" if "status" in step_cols else "NULL"
            error = "error_details IS NOT NULL" if "error_details" in step_cols else "0"
            payload = ("CASE WHEN step_type=15 THEN step_payload END"
                       if {"step_payload", "step_type"} <= step_cols else "NULL")
            step_sql = f"SELECT idx,{kind},{error},metadata,{status},{payload} FROM steps ORDER BY idx"
            for idx, st_type, has_err, meta, state, data in conn.execute(step_sql):
                ev_idx = len(events)
                event = dict(kind=st_type, state=state, cid=cid, sub=is_sub, ts=None, run=None,
                             failed=bool(has_err or state == 7))
                if st_type is not None:
                    events.append(event)
                else:
                    ev_idx = None
                if has_full_steps:
                    step_totals[0] += 1
                    if event["failed"]:
                        step_totals[5] += 1
                    if st_type == 14:
                        step_totals[1] += 1
                    elif st_type == 15:
                        step_totals[2] += 1
                    elif st_type == 132:
                        step_totals[3] += 1
                    elif st_type == 23:
                        step_totals[4] += 1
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
                    fields = {n: v for n, _, v in m}
                    execution = fields.get(12)
                    start = _optional_time(fields.get(32))
                    end = _optional_time(fields.get(8))
                    ts = t7 or t1
                    event["eid"] = step_eid
                    event.update(ts=ts or start or end, end=end, run=local_runs[execution] if execution else None)
                    if st_type == 14:
                        previous = "Message"
                    elif st_type == 132:
                        previous = TOOL_TYPES.get(_fields(fields.get(4)).get(2), "Other tools")
                        event["category"] = previous
                        if start and end and 0 <= end - start <= 86400:
                            event["duration"] = end - start
                        if start and t1 and 0 <= start - t1 <= 86400:
                            event["queue"] = start - t1
                    elif st_type == 15:
                        planner = _fields(_fields(data).get(20))
                        event.update(started=start or t1, think_s=_optional_time(planner.get(11), duration=True),
                                     preceding=previous, stage=0 if not turns else 1 if turns < 10 else 2)
                        turns += 1
                        previous = "Continuation"
                    if rid and (st_type == 15 or rid not in steps_by_response):
                        steps_by_response[rid] = event
                    if rid and ts and (st_type == 15 or rid not in resp_ts):
                        resp_ts[rid] = ts
                    if u_blob and ts:
                        step_ts_list.append(ts)
                    if u_blob:
                        u_v = {}
                        c_rid = rid or ""
                        for ufn, uwt, uv in _decode_shallow(u_blob):
                            if uwt == "v":
                                u_v[str(ufn)] = uv
                            elif ufn == 7 and uwt == "b" and not c_rid:
                                c_rid = uv.decode("utf-8", "replace")
                        step_cands.append([ts or fallback_ts, c_rid, u_v, bool(ts), ev_idx])
                    if collect_steps and has_full_steps:
                        dur = event.get("duration")
                        if st_type == 132 and dur is not None:
                            tool_durs.append(dur)
                        if step_eid and st_type in (15, 132):
                            enum_steps.append([step_eid, st_type, ts, dur, event["failed"]])
                        if ts and st_type in (14, 15, 132):
                            day_key = _local_day_key(ts)
                            ds = by_day.setdefault(day_key, [0, 0, 0, 0])
                            if st_type == 14:
                                ds[0] += 1
                            elif st_type == 15:
                                ds[1] += 1
                            elif st_type == 132:
                                ds[2] += 1
                            if event["failed"]:
                                ds[3] += 1
                except Exception:
                    row_errors += 1

            gm_rows = conn.execute("SELECT idx, data FROM gen_metadata ORDER BY idx").fetchall()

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
                ctx = {}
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
                                ctx = _fields(cv)
                                ctx_used = ctx[1] if isinstance(ctx.get(1), int) else 0
                                ctx_limit = ctx[4] if isinstance(ctx.get(4), int) else 0
                if not u_blob:
                    continue
                u_v = {}
                rid = ""
                for ufn, uwt, uv in _decode_shallow(u_blob):
                    if uwt == "v":
                        u_v[str(ufn)] = uv
                    elif ufn == 7 and uwt == "b":
                        rid = uv.decode("utf-8", "replace")
                eid = u_v.get("1")
                if eid and (label or slug):
                    prev_m = enum_models.get(str(eid))
                    if not prev_m or (slug and not prev_m[1]):
                        enum_models[str(eid)] = [label, slug]
                in_t = int(u_v.get("2", 0))
                out_t = int(u_v.get("3", 0))
                ca_t = int(u_v.get("5", 0))
                if in_t + ca_t + out_t == 0:
                    skipped_zero_tok += 1
                    continue
                ts = resp_ts.get(rid)
                if not ts and len(step_ts_list) == len(gm_rows):
                    ts = step_ts_list[pos]
                if not ts:
                    ts = fallback_ts
                step = steps_by_response.get(rid, {})
                run_raw = next((v for n, wt, v in top if n == 4 and wt == "b" and v), None)
                run_local = local_runs[run_raw] if run_raw else step.get("run")
                if step.get("run") and run_local != step["run"]:
                    run_local = None
                retries = next((v for n, wt, v in inner if n == 14 and wt == "v"), 0)
                helper = None
                if is_sub:
                    for n, wt, v in inner:
                        if n == 20 and wt == "b":
                            item = _fields(v)
                            if item.get(1) == b"subagent_type":
                                helper = {b"research": "Research", b"self": "General",
                                          b"image-generator": "Images"}.get(item.get(2), "Other")
                compressed = ctx.get(2) == 2
                context = _context_split(ctx.get(3), ctx_used)
                try:
                    assign = _assignment(top)
                    assign_hex = assign.hex() if assign else None
                except ValueError:
                    assign_hex = None
                gm_items.append([
                    ts, rid, eid, label, slug, u_v, ctx_used, ctx_limit, ttft_s, gen_s,
                    bool(resp_ts.get(rid)), run_local, step.get("started"), step.get("think_s"),
                    step.get("preceding"), step.get("stage"), step.get("failed"),
                    retries, helper, compressed, context, assign_hex,
                ])
            except Exception:
                row_errors += 1
        # Drop same-DB step candidates already covered by gen_metadata (99%+ of rows).
        if step_cands and gm_items:
            gm_rids = {item[1] for item in gm_items if item[1]}
            if gm_rids:
                step_cands = [sc for sc in step_cands if not (sc[1] and sc[1] in gm_rids)]
    except Exception:
        db_errors += 1
    return dict(
        exits={str(k): v for k, v in exits.items()},
        events=events,
        step_totals=step_totals if collect_steps else [0, 0, 0, 0, 0, 0],
        tool_durs=tool_durs if collect_steps else [],
        by_day=by_day if collect_steps else {},
        enum_steps=enum_steps if collect_steps else [],
        enum_models=enum_models,
        gm_items=gm_items,
        step_cands=step_cands,
        db_errors=db_errors,
        row_errors=row_errors,
        skipped_zero_tok=skipped_zero_tok,
    )


def _apply_windows_to_steps(step_stats, enum_steps_all, enum_to_model, windows, now):
    intervals = []
    for (pool, kind), window in (windows or {}).items():
        if kind == "weekly" and "old_start" in window:
            intervals.append((pool, "prior", window["old_start"], window["old_stop"]))
            intervals.append((pool, "recent", window["start"], now))
    raw_by_enum = {}
    for step_eid, st_type, ts, dur, failed in enum_steps_all:
        em = raw_by_enum.setdefault(step_eid, {"turns": 0, "tools": 0, "errors": 0, "tool_durs": []})
        for pool, period, start, stop in intervals:
            if ts and start <= ts <= stop:
                bucket = em.setdefault((pool, period), Counter())
                bucket["turns" if st_type == 15 else "tools"] += 1
        if st_type == 15:
            em["turns"] += 1
        elif st_type == 132:
            em["tools"] += 1
            if dur is not None:
                em["tool_durs"].append(dur)
        if failed:
            em["errors"] += 1
    step_stats["by_model"] = {}
    for eid, em in raw_by_enum.items():
        lbl, slg = enum_to_model.get(eid) or MODEL_ENUM_FALLBACK.get(eid) or (f"Model #{eid}", "")
        mname = canonical_model_label(lbl or slg or f"Model #{eid}")
        dst = step_stats["by_model"].setdefault(mname, {"turns": 0, "tools": 0, "errors": 0, "tool_durs": []})
        dst["turns"] += em["turns"]
        dst["tools"] += em["tools"]
        dst["errors"] += em["errors"]
        dst["tool_durs"].extend(em["tool_durs"])
        _, pool, _ = get_model_price_and_pool(lbl, slg)
        for period in ("prior", "recent"):
            if (pool, period) in em:
                dst.setdefault(period, Counter()).update(em[pool, period])


def scan_all_calls(conv_meta, now=None, windows=None, use_cache=False, save_cache=False, collect_steps=True):
    calls = []
    seen_resp = set()
    seen_unkeyed = Counter()
    enum_to_model = {}
    step_usage_candidates = []
    enum_steps_all = []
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
    run_numbers = count(1)
    events = []
    exits = Counter()
    scan_diag = {
        "db_errors": 0,
        "row_errors": 0,
        "skipped_zero_tok": 0,
        "steps_only_calls": 0,
        "unkeyed_calls": 0,
        "step_stats": step_stats, "events": events, "exits": exits,
        "enum_steps": enum_steps_all, "enum_to_model": enum_to_model,
    }
    db_files = sorted(glob.glob(os.path.join(AGY_DIR, "conversations", "*.db")))
    cache_path = records.ROOT / "archive" / "scan_cache.json"
    cache_dbs = {}
    cache_ver = _cache_version_key(collect_steps)
    if use_cache and cache_path.exists():
        try:
            loaded = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and loaded.get("version") == cache_ver and isinstance(loaded.get("dbs"), dict):
                cache_dbs = loaded["dbs"]
        except (OSError, ValueError, TypeError):
            cache_dbs = {}
    new_cache = {}
    cache_dirty = False

    for dbp in db_files:
        cid = os.path.basename(dbp)[:-3]
        is_sub = bool(conv_meta.get(cid, {}).get("parent_id"))
        sig = None
        cached = None
        if use_cache:
            try:
                sig = _db_sig(dbp, is_sub)
                entry = cache_dbs.get(cid)
                if isinstance(entry, dict) and entry.get("sig") == sig and isinstance(entry.get("data"), dict):
                    cached = entry["data"]
            except OSError:
                sig = None
        if cached is None:
            parsed = _scan_one_db(dbp, cid, is_sub, collect_steps=collect_steps)
            if sig is not None and not parsed["db_errors"] and not parsed["row_errors"]:
                new_cache[cid] = {
                    "sig": sig,
                    "data": {
                        **parsed,
                        "events": [_pack_event(ev) for ev in parsed["events"]],
                        "gm_items": [_pack_gm(it) for it in parsed["gm_items"]],
                        "step_cands": [[_round_num(sc[0]), sc[1], _pack_uv(sc[2]), sc[3], sc[4]] for sc in parsed["step_cands"]],
                    },
                }
                cache_dirty = True
        else:
            parsed = cached
            if sig is not None:
                new_cache[cid] = {"sig": sig, "data": parsed}

        scan_diag["db_errors"] += parsed["db_errors"]
        scan_diag["row_errors"] += parsed["row_errors"]
        scan_diag["skipped_zero_tok"] += parsed["skipped_zero_tok"]
        for k, v in parsed["exits"].items():
            exits[int(k)] += v
        if collect_steps:
            st = parsed["step_totals"]
            step_stats["total_steps"] += st[0]
            step_stats["user_prompts"] += st[1]
            step_stats["ai_turns"] += st[2]
            step_stats["tool_calls"] += st[3]
            step_stats["compactions"] += st[4]
            step_stats["error_steps"] += st[5]
            step_stats["tool_durs"].extend(parsed["tool_durs"])
            for dk, dv in parsed["by_day"].items():
                ds = step_stats["by_day"].setdefault(dk, {"prompts": 0, "turns": 0, "tools": 0, "errors": 0})
                ds["prompts"] += dv[0]
                ds["turns"] += dv[1]
                ds["tools"] += dv[2]
                ds["errors"] += dv[3]
            enum_steps_all.extend(parsed["enum_steps"])
        for eid_s, pair in parsed["enum_models"].items():
            eid = int(eid_s)
            prev_m = enum_to_model.get(eid)
            if not prev_m or (pair[1] and not prev_m[1]):
                enum_to_model[eid] = (pair[0], pair[1])

        run_map = {}
        def map_run(local_r):
            if local_r is None:
                return None
            if local_r not in run_map:
                run_map[local_r] = next(run_numbers)
            return run_map[local_r]

        ev_base = len(events)
        for ev in parsed["events"]:
            ev_obj = _unpack_event(ev, cid, is_sub) if isinstance(ev, list) else dict(ev)
            ev_obj["run"] = map_run(ev_obj.get("run"))
            events.append(ev_obj)

        for item in parsed["gm_items"]:
            (ts, rid, eid, label, slug, u_v_raw, ctx_used, ctx_limit, ttft_s, gen_s,
             timed, run_local, started, think_s, preceding, stage, failed,
             retries, helper, compressed, context, assign_hex) = _unpack_gm(item)
            u_v = _unpack_uv(u_v_raw)
            in_t = int(u_v.get(2, 0))
            out_t = int(u_v.get(3, 0))
            ca_t = int(u_v.get(5, 0))
            if rid and rid in seen_resp:
                continue
            if rid:
                seen_resp.add(rid)
            else:
                scan_diag["unkeyed_calls"] += 1
                sig_k = (cid, eid, in_t, out_t, ca_t, int(u_v.get(9, 0)), int(u_v.get(10, 0)))
                seen_unkeyed[sig_k] += 1
            rec = _build_call_record(
                ts, cid, is_sub, label, slug, u_v,
                ctx_used=ctx_used, ctx_limit=ctx_limit, ttft_s=ttft_s, gen_s=gen_s,
            )
            if rec:
                rec["timed"] = timed
                rec.update(
                    run=map_run(run_local), started=started, think_s=think_s,
                    preceding=preceding, stage=stage, failed=failed,
                    retries=retries, compressed=compressed, context=context,
                    assignment=bytes.fromhex(assign_hex) if assign_hex else None,
                )
                if helper is not None:
                    rec["helper"] = helper
                calls.append(rec)

        for ts, rid, u_v_raw, timed, ev_idx in parsed["step_cands"]:
            ev_obj = events[ev_base + ev_idx] if ev_idx is not None else {}
            step_usage_candidates.append((cid, is_sub, ts, rid, u_v_raw, timed, ev_obj))

    if save_cache and (cache_dirty or len(new_cache) != len(cache_dbs)):
        try:
            records.save(cache_path, json.dumps({"version": cache_ver, "dbs": new_cache}, separators=(",", ":")))
        except OSError:
            pass

    for event in events:
        eid = event.pop("eid", None)
        ident = enum_to_model.get(eid) or MODEL_ENUM_FALLBACK.get(eid)
        if ident and event["kind"] in (15, 132):
            event["model"] = canonical_model_label(ident[0] or ident[1])
            event["pool"] = get_model_price_and_pool(*ident)[1]

    if collect_steps:
        _apply_windows_to_steps(step_stats, enum_steps_all, enum_to_model, windows, now)

    for cid, is_sub, ts, rid, u_v_raw, timed, event in step_usage_candidates:
        try:
            u_v = _unpack_uv(u_v_raw)
            if rid and rid in seen_resp:
                continue
            in_t = int(u_v.get(2, 0))
            out_t = int(u_v.get(3, 0))
            ca_t = int(u_v.get(5, 0))
            if in_t + ca_t + out_t == 0:
                continue
            eid = u_v.get(1)
            if not rid:
                sig_k = (cid, eid, in_t, out_t, ca_t, int(u_v.get(9, 0)), int(u_v.get(10, 0)))
                if seen_unkeyed[sig_k] > 0:
                    seen_unkeyed[sig_k] -= 1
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
                _enrich(rec, (), (), {}, {}, event)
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
        "unpriced": sum(not c["known_price"] for c in calls),
        "gemini_unpriced": sum(not c["known_price"] for c in calls if c["pool"] == "gemini"),
        "3p_unpriced": sum(not c["known_price"] for c in calls if c["pool"] == "3p"),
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
    "lifetime_unpriced", "lifetime_gemini_unpriced", "lifetime_3p_unpriced",
]


def load_history():
    if not os.path.exists(HISTORY_CSV):
        return []
    with open(HISTORY_CSV, "r", newline="", encoding="utf-8") as f:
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
        refill = records.detect_bonus_refill(prev, cur, pool, cap_5h, cap_wk) if same_week else None
        if refill:
            kind_lbl = "full" if refill["full_reset"] else "partial"
            notes.append(
                f"{pool_label} bonus quota refill detected ({kind_lbl}, est. +${refill['usd']:.2f} / +{refill['pct']:.1%}, weekly reset unchanged). Skipped weekly limit check across the refill."
            )
        for valid, name, diff, remaining, cap in (
                (same_week and not refill, "weekly", pw - cw, cw, cap_wk), (same_short, "five-hour", p5 - c5, c5, cap_5h)):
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

        pool_caps = {pool + "_5h": cap_5h, pool + "_weekly": cap_wk}
        off_dev = (
            p_loc is not None and c_loc is not None
            and records._off_device((d5, dw, c_loc - p_loc), pool, pool_caps)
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
        if quota and quota.get("reason") == "partial":
            notes.append(quota["detail"])
        elif quota and quota.get("reason") == "schema":
            notes.append("Live quota format changed (`agy usage --json` returned unexpected bucket names) — update check_usage.py.")
        else:
            why = f" ({quota['detail']})" if quota and quota.get("detail") else ""
            notes.append(f"Live quota missing or incomplete (`agy usage --json` unavailable{why}) — could not verify live caps.")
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
        if scan_diag.get("unkeyed_calls"):
            notes.append(
                f"Warning: {scan_diag['unkeyed_calls']} call(s) had no response ID; "
                "duplicate matching is approximate — check if the CLI format changed."
            )
            has_alert = True

    if unknown_models:
        notes.append(
            "New unpriced model(s) seen in DBs (API value excluded): "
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
        if quota_ok and prev.get(key) and cur.get(key) and prev.get(key) != cur.get(key):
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
            if pool in bad_pools or records.unpriced_changed(prev, cur, pool):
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
            if start is not prev and not records.unpriced_changed(start, cur, pool):
                cumulative, confirmed, combined = assess(start)
                prev_spend = (
                    (_safe_float(cur.get(f"lifetime_{pool}_usd")) or 0.0)
                    - (_safe_float(prev.get(f"lifetime_{pool}_usd")) or 0.0)
                )
                if (
                    (not alert and (cumulative or confirmed))
                    or (alert and not cumulative and confirmed)
                    or (alert and cumulative and 0 <= prev_spend < 0.05 and combined)
                ):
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


def _build_live_quota(quota, now_ts):
    live_pools = [
        {
            "pool": "gemini",
            "name": "Gemini",
            "rem_5h": quota.get("gemini_5h"),
            "reset_5h": fmt_reset(quota.get("gemini_5h_reset", ""), now_ts, quota.get("gemini_5h")),
            "reset_5h_iso": quota.get("gemini_5h_reset", ""),
            "rem_weekly": quota.get("gemini_weekly"),
            "reset_weekly": fmt_reset(quota.get("gemini_weekly_reset", ""), now_ts, quota.get("gemini_weekly")),
            "reset_weekly_iso": quota.get("gemini_weekly_reset", ""),
        },
        {
            "pool": "3p",
            "name": "Claude & GPT",
            "rem_5h": quota.get("3p_5h"),
            "reset_5h": fmt_reset(quota.get("3p_5h_reset", ""), now_ts, quota.get("3p_5h")),
            "reset_5h_iso": quota.get("3p_5h_reset", ""),
            "rem_weekly": quota.get("3p_weekly"),
            "reset_weekly": fmt_reset(quota.get("3p_weekly_reset", ""), now_ts, quota.get("3p_weekly")),
            "reset_weekly_iso": quota.get("3p_weekly_reset", ""),
        },
    ]
    for ep in quota.get("extra_pools") or ():
        live_pools.append({
            "pool": "",
            "name": ep["name"],
            "rem_5h": ep.get("rem_5h"),
            "reset_5h": fmt_reset(ep.get("reset_5h", ""), now_ts, ep.get("rem_5h")),
            "reset_5h_iso": ep.get("reset_5h", ""),
            "rem_weekly": ep.get("rem_weekly"),
            "reset_weekly": fmt_reset(ep.get("reset_weekly", ""), now_ts, ep.get("rem_weekly")),
            "reset_weekly_iso": ep.get("reset_weekly", ""),
        })
    return {
        "ok": bool(quota.get("ok") or quota.get("reason") == "partial"),
        "reason": quota.get("reason", ""),
        "pools": live_pools,
    }


def _overview_warning_notes(changes, level):
    """Keep Overview banner focused on actionable warnings/changes (full log lives in Changes)."""
    if not changes or level == "ok":
        return []
    routine = ("limits not re-checked yet", "usage ratio matched", "limits match reference")
    important = [c for c in changes if not any(r in c.lower() for r in routine)]
    return important or list(changes)


# --- Mobile-Friendly HTML Generator ---
def render_html(
    now_dt,
    version,
    quota,
    stats_all,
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
    stability=None,
    rate_id="",
    db_count=None,
    scan_diag=None,
):
    active_budget_pools = [p for p in ("gemini", "3p") if CAPS[p + "_weekly"] > 0]
    daily_budget = sum(CAPS[p + "_weekly"] for p in active_budget_pools) / 7.0 if active_budget_pools else 0.0
    if active_budget_pools == ["gemini"]:
        budget_label = "Gemini daily ref budget"
    elif active_budget_pools == ["3p"]:
        budget_label = "Claude & GPT daily ref budget"
    else:
        budget_label = "Combined daily ref budget"

    now_ts = now_dt.timestamp()
    live_quota = _build_live_quota(quota, now_ts)
    analysis = dict(analysis or {})
    if analysis.get("forecast") is None:
        analysis["forecast"] = insights.quota_forecast(live_quota, CAPS, now_ts)
    if stability is None:
        pts = list(records.comparisons(history_rows or [], CAPS)) if history_rows else []
        stability = records.limit_stability(pts, CAPS, rate_id=rate_id or None)

    level, banner_title, banner_sub = status_verdict or records.verdict(
        quota, has_alert, verified, [], CAPS, changes=changes
    )
    banner_cls = {"ok": "banner-ok", "info": "banner-info", "warn": "banner-warn"}.get(level, "banner-info")
    ov_notes = [n for n in _overview_warning_notes(changes, level) if n != banner_sub]
    banner_notes_html = "".join(f"<li>{html.escape(c)}</li>" for c in ov_notes)

    all_day_items = sorted(by_day.items())
    day_items = all_day_items[-16:]
    ordered_days = list(reversed(all_day_items))

    data = analysis.get("observations", {})
    detail = analysis.get("daily")
    periods = analysis.get("periods")
    partial = quota.get("reason") == "partial"
    home = answers.home(detail, periods, analysis["forecast"], data, analysis.get("week_explain") or {}, partial) if detail else ""
    has_baseline = bool(analysis.get("baseline"))
    quota_html = answers.quotas(analysis["forecast"], () if has_baseline else stability, partial)
    quota_html += answers.baseline_and_resets(analysis.get("baseline"), analysis.get("bonus_resets"), partial, stability=stability)
    if not partial:
        quota_html += views.room_left(data, analysis["forecast"])
    if trends:
        quota_html += trends
    if detail:
        cycle = detail["cycles"][0]
        periods = dict(periods, plan=cycle["stats"], plan_title=(
            ("Calendar month" if detail.get("calendar") else "Subscription") +
            f' · {cycle["start"]:%d %b %Y} – {cycle["through"]:%d %b %Y}'))

    panels = {key: views.activity_panel(a) for key, a in data.get("activity", {}).items()}
    if detail:
        panels["plan"] = views.activity_panel(cycle["activity"])
    activity_html = dashboard.period_card(periods, panels)
    if detail:
        activity_html += answers.rhythm(by_day, detail["today"], today_excluded=daily_stats.get("today_excluded"))
    activity_html += dashboard.usage_view(
        day_items,
        daily_stats,
        analysis.get("spikes"),
        analysis.get("week_viz"),
        analysis.get("week_explain"),
        ordered_days,
        daily_budget,
        budget_label,
    )
    value_html = answers.receipt(detail, fx) if detail else ""
    is_public = bool(os.environ.get("AGY_PUBLIC_REPORT"))
    if not detail or not detail["plan_count"] or paid_inr or data.get("total_paid"):
        value_html += views.statement(stats_all, paid_inr, fx, PLAN_USD, data, public=is_public)
    value_html += dashboard.token_cost_mix_card(stats_all)
    value_html += dashboard.cache_efficiency_card(
        stats_all, analysis.get("cache_upside"), analysis.get("cache_gaps"),
        analysis.get("switch_impact"), analysis.get("cache_vs_overall"),
    )
    models_html = answers.profiles(detail, data) if detail else ""
    models_html += dashboard.model_tradeoffs_card(analysis.get("tradeoffs"))
    changes_html = ((answers.cycle_changes(detail) if detail else "")
                    + views.changes(data, include_experiments=False)
                    + views.timeline(data, 10))
    metadata = f"CLI {version} · {len(by_day)} days"
    plan_label = "Plan unverified" if partial else PLAN_NAME
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Antigravity — Usage Report</title>
{'<meta name="private-report" content="true">' if paid_inr or data.get("total_paid") or (detail and detail["plan_count"]) else ""}
{dashboard.header(plan_label, now_dt.strftime('%d %b %Y · %H:%M %Z'), metadata)}
{dashboard.heading("overview", "Your day")}
{home}
</section>
{dashboard.overview(banner_cls, banner_title, banner_sub, banner_notes_html, heading_title="Will my quota last?", anchor="quota")}
{quota_html}
</section>
{dashboard.heading("value", "What do I get for my money?")}
{value_html}
</section>
{dashboard.heading("activity", "What did AI do for me?")}
{activity_html}
</section>
{dashboard.heading("models", "How do my models work?")}
{models_html}
</section>
{dashboard.heading("changes", "What changed?")}
{changes_html}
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


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Antigravity CLI Usage & Quota Checker", allow_abbrev=False)
    parser.add_argument("--no-log", action="store_true", help="Do not append a row to history.csv")
    parser.add_argument("--changelog", action="store_true", help="Also fetch latest Antigravity CLI changelog headings")
    parser.add_argument("--paid-inr", type=float, default=None, help="Optional: your bill in INR to show alongside lifetime API value")
    parser.add_argument("--total-paid-inr", type=float, help="Total paid across the retained history. Shown in the report.")
    parser.add_argument("--inr-per-usd", type=float, default=85, help="INR conversion assumption for --paid-inr")
    parser.add_argument("--baseline", type=str, default=records.BASELINE_DATE, help="YYYY-MM-DD start date to compare new quota checks against earlier baseline")
    parser.add_argument("--no-cache", action="store_true", help="Rescan all local conversation DBs without using scan cache")
    args = parser.parse_args(argv)
    if args.baseline:
        try:
            args.baseline = datetime.strptime(args.baseline, "%Y-%m-%d").strftime("%Y-%m-%d")
        except ValueError:
            parser.error("--baseline must be a valid YYYY-MM-DD date.")
    if os.environ.get("AGY_PUBLIC_REPORT") and (args.paid_inr is not None or args.total_paid_inr is not None):
        parser.error("Payment flags are not allowed when rendering a public report.")
    if any(v is not None and (not math.isfinite(v) or v <= 0) for v in (args.inr_per_usd, args.paid_inr, args.total_paid_inr)):
        parser.error("Prices and conversion rates must be positive finite numbers.")
    return args


def refresh():
    args = parse_args()
    # Run network CLI queries in parallel with local SQLite scanning.
    remote = {}
    def _fetch_version():
        remote["version"] = get_agy_version()
    def _fetch_quota():
        remote["quota"] = get_live_quota()
    t_ver = threading.Thread(target=_fetch_version, daemon=True)
    t_qta = threading.Thread(target=_fetch_quota, daemon=True)
    t_ver.start()
    t_qta.start()

    now_dt = datetime.now().astimezone()
    now_ts = now_dt.timestamp()
    conv_meta, meta_error = load_conversation_meta()
    history = load_history()
    use_cache = not args.no_cache
    save_cache = use_cache and not args.no_log and not meta_error
    calls, db_count, scan_diag = scan_all_calls(
        conv_meta, now_ts, None, use_cache=use_cache, save_cache=save_cache, collect_steps=False
    )
    t_ver.join()
    t_qta.join()
    version = remote["version"]
    quota = remote["quota"]
    now_dt = datetime.now().astimezone()
    now_ts = now_dt.timestamp()
    live_quota_ctx = _build_live_quota(quota, now_ts)

    stats_all = agg(calls)
    # Keep historical CSV fields comparable. Dashboard periods come from reset times.
    stats_5h = agg([c for c in calls if c["ts"] > now_ts - 5 * 3600])
    stats_7d = agg([c for c in calls if c["ts"] > now_ts - 7 * 86400])
    stats_30d = agg([c for c in calls if c["ts"] > now_ts - 30 * 86400])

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
        ms["pool"] = mcalls[-1]["pool"]
        ms["known_price"] = all(c["known_price"] for c in mcalls)
        ms["rates"] = mcalls[-1]["rates"]
        by_model.append((mname, ms))
    by_model.sort(key=lambda x: -x[1]["cost"])

    # Group by local day (avoid partial-day bias before 18:00 when today's spend is still a small stub)
    d_buckets = defaultdict(list)
    for c in calls:
        if not c.get("timed") or c["ts"] > now_ts:
            continue
        day = _local_day_key(c["ts"])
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
    act_costs = [st["cost"] for _, st in act_entries]
    # Peak always checks all_cal_entries so a record-breaking day shows immediately
    peak_entry = max(all_cal_entries, key=lambda x: x[1]["cost"]) if all_cal_entries else (today_str, agg([]))

    daily_stats = {
        "active_days": len(act_entries),
        "rest_days": len(stats_cal_entries) - len(act_entries),
        "today_excluded": today_excluded,
        "mean_cal_usd": statistics.mean(cal_costs),
        "med_cal_usd": statistics.median(cal_costs),
        "med_active_usd": statistics.median(act_costs) if act_costs else 0.0,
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
        "lifetime_unpriced": stats_all["unpriced"],
        "lifetime_gemini_unpriced": stats_all["gemini_unpriced"],
        "lifetime_3p_unpriced": stats_all["3p_unpriced"],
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
    prev = history[-1] if history else None
    scan_ok = not scan_diag["row_errors"] and not scan_diag["db_errors"] and not meta_error
    dropped = bool(prev and len(calls) < (_safe_float(prev.get("lifetime_calls")) or 0))
    row.update(rate_id=rate, source="manual",
               quality="complete" if scan_ok and not dropped else "partial")
    ids = sorted({c["slug"] for c in calls if c["slug"]})
    row["model_ids"] = "|".join(ids)
    for pool in ("gemini","3p"):
        poolstats = agg([c for c in calls if c["pool"] == pool])
        row[pool+"_cache_usd"] = f'{poolstats["cost_cache"]:.8f}'
        row[pool+"_discount_usd"] = f'{poolstats["cache_saved"]:.8f}'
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
    stability = records.limit_stability(points, CAPS, rate_id=rate)
    refills = records.bonus_resets(history, CAPS)
    baseline = records.baseline_comparison(points, CAPS, since=args.baseline)
    active_budget_pools = [p for p in ("gemini", "3p") if CAPS[p + "_weekly"] > 0]
    daily_budget = sum(CAPS[p + "_weekly"] for p in active_budget_pools) / 7.0 if active_budget_pools else 0.0
    analysis = insights.analyze(
        calls, by_day, by_model, now_ts, agg, CAPS, None,
        args.paid_inr, args.inr_per_usd, step_stats=scan_diag.get("step_stats"),
        plan_cost=PLAN_USD, live_quota=live_quota_ctx, today_excluded=today_excluded,
        daily_budget=daily_budget, stability=stability, history_ok=scan_ok and not dropped, history=history,
        include_unused=False,
    )
    analysis["bonus_resets"] = refills
    analysis["baseline"] = baseline
    if not scan_ok or dropped:
        analysis["summary"].insert(0, "Some records are missing. Interpret local comparisons cautiously.")
        analysis["facts"].insert(0, analysis["summary"][0])

    periods = analysis["periods"]
    data = observations.build(
        calls, scan_diag, conv_meta, periods, history, now_ts, version, rate, stability, CAPS,
        include_experiments=False, include_unused=False, refills=refills,
    )
    observations.journal(data, now_ts, save=will_log and scan_ok and not dropped)
    plans = []
    if not os.environ.get("AGY_PUBLIC_REPORT"):
        try:
            plans = daily.cycles(records.ROOT / "plans.csv")
        except (OSError, ValueError, TypeError, KeyError, csv.Error):
            print("Could not read plans.csv. Check dates, overlaps and payment amounts. Showing calendar month.")
    events = scan_diag.get("events", [])
    analysis["daily"] = daily.build(calls, events, now_ts, agg, CAPS, data, observations.direct_runs(events), plans)
    data["total_paid"] = args.total_paid_inr
    analysis["observations"] = data
    # Keep raw per-model averages out of top-level summaries. Only reviewed shifts enter.
    if analysis["shifts"]:
        analysis["facts"] = [fact for fact in analysis["facts"] if fact not in analysis["shifts"]]
    analysis["shifts"] = [f"{name} · {metric} {change} across matched weekly samples."
                          for name, metric, change in data["alerts"] if metric != "Allowance"]
    for name, metric, _ in data["cautions"]:
        analysis["shifts"].append(f"{name} · {metric} depends on the sample. See Changes for repeat checks.")
    analysis["facts"].extend(analysis["shifts"])
    usage_rows = [("Today from 12 AM", periods["day"])]
    for pool in periods["pools"]:
        for kind, label in (("5h", "5-hour quota"), ("weekly", "Weekly quota")):
            if "stats" in pool[kind]:
                usage_rows.append((pool["name"] + " · " + label + " so far (est.)", pool[kind]["stats"]))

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
    elif quota.get("reason") == "partial":
        readings = [f'{p["name"]} {label} {p["rem_"+k]:.2%} ({p["reset_"+k]})'
                    for p in live_quota_ctx["pools"] for k, label in (("5h", "5h"), ("weekly", "week"))
                    if p["rem_"+k] is not None]
        quota_glance = "**Quota left:** " + " | ".join(readings) + " · Other meters unavailable."
    else:
        quota_glance = "**Quota left:** Unavailable (offline or CLI login issue)."

    today_cache = (analysis.get("cache_vs_overall") or {}).get("today")
    today_cache_note = ""
    if today_cache:
        saved = today_cache["saved_usd"]
        if saved is not None and abs(saved) >= 0.005:
            verb = f"${saved:,.2f} less" if saved > 0 else f"${abs(saved):,.2f} more"
            today_cache_note = f" (today {today_cache['hit_pct']:.1f}%, {today_cache['diff_pts']:+.1f} pts · {verb} than avg)"
        else:
            today_cache_note = f" (today {today_cache['hit_pct']:.1f}%, {today_cache['diff_pts']:+.1f} pts vs avg)"
    value_glance = (f"**Value & cache:** {fmt_num(stats_all['total'])} tokens · ${stats_all['cost']:,.2f} API value · "
                    f"{stats_all['cache_hit_pct']:.1f}% overall cache{today_cache_note}")

    top_models = [f"{name} · {n:,} calls in active weekly quotas" for name, n in data["active"].most_common(3)]
    if not top_models:
        top_models = analysis.get("simulations", [])[:3]
    model_glance = "**Most-used models:** " + (" | ".join(top_models) if top_models else "Not enough recent data yet.")
    change_glance = "**What changed:** " + (analysis["summary"][0] if analysis["summary"] else "Waiting for comparable weekly quota cycles.")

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
            usage_rows,
            first_day_str, history, changes, points, rate, CAPS, analysis["facts"],
            glance=glance,
            summary_lines=analysis["summary"] + analysis.get("shifts", []),
            model_lines=top_models,
            value_lines=analysis.get("worth", []) + analysis.get("reuse", []),
        )
    html_doc = render_html(
        now_dt,
        version,
        quota,
        stats_all,
        by_model,
        by_day,
        daily_stats,
        history,
        changes,
        has_alert,
        verified=verified,
        trends=records.trend_html(points, CAPS, rate_id=rate) if points else "",
        analysis=analysis,
        fx=args.inr_per_usd,
        paid_inr=args.paid_inr,
        status_verdict=status_verdict,
        stability=stability,
        rate_id=rate,
        db_count=db_count,
        scan_diag=scan_diag,
    )
    public_dir = os.environ.get("AGY_PUBLIC_DIR") if os.environ.get("AGY_PUBLIC_REPORT") else None
    records.save(os.path.join(public_dir, "report.html") if public_dir else REPORT_HTML, html_doc)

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
    elif quota.get("reason") == "partial":
        print(quota_glance.replace("**", ""))
    elif quota.get("reason") == "schema":
        print("Live quota: format changed (skipped appending to history.csv)")
    else:
        why = f" ({quota['detail']})" if quota.get("detail") else ""
        print(f"Live quota: unavailable{why} (skipped appending to history.csv)")

    print(f"\nPhone totals ({len(by_day)}d, {stats_all['calls']:,d} calls): {fmt_num(stats_all['total'])} tok · ${stats_all['cost']:,.2f} API value · {stats_all['cache_hit_pct']:.1f}% overall cache{today_cache_note}")
    if args.paid_inr and args.paid_inr > 0 and args.inr_per_usd > 0:
        print(f"Paid ₹{args.paid_inr:,.2f} vs ~₹{stats_all['cost'] * args.inr_per_usd:,.0f} lifetime API value (at ₹{args.inr_per_usd:g}/USD)")
    if args.total_paid_inr and args.total_paid_inr > 0 and args.inr_per_usd > 0:
        inr_val = stats_all["cost"] * args.inr_per_usd
        print(f"Total paid ₹{args.total_paid_inr:,.2f} vs ~₹{inr_val:,.0f} API value (est. ₹{inr_val / args.total_paid_inr:,.2f} per ₹1 paid)")
    for label, usage in usage_rows:
        print(f"{label} · ${usage['cost']:.2f} ({usage['calls']} calls)")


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
    if refills:
        total_bonus = sum(r["usd"] for r in refills)
        print(f"\nBonus resets detected ({len(refills)}, est. ~${total_bonus:.2f} credited):")
        for r in refills[-3:]:
            tag = "silent " if r["kind"] == "silent" else ""
            print(f"  - {r['end'][:16]} · {r['label']} · {tag}{'full' if r['full_reset'] else 'partial'} refill (est. +${r['usd']:.2f} / +{r['pct']:.1%})")
    if baseline:
        print(f"\nBaseline vs since {args.baseline}:")
        for b in baseline:
            print(f"  - {b['label']}: {b['status']} — {b['verdict']}")
    if args.changelog:
        print("\nLatest Antigravity changelog:")
        for h in check_remote_changelog():
            print(f"  {h}")

    print("\nView charts: agy-watch open")


if __name__ == "__main__":
    main()

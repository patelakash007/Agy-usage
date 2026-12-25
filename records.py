"""Local history and dashboard helpers. No prompts or conversation text are saved."""
import csv
import hashlib
import io
import json
import math
import os
import re
import statistics
import tempfile
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PUBLIC_CSV_FIELDS = {
    "history.csv": (
        "timestamp_local", "cli_version",
        "gemini_5h_rem", "gemini_weekly_rem", "gemini_5h_reset", "gemini_weekly_reset",
        "3p_5h_rem", "3p_weekly_rem", "3p_5h_reset", "3p_weekly_reset",
        "lifetime_calls", "lifetime_total_tokens", "lifetime_fresh_in", "lifetime_cache_read",
        "lifetime_cache_hit_pct", "lifetime_output", "lifetime_thinking", "lifetime_thinking_pct",
        "lifetime_api_usd", "lifetime_gemini_usd", "lifetime_3p_usd",
        "lifetime_unpriced", "lifetime_gemini_unpriced", "lifetime_3p_unpriced",
        "last_5h_tokens", "last_5h_usd", "last_7d_tokens", "last_7d_usd",
        "last_7d_cache_hit_pct", "last_30d_tokens", "last_30d_usd",
        "gemini_models", "3p_models", "rate_id", "quality", "source", "alerts", "model_ids",
        "gemini_cache_usd", "3p_cache_usd", "gemini_discount_usd", "3p_discount_usd",
    ),
    "daily_history.csv": (
        "day", "recorded", "rate_id", "calls", "fresh_in", "cache_read", "out",
        "thinking", "visible", "total", "cache_hit_pct", "cost", "gemini_cost",
        "3p_cost", "cache_saved",
    ),
    "cap_history.csv": (
        "start", "end", "pool", "rate_id", "spend_usd", "ratio", "cap_5h", "cap_weekly",
    ),
}
DEFAULT_CAPS = {
    "gemini_5h": 30.00,
    "gemini_weekly": 120.00,
    "3p_5h": 2.22,
    "3p_weekly": 4.45,
}
BASELINE_DATE = "2026-12-25"


MODEL_RENAMES = (
    (re.compile(r"Gemini Neon(?=\s(?!\d)|\(|$)"), "Gemini 4 Neon"),
    (re.compile(r"Gemini Carbon(?=\s(?!\d)|\(|$)"), "Gemini 4 Carbon"),
    (re.compile(r"Gemini Hydrogen(?=\s(?!\d)|\(|$)"), "Gemini 4 Hydrogen"),
    (re.compile(r"Gemini Argon(?=\s(?!\d)|\(|$)"), "Gemini 4 Argon"),
    (re.compile(r"Gemini 4 Helium(?=\s(?!\d)|\(|$)"), "Gemini Helium"),
)


def canonical_model_label(label):
    """Merge labels that Antigravity shortened in later CLI versions."""
    if not label:
        return label
    for pattern, replacement in MODEL_RENAMES:
        label = pattern.sub(replacement, label)
    return label


def canonical_model_text(text):
    if not text:
        return text
    for pattern, replacement in MODEL_RENAMES:
        text = pattern.sub(replacement, text)
    return text


def save(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf8", delete=False) as f:
        try:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def save_csv(path, rows):
    if rows:
        fields = list(rows[-1])
        for row in rows:
            fields.extend(k for k in row if k not in fields)
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n", restval="")
        writer.writeheader()
        writer.writerows(rows)
        save(path, buf.getvalue())


def public_findings(text):
    """Keep only the generated report when creating a public copy."""
    marker = "<!-- end automatic summary -->"
    summary, found, _ = text.partition(marker)
    if not found:
        raise ValueError("FINDINGS.md has no automatic-summary boundary")
    return summary + marker + "\n"


def public_csv(path):
    """Return only the explicitly aggregate columns allowed in public samples."""
    path = Path(path)
    allowed = PUBLIC_CSV_FIELDS.get(path.name)
    if allowed is None:
        raise ValueError(f"{path.name} is not a public aggregate CSV.")
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source, strict=True)
        if not reader.fieldnames:
            raise ValueError(f"{path.name} has no CSV header.")
        if len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"{path.name} has duplicate CSV columns.")
        fields = [name for name in reader.fieldnames if name in allowed]
        if not fields:
            raise ValueError(f"{path.name} has no public aggregate columns.")
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in reader:
            writer.writerow({name: row.get(name, "") for name in fields})
    return output.getvalue()


def rates(caps, models, exact, enums):
    text = json.dumps(dict(caps=caps, patterns=models, exact=exact, models=enums,
                           units=["fresh", "cached", "output"], currency="USD per million"),
                      sort_keys=True, indent=2) + "\n"
    return hashlib.sha256(text.encode()).hexdigest()[:16], text


def _whole(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def daily(days, stamp, rate):
    path = ROOT / "daily_history.csv"
    old = {}
    if path.exists():
        with path.open(newline="") as f:
            old = {r["day"]: r for r in csv.DictReader(f, strict=True)}
    start = min([*days, *old, stamp[:10]])
    day = date.fromisoformat(start)
    today = date.fromisoformat(stamp[:10])
    preserved = 0
    while day <= today:
        key = day.isoformat()
        day += timedelta(days=1)
        stats = days.get(key, {})
        prev = old.get(key)
        row = dict(day=key, recorded=stamp, rate_id=rate)
        for k in ("calls", "fresh_in", "cache_read", "out", "thinking", "visible", "total"):
            row[k] = str(stats.get(k, 0))
        for k in ("cache_hit_pct", "cost", "gemini_cost", "3p_cost", "cache_saved"):
            row[k] = f"{stats.get(k, 0):.8f}"
        if prev:
            if any(_whole(prev.get(k)) > _whole(row[k]) for k in ("calls", "total")):
                preserved += 1
                continue
            # Keep earlier prices when counts are unchanged so past daily totals stay frozen.
            if all(prev.get(k, "") == row[k] for k in (
                    "calls", "fresh_in", "cache_read", "out", "thinking", "visible", "total")):
                continue
            # Retain earlier daily totals when late calls or rate changes revise a day.
            recorded = str(prev.get("recorded") or "unknown").replace(":", "-")
            save(ROOT / "archive" / "days" / key / (recorded + ".json"),
                 json.dumps(prev, indent=2))
        old[key] = row
    save_csv(path, [old[d] for d in sorted(old)])
    return preserved


def idle_start(before, after, pool="3p"):
    try:
        elapsed = datetime.fromisoformat(after["timestamp_local"]) - datetime.fromisoformat(before["timestamp_local"])
        rk = pool + "_5h_reset"
        remk = pool + "_5h_rem"
        return (timedelta(0) < elapsed < timedelta(hours=5)
                and not before.get(rk) and bool(after.get(rk))
                and float(before[remk]) == 1)
    except (TypeError, KeyError, ValueError):
        return False


def _interval(before, after, pool):
    """Return meter drops and spend only for compatible full readings."""
    if (before.get("rate_id") or "") != (after.get("rate_id") or ""):
        return None
    if any(r.get("quality") == "partial" for r in (before, after)):
        return None
    drops = []
    try:
        for suffix in ("_5h", "_weekly"):
            k = pool + suffix
            reset = before.get(k+"_reset")
            if not (reset and reset == after.get(k+"_reset")):
                if suffix != "_5h" or not idle_start(before, after, pool):
                    return None
            a, b = float(before[k+"_rem"]), float(after[k+"_rem"])
            if not 0 < b <= a <= 1:
                return None
            drops.append(a-b)
        cost = "lifetime_" + pool + "_usd"
        delta = float(after[cost]) - float(before[cost])
    except (KeyError, TypeError, ValueError):
        return None
    unknown_key = "lifetime_" + pool + "_unpriced"
    before_unknown = before.get(unknown_key)
    after_unknown = after.get(unknown_key)
    if before_unknown in (None, "") and after_unknown in (None, ""):
        pass
    elif before_unknown in (None, ""):
        try:
            if int(after_unknown) != 0:
                return None
        except (TypeError, ValueError):
            return None
    elif after_unknown in (None, ""):
        return None
    else:
        try:
            if int(before_unknown) != int(after_unknown):
                return None
        except (TypeError, ValueError):
            return None
    if not math.isfinite(delta) or delta < 0:
        return None
    return (*drops, delta)


def _off_device(sample, pool, caps=None):
    """True when live quota dropped with zero or disproportionately tiny local phone spend."""
    short, week, delta = sample
    if (short > 1e-5 or week > 1e-5) and delta < 1e-6:
        return True
    if delta < 0.05 - 1e-9:
        ref = caps or DEFAULT_CAPS
        floor = ref[pool + "_5h"] / 3.0
        wk_floor = ref[pool + "_weekly"] / 3.0
        if (short > 1e-5 and delta / short < floor) or (week > 1e-5 and delta / week < wk_floor):
            return True
    return False


def intervals(history, pool, caps=None):
    """Accumulate small samples without crossing a reset, bad scan, rate revision or off-device drop."""
    anchor = last = None
    for current in history:
        if last is None:
            anchor = last = current
            continue
        pair = _interval(last, current, pool)
        if pair is None:
            anchor = current
            yield last, current, None
        else:
            combined = _interval(anchor, current, pool)
            if combined is None:
                anchor, combined = last, pair
            # Allow delayed meter catch-up when anchor -> last had phone spend with flat meters.
            prev_span = _interval(anchor, last, pool) if anchor is not last else None
            lag_catchup = (
                prev_span is not None
                and prev_span[0] <= 1e-5 and prev_span[1] <= 1e-5 and prev_span[2] > 1e-6
                and not _off_device(combined, pool, caps)
            )
            pair_off = not lag_catchup and _off_device(pair, pool, caps)
            if pair_off or _off_device(combined, pool, caps):
                yield last if pair_off else anchor, current, None
                anchor = current
            else:
                short, week, delta = combined
                ready = short >= .005 - 1e-9 and week > .0002 and delta >= .05 - 1e-9
                yield anchor, current, combined if ready else None
                if ready:
                    anchor = current
        last = current


def comparison_start(history, prev, cur, pool, caps=None):
    if not history or history[-1] != prev:
        return prev
    start = prev
    for start, _, _ in intervals([*history, cur], pool, caps):
        pass
    return start


def detect_bonus_refill(before, after, pool, cap_5h, cap_wk):
    """Detect same-reset-time weekly quota refills (both visible jumps and silent resets)."""
    if not before or not after or cap_5h <= 0 or cap_wk <= 0:
        return None
    if any(r.get("quality") == "partial" for r in (before, after)):
        return None
    pr_wk = before.get(pool + "_weekly_reset") or ""
    cr_wk = after.get(pool + "_weekly_reset") or ""
    if not (pr_wk and cr_wk and pr_wk == cr_wk):
        return None
    try:
        pw = float(before[pool + "_weekly_rem"])
        cw = float(after[pool + "_weekly_rem"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (0 <= pw <= 1 and 0 <= cw <= 1):
        return None
    pr_5h = before.get(pool + "_5h_reset") or ""
    cr_5h = after.get(pool + "_5h_reset") or ""
    same_5h = bool(pr_5h and cr_5h and pr_5h == cr_5h)
    try:
        c5 = float(after[pool + "_5h_rem"]) if after.get(pool + "_5h_rem") not in (None, "") else None
    except (TypeError, ValueError):
        c5 = None

    # Case 1: Weekly remaining % jumped up while keeping the exact same reset time.
    if cw - pw >= 0.002:
        full_reset = cw >= 0.9999
        pct = (1.0 - pw) if full_reset else (cw - pw)
        if not full_reset and not same_5h and c5 is not None and 0 < c5 < 1 and cw > 0:
            live_5_used = (1.0 - c5) * cap_5h
            live_w_used = (1.0 - cw) * cap_wk
            if abs(live_w_used - live_5_used) <= max(0.05, 0.08 * live_5_used):
                full_reset = True
                pct = 1.0 - pw
        return dict(
            pool=pool,
            label="Gemini" if pool == "gemini" else "Claude & GPT",
            kind="direct",
            full_reset=full_reset,
            pct=pct,
            usd=round(pct * cap_wk, 4),
            before_rem=pw,
            after_rem=cw,
            reset=cr_wk,
            start=before.get("timestamp_local", ""),
            end=after.get("timestamp_local", ""),
        )

    # Case 2: Silent refill — 5h reset happened, weekly meter dropped less than the new 5h spend.
    if not same_5h and c5 is not None and 0 < c5 < 1 and 0 < cw < 1:
        live_5_used = (1.0 - c5) * cap_5h
        live_w_drop = (pw - cw) * cap_wk
        live_w_used = (1.0 - cw) * cap_wk
        shortfall = live_5_used - live_w_drop
        prior_used = (1.0 - pw) * cap_wk
        # Guard against a 5h-only limit cut: if phone spend matches the weekly drop
        # while only the 5h meter dropped much faster, that's a 5h nerf, not a refill.
        if (before.get("rate_id") or "") == (after.get("rate_id") or ""):
            try:
                p_loc = before.get("lifetime_" + pool + "_usd")
                c_loc = after.get("lifetime_" + pool + "_usd")
                if p_loc not in (None, "") and c_loc not in (None, ""):
                    delta_loc = float(c_loc) - float(p_loc)
                    if (delta_loc > 0
                            and live_5_used > delta_loc * 1.15 + 0.05
                            and abs(live_w_drop - delta_loc) <= max(0.08, 0.08 * delta_loc)):
                        return None
            except (TypeError, ValueError):
                pass
        min_gap = max(0.10, 0.002 * cap_wk)
        if shortfall >= min_gap and prior_used >= min_gap:
            full_reset = abs(live_w_used - live_5_used) <= max(0.05, 0.08 * live_5_used)
            if full_reset or shortfall >= max(0.25, 0.005 * cap_wk):
                usd = min(prior_used, shortfall)
                return dict(
                    pool=pool,
                    label="Gemini" if pool == "gemini" else "Claude & GPT",
                    kind="silent",
                    full_reset=full_reset,
                    pct=usd / cap_wk,
                    usd=round(usd, 4),
                    before_rem=pw,
                    after_rem=cw,
                    reset=cr_wk,
                    start=before.get("timestamp_local", ""),
                    end=after.get("timestamp_local", ""),
                )
    return None


def bonus_resets(history, caps=None):
    """Return chronological list of same-reset-time bonus refills found in history."""
    ref = caps or DEFAULT_CAPS
    found = []
    for before, after in zip(history, history[1:]):
        for pool in ("gemini", "3p"):
            hit = detect_bonus_refill(before, after, pool, ref[pool + "_5h"], ref[pool + "_weekly"])
            if hit:
                found.append(hit)
    return found


def _fmt_signed_pct(val):
    if abs(val) < 0.0005:
        return "0.0%"
    return f"{val:+.1%}"


def baseline_comparison(points, caps, since=BASELINE_DATE):
    """Compare observed caps before `since` (baseline) against checks on/after `since`."""
    if not since:
        return []
    out = []
    for pool, label in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
        before = [p for p in points if p["pool"] == pool and p["end"][:10] < since]
        after = [p for p in points if p["pool"] == pool and p["end"][:10] >= since]
        if not before:
            continue
        base_5h = statistics.median(p["cap_5h"] for p in before)
        base_wk = statistics.median(p["cap_weekly"] for p in before)
        cur_5h = statistics.median(p["cap_5h"] for p in after) if after else None
        cur_wk = statistics.median(p["cap_weekly"] for p in after) if after else None
        diff_5h = (cur_5h / base_5h - 1.0) if (cur_5h and base_5h) else None
        diff_wk = (cur_wk / base_wk - 1.0) if (cur_wk and base_wk) else None

        if len(after) < 2 or diff_5h is None or diff_wk is None:
            status, level = "Tracking", "info"
            seen = "no comparable checks yet" if not after else f"1 check so far (~${cur_5h:.2f}/5h · ~${cur_wk:.2f}/wk)"
            verdict = f"Since {since}: {seen}. Need at least 2 checks to call a buff, nerf, or steady."
        else:
            low_5 = diff_5h <= -0.08
            low_w = diff_wk <= -0.08
            high_5 = diff_5h >= 0.08
            high_w = diff_wk >= 0.08
            d5_s, dw_s = _fmt_signed_pct(diff_5h), _fmt_signed_pct(diff_wk)
            if low_5 and low_w:
                status, level = "Possible nerf", "warn"
                verdict = f"Both limits dropped vs baseline ({d5_s} 5h, {dw_s} weekly)."
            elif high_5 and high_w:
                status, level = "Possible buff", "ok"
                verdict = f"Both limits increased vs baseline ({d5_s} 5h, {dw_s} weekly)."
            elif (low_5 and high_w) or (high_5 and low_w):
                status, level = "Ratio shifted", "info"
                verdict = f"5h ({d5_s}) and weekly ({dw_s}) moved in opposite directions vs baseline."
            elif low_5 or low_w:
                status, level = "Possible nerf", "warn"
                which = "5-hour" if low_5 else "Weekly"
                verdict = f"{which} limit dropped vs baseline ({d5_s} 5h, {dw_s} weekly)."
            elif high_5 or high_w:
                status, level = "Possible buff", "ok"
                which = "5-hour" if high_5 else "Weekly"
                verdict = f"{which} limit increased vs baseline ({d5_s} 5h, {dw_s} weekly)."
            else:
                status, level = "Holding steady", "ok"
                verdict = f"Holding steady vs your pre-{since} baseline ({d5_s} 5h, {dw_s} weekly)."

        base_rates = {p.get("rate_id") for p in before if p.get("rate_id")}
        cur_rates = {p.get("rate_id") for p in after if p.get("rate_id")}
        mixed_rates = bool(cur_rates and (base_rates != cur_rates or len(cur_rates) > 1))
        out.append(dict(
            pool=pool,
            label=label,
            since=since,
            base_count=len(before),
            cur_count=len(after),
            base_5h=base_5h,
            base_wk=base_wk,
            cur_5h=cur_5h,
            cur_wk=cur_wk,
            diff_5h=diff_5h,
            diff_wk=diff_wk,
            mixed_rates=mixed_rates,
            status=status,
            level=level,
            verdict=verdict,
        ))
    return out


def comparisons(history, caps=None):
    points = []
    for pool in ("gemini", "3p"):
        for before, after, sample in intervals(history, pool, caps):
            if sample is None:
                continue
            short, week, delta = sample
            points.append(dict(start=before["timestamp_local"], end=after["timestamp_local"],
                               pool=pool, rate_id=after.get("rate_id") or "legacy",
                               spend_usd=round(delta, 6), ratio=round(short/week, 5),
                               cap_5h=round(delta/short, 4), cap_weekly=round(delta/week, 4)))
    yield from sorted(points, key=lambda p: p["end"])


def _point_direction(point, caps):
    """Classify a comparable interval as 'normal', 'lower', 'higher', or 'mixed'."""
    pool = point["pool"]
    ref_5h = caps[pool + "_5h"]
    ref_wk = caps[pool + "_weekly"]
    exp_ratio = ref_wk / ref_5h
    d5 = point["cap_5h"] / ref_5h - 1
    dw = point["cap_weekly"] / ref_wk - 1
    ratio_off = abs(point["ratio"] - exp_ratio) > 0.25
    if abs(d5) <= 0.08 and abs(dw) <= 0.08 and not ratio_off:
        return "normal"
    if d5 < -0.08 and dw < -0.08:
        return "lower"
    if d5 > 0.08 and dw > 0.08:
        return "higher"
    if d5 < -0.08 and abs(dw) <= 0.08:
        return "lower_5h"
    if dw < -0.08 and abs(d5) <= 0.08:
        return "lower_wk"
    if d5 > 0.08 and abs(dw) <= 0.08:
        return "higher_5h"
    if dw > 0.08 and abs(d5) <= 0.08:
        return "higher_wk"
    return "mixed"


def repeated_shifts(points, caps, rate_id=None):
    """Detect only repeated same-direction shifts (2+ consecutive comparable intervals)."""
    repeated = {}
    for pool in ("gemini", "3p"):
        pool_pts = [p for p in points if p["pool"] == pool]
        if rate_id:
            samples = [p for p in pool_pts if p["rate_id"] == rate_id]
            if not samples and pool_pts:
                # If a fresh price-table update has zero checks yet, keep watching
                # the most recent rate set instead of silently hiding an active streak.
                latest_rid = pool_pts[-1]["rate_id"]
                samples = [p for p in pool_pts if p["rate_id"] == latest_rid]
        else:
            samples = pool_pts
        if len(samples) < 2:
            continue
        dirs = [_point_direction(p, caps) for p in samples]
        last_dir = dirs[-1]
        if last_dir in ("normal", "mixed"):
            continue
        # Count consecutive checks matching either the exact direction OR the same side
        # on 5h or weekly (e.g., 'lower' followed by 'lower_wk' still confirms a weekly cut).
        best = None
        candidates = (
            ("lower", ("lower",)),
            ("higher", ("higher",)),
            ("lower_5h", ("lower", "lower_5h")),
            ("lower_wk", ("lower", "lower_wk")),
            ("higher_5h", ("higher", "higher_5h")),
            ("higher_wk", ("higher", "higher_wk")),
        )
        for label, group in candidates:
            if last_dir not in group:
                continue
            streak = 0
            for d in reversed(dirs):
                if d in group:
                    streak += 1
                else:
                    break
            if streak >= 2 and (best is None or streak > best[1]):
                best = (label, streak, samples[-1])
        if best:
            repeated[pool] = best
    return repeated


def limit_stability(points, caps, rate_id=None):
    """Assess per-pool limit stability and confidence from comparable interval checks."""
    out = []
    for pool, label in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
        ref_5h = float(caps[pool + "_5h"])
        ref_wk = float(caps[pool + "_weekly"])
        all_pool = [p for p in points if p["pool"] == pool]
        cur_pool = [p for p in all_pool if (not rate_id or p["rate_id"] == rate_id)]
        matched_all = sum(_point_direction(p, caps) == "normal" for p in all_pool)
        matched_cur = sum(_point_direction(p, caps) == "normal" for p in cur_pool)
        med_5h_cur = statistics.median(p["cap_5h"] for p in cur_pool) if cur_pool else None
        med_wk_cur = statistics.median(p["cap_weekly"] for p in cur_pool) if cur_pool else None
        med_5h_all = statistics.median(p["cap_5h"] for p in all_pool) if all_pool else None
        med_wk_all = statistics.median(p["cap_weekly"] for p in all_pool) if all_pool else None
        latest = cur_pool[-1] if cur_pool else (all_pool[-1] if all_pool else None)
        streak = repeated_shifts(points, caps, rate_id=rate_id).get(pool)

        n_cur = len(cur_pool)
        n_all = len(all_pool)
        all_note = (
            f" All-time median across {n_all} checks is ~${med_5h_all:.2f}/5h · ~${med_wk_all:.2f}/wk."
            if n_all > n_cur and med_5h_all is not None and med_wk_all is not None
            else ""
        )

        if streak:
            direction_word = "lower" if streak[0].startswith("lower") else "higher"
            status = "Repeated shift"
            level = "warn"
            confidence = "High" if streak[1] >= 3 else "Medium"
            prior_note = " (from the previous price set; no checks at current prices yet)" if (rate_id and n_cur == 0) else ""
            summary = (
                f"{streak[1]} consecutive checks implied {direction_word} limits than reference{prior_note} "
                f"(latest ~${streak[2]['cap_5h']:.2f}/5h · ~${streak[2]['cap_weekly']:.2f}/wk)."
            )
            action = "Verify with a phone-only session (no Cloud Agents) before updating reference caps."
        elif n_cur >= 5 and ref_5h > 0 and ref_wk > 0:
            match_rate = matched_cur / n_cur
            med_dev = max(abs(med_5h_cur / ref_5h - 1.0), abs(med_wk_cur / ref_wk - 1.0))
            latest_ok = _point_direction(cur_pool[-1], caps) == "normal"
            if match_rate >= 0.65 and med_dev <= 0.08:
                status = "Stable"
                level = "ok"
                confidence = "High" if (n_cur >= 10 and match_rate >= 0.70) else "Medium"
                summary = (
                    f"{matched_cur} of {n_cur} checks at current prices matched reference "
                    f"(median ~${med_5h_cur:.2f}/5h · ~${med_wk_cur:.2f}/wk)."
                )
                action = "Limits are holding steady — no action needed."
            elif med_dev <= 0.08:
                status = "Mostly stable"
                level = "ok" if latest_ok else "info"
                confidence = "Medium"
                summary = (
                    f"Median (~${med_5h_cur:.2f}/5h · ~${med_wk_cur:.2f}/wk) matches reference across {n_cur} checks "
                    f"({matched_cur}/{n_cur} exact matches)."
                )
                action = "Isolated non-matches usually reflect brief meter lag or Cloud Agents."
            else:
                status = "Watch"
                level = "info"
                confidence = "Low"
                summary = (
                    f"Readings varied ({matched_cur}/{n_cur} matched; median ~${med_5h_cur:.2f}/5h · ~${med_wk_cur:.2f}/wk) "
                    "with no consecutive same-direction shift."
                )
                action = "Monitor over the next few phone-only checks and review cap_history.csv if drift repeats."
        elif n_cur >= 2 and ref_5h > 0 and ref_wk > 0:
            med_dev = max(abs(med_5h_cur / ref_5h - 1.0), abs(med_wk_cur / ref_wk - 1.0))
            latest_ok = _point_direction(cur_pool[-1], caps) == "normal"
            if latest_ok and med_dev <= 0.08:
                status = "Matching so far"
                level = "ok"
                confidence = "Medium" if (n_cur >= 3 and matched_cur >= 2) else "Low"
                summary = f"{matched_cur} of {n_cur} checks at current prices matched reference.{all_note}"
                action = "Collect at least 5 comparable checks at current prices for high confidence."
            elif latest_ok:
                status = "Latest matched"
                level = "ok"
                confidence = "Low"
                summary = f"Latest check matched reference ({matched_cur}/{n_cur} matched at current prices).{all_note}"
                action = "Small sample since the last price set — keep refreshing normally to build confidence."
            else:
                status = "Watch"
                level = "info"
                confidence = "Low"
                summary = (
                    f"Only {n_cur} checks at current prices ({matched_cur} matched); latest differed without a repeat.{all_note}"
                )
                action = "Wait for another comparable check in the same 5h window before assuming a limit change."
        else:
            status = "Needs more checks"
            level = "info"
            confidence = "Low"
            if n_all >= 2 and med_5h_all is not None and med_wk_all is not None:
                cur_part = "No checks at current prices yet" if n_cur == 0 else f"Only {n_cur} check at current prices"
                summary = (
                    f"{cur_part} ({n_all} all-time; "
                    f"median ~${med_5h_all:.2f}/5h · ~${med_wk_all:.2f}/wk)."
                )
            else:
                cur_part = "No comparable checks recorded yet" if n_all == 0 else f"Only {n_all} comparable check recorded so far"
                summary = f"{cur_part} — insufficient evidence to confirm stability."
            action = "Run refreshes before and after normal phone usage within one 5-hour window to verify."

        out.append(dict(
            pool=pool,
            label=label,
            ref_5h=ref_5h,
            ref_wk=ref_wk,
            all_count=n_all,
            cur_count=n_cur,
            matched_cur=matched_cur,
            matched_all=matched_all,
            med_5h_cur=med_5h_cur,
            med_wk_cur=med_wk_cur,
            med_5h_all=med_5h_all,
            med_wk_all=med_wk_all,
            latest=latest,
            streak=streak,
            status=status,
            level=level,
            confidence=confidence,
            summary=summary,
            action=action,
        ))
    return out


def verdict(quota, has_alert, verified, points, caps, rate_id=None, scan_ok=True, changes=()):
    """Return a calm plain-English (level, headline, detail) tuple for top-level summaries."""
    if not quota.get("ok"):
        if quota.get("reason") == "partial":
            return "warn", "Live quota incomplete", quota["detail"]
        if quota.get("reason") == "schema":
            return (
                "warn",
                "Live quota format changed",
                "`agy usage --json` returned unexpected bucket names. Local stats still updated; update check_usage.py.",
            )
        return (
            "warn",
            "Live quota unavailable",
            "Could not reach `agy usage --json`. Local phone stats still updated.",
        )
    if not scan_ok:
        return (
            "warn",
            "Local history scan was incomplete",
            "Some local conversation records could not be read. Limit checks were paused.",
        )
    repeated = repeated_shifts(points, caps, rate_id=rate_id)
    if repeated:
        parts = []
        for pool, (direction, streak, latest) in repeated.items():
            label = "Gemini" if pool == "gemini" else "Claude & GPT"
            word = "lower than reference" if direction.startswith("lower") else "higher than reference"
            parts.append(f"{label} implied caps were {word} across {streak} checks in a row "
                         f"(latest ~${latest['cap_5h']:.2f}/5h · ~${latest['cap_weekly']:.2f}/wk)")
        return (
            "warn",
            "Repeated limit shift — worth investigating",
            "; ".join(parts) + ". Could reflect a limit/pricing change or recurring off-device usage.",
        )
    if has_alert:
        joined = " ".join(changes).lower()
        if any(k in joined for k in (
            "cli version", "models changed", "unpriced", "new quota pool",
            "reference rates changed", "cache hit", "cache rate",
            "new model identifiers", "quota format",
        )):
            return (
                "info",
                "Something changed — review the note below",
                "CLI version, available models, caching, or pricing setup updated since the previous check.",
            )
        return (
            "info",
            "No confirmed limit change (isolated mismatch)",
            "This check didn't line up cleanly with phone logs — often from Cloud Agents, a reset, or brief meter lag. Wait for a repeat before worrying.",
        )
    if verified:
        refs = []
        if "Gemini" in verified:
            refs.append(f"Gemini ${caps['gemini_5h']:g}/5h · ${caps['gemini_weekly']:g}/wk")
        if "3P" in verified:
            refs.append(f"Claude & GPT ~${caps['3p_5h']:g}/5h · ~${caps['3p_weekly']:g}/wk")
        ref_note = f" ({' | '.join(refs)})" if refs else ""
        return (
            "ok",
            f"Everything looks normal ({', '.join(verified)} verified)",
            f"Observed usage matches your reference limits{ref_note}.",
        )
    return (
        "ok",
        "Everything looks normal",
        "No limit cut detected. Waiting for a bit more phone-only usage before the next reset to re-verify limits.",
    )


def notice_summary(history):
    """Group saved notices for display without changing the original records."""
    rows = [r for r in history if r.get("alerts")][-10:]
    if not rows:
        return ""
    topics = {
        "CLI or model updates": ("cli version", "models changed", "new model", "unpriced", "new quota pool", "quota format"),
        "Changes to reference rates": ("reference rates changed",),
        "Cache changes": ("cache hit", "cache rate", "cache drift"),
        "Missing records": ("missing", "partial", "failed to open/read", "failed to decode"),
        "Resets or adjustments": ("early reset", "adjustment", "bonus quota refill"),
        "Limit or meter differences": ("implied", "usually ", "quota dropped", "stayed flat", "live meter dropped", "local cost fell"),
    }
    groups = {}
    for row in rows:
        text = row["alerts"].lower()
        matches = [topic for topic, words in topics.items() if any(w in text for w in words)]
        for topic in matches or ["Other notices"]:
            groups.setdefault(topic, []).append(row["timestamp_local"])
    items = "".join(f'<span class="notice-chip">{topic} · {len(dates)} {"checks" if len(dates)!=1 else "check"}'
                    f' · latest {escape(dates[-1][5:16])}</span>' for topic, dates in groups.items())
    return (f'<div class="viz-box"><div class="row-between"><strong>Saved notices · last {len(rows)} flagged checks</strong>'
            f'<span class="pill pill-sun">{len(groups)} {"topic" if len(groups) == 1 else "topics"}</span></div>'
            f'<div class="notice-chips">{items}</div>'
            '<p class="kpi-sub" style="margin-top:8px">One check can cover several topics. '
            'Full notes remain in history.csv.</p></div>')


def trend_html(points, caps, rate_id=None):
    out = ['<div class="grid-2">']
    for pool, name in (("gemini", "Gemini"), ("3p", "Claude &amp; GPT")):
        all_pool = [p for p in points if p["pool"] == pool]
        samples = all_pool[-30:]
        out.append(f'<div class="card"><strong>{name}</strong>')
        if not samples:
            out.append('<p class="kpi-sub">Waiting for two checks with enough phone usage before either reset.</p></div>')
            continue
        rate = rate_id or samples[-1]["rate_id"]
        recent = [p for p in samples if p["rate_id"] == rate]
        if len(recent) >= 2:
            normal = sum(_point_direction(p, caps) == "normal" for p in recent)
            streak = repeated_shifts(recent, caps, rate).get(pool)
            if streak:
                direction = "lower" if streak[0].startswith("lower") else "higher"
                status = f"{streak[1]} consecutive estimates look {direction}. Worth checking."
            elif _point_direction(recent[-1], caps) == "normal":
                status = "Latest check matches the reference."
            else:
                status = "Latest check differs. No consistent shift yet."
            med_5h = statistics.median(p["cap_5h"] for p in recent)
            med_wk = statistics.median(p["cap_weekly"] for p in recent)
            out.append(f'<div class="impact"><strong>{normal} of {len(recent)} checks matched</strong>'
                       f'<div>{status}</div><div class="kpi-sub">Median ~${med_5h:.2f}/5h · ~${med_wk:.2f}/wk · non-matches can reflect meter lag, off-device use, or a limit change</div></div>')
        else:
            out.append('<p class="kpi-sub">Too few checks at current prices to establish a pattern.</p>')
        # Start a separate line for each contiguous pricing period.
        runs = []
        for i, sample in enumerate(samples):
            if not runs or sample["rate_id"] != samples[i-1]["rate_id"]:
                runs.append([])
            runs[-1].append(i)
        real_rates = []
        for sample in samples:
            rid = sample["rate_id"]
            if rid != "legacy" and rid not in real_rates:
                real_rates.append(rid)
        if len(real_rates) > 1:
            out.append('<p class="kpi-sub">Reference rates changed. Vertical markers separate price sets.</p>')
        rate_labels = {"legacy": "Legacy"}
        for idx_r, rid in enumerate(real_rates, 1):
            rate_labels[rid] = f"Set {idx_r}"
        for key, title, color in (("5h", "5 hours", "accent"), ("weekly", "Weekly", "purple")):
            ref = caps[pool+"_"+key]
            values = [s["cap_"+key] for s in samples]
            high = max(ref*1.3, max(values)*1.12, 1.0)
            w, h = 320, 124
            pl, pr, pt, pb = 42, 12, 12, 22
            pw, ph = w - pl - pr, h - pt - pb
            y = lambda v: pt + ph * (1.0 - v / high)
            xs = [pl + pw / 2.0] if len(values) == 1 else [pl + pw * i / (len(values) - 1) for i in range(len(values))]
            band_top = max(pt, y(ref * 1.15))
            band_bot = min(pt + ph, y(ref * 0.85))
            ref_y = y(ref)
            ref_lbl = f"${ref:g}"
            high_lbl = f"${high:.0f}" if high >= 10 else f"${high:.2f}"
            top_tick = (
                f'<text x="{pl-5}" y="{pt+3:.1f}" text-anchor="end" font-size="8.5" font-weight="700" fill="var(--muted)">{high_lbl}</text>'
                if abs(pt - ref_y) >= 12 else ''
            )
            bot_tick = (
                f'<text x="{pl-5}" y="{pt+ph+3:.1f}" text-anchor="end" font-size="8.5" font-weight="700" fill="var(--muted)">$0</text>'
                if abs((pt + ph) - ref_y) >= 12 else ''
            )
            if len(samples) == 1:
                x_ticks = f'<text x="{xs[0]:.1f}" y="{h-6}" text-anchor="middle" font-size="8.5" font-weight="700" fill="var(--muted)">{escape(samples[0]["end"][5:10])}</text>'
            else:
                x_ticks = (
                    f'<text x="{xs[0]:.1f}" y="{h-6}" text-anchor="start" font-size="8.5" font-weight="700" fill="var(--muted)">{escape(samples[0]["end"][5:10])}</text>'
                    f'<text x="{xs[-1]:.1f}" y="{h-6}" text-anchor="end" font-size="8.5" font-weight="700" fill="var(--muted)">{escape(samples[-1]["end"][5:10])}</text>'
                )

            typical = (f'<div class="kpi-sub">Typical ${statistics.median(p["cap_"+key] for p in recent):.2f}</div>'
                       if len(recent) >= 2 else '')
            out.append(f'<div class="row-between" style="margin-top:10px"><strong>{title} · latest ${values[-1]:.2f}</strong>'
                       f'<span class="pill pill-sun">Ref {ref_lbl}</span></div>'
                       f'{typical}'
                       f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{title} estimated caps">'
                       f'<rect x="{pl}" y="{band_top:.1f}" width="{pw}" height="{max(2.0, band_bot-band_top):.1f}" fill="var(--mint)" fill-opacity=".22" stroke="var(--mint)" stroke-width="0.9" stroke-opacity=".5"/>'
                       f'<line x1="{pl}" y1="{pt:.1f}" x2="{w-pr}" y2="{pt:.1f}" stroke="var(--line)" stroke-dasharray="4 4"/>'
                       f'<path d="M{pl} {pt+ph:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="2" stroke-linecap="round"/>'
                       f'{top_tick}{bot_tick}'
                       f'<text x="{pl-5}" y="{ref_y+3:.1f}" text-anchor="end" font-size="8.5" font-weight="850" fill="var(--ink)">{ref_lbl}</text>'
                       f'<path d="M{pl} {ref_y:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="1.5" stroke-opacity=".7" stroke-dasharray="5 4"/>')
            for run in runs:
                if run[0]:
                    boundary = (xs[run[0]-1] + xs[run[0]]) / 2
                    out.append(f'<path d="M{boundary:.1f} {pt} V{pt+ph}" stroke="var(--primary)" stroke-width="1.8" stroke-dasharray="4 3">'
                               '<title>New reference rates</title></path>')
                if len(run) > 1:
                    dots = " ".join(f"{xs[i]:.1f},{y(values[i]):.1f}" for i in run)
                    out.append(f'<polyline points="{dots}" stroke="var(--{color})" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round" fill="none"/>')
            for x,v,s in zip(xs, values, samples):
                out.append(f'<circle cx="{x:.1f}" cy="{y(v):.1f}" r="3.8" fill="var(--surface)" stroke="var(--border-ink)" stroke-width="1.8">'
                           f'<title>{escape(s["end"])} · ${v:.2f} · {escape(s["rate_id"])}</title></circle>')
            out.append(f'{x_ticks}</svg>')
        shown_lbl = f"latest {len(samples)} of {len(all_pool)} checks" if len(all_pool) > len(samples) else f"{len(samples)} checks shown"
        latest_rows = list(reversed(samples))[:8]
        row_items = []
        for s in latest_rows:
            rid_lbl = rate_labels.get(s["rate_id"], s["rate_id"])
            dir_cls = _point_direction(s, caps)
            dot_cls = ("status-dot dot-low" if dir_cls.startswith("lower") else
                       "status-dot dot-high" if dir_cls.startswith("higher") else
                       "status-dot dot-mix" if dir_cls == "mixed" else "status-dot")
            row_items.append(
                '<div class="reading-row">'
                f'<span class="{dot_cls}" title="{escape(dir_cls)}"></span>'
                f'<div class="reading-main"><strong>{escape(s["end"][5:16])}</strong> '
                f'<span>5h ${s["cap_5h"]:.2f} · wk ${s["cap_weekly"]:.2f} · {s["ratio"]:.2f}×</span></div>'
                f'<span class="reading-set" title="{escape(s["rate_id"])}">{escape(rid_lbl)}</span>'
                '</div>'
            )
        extra_note = (f'Latest {len(latest_rows)} of {len(samples)} shown · full log in cap_history.csv'
                      if len(samples) > len(latest_rows) else f'{shown_lbl} · last saved {escape(samples[-1]["end"][:16])}')
        out.append('<div class="readings-head"><span>Recent readings</span><span>Price set</span></div>'
                   f'<div class="reading-list">{"".join(row_items)}</div>'
                   f'<div class="kpi-sub" style="margin-top:6px">{extra_note}</div></div>')
    return "".join(out) + """</div><p class="kpi-sub">Each dot compares two saved checks in the same reset window.
    Dashed lines show reference limits. Shading marks ±15% for scale. A match needs both estimates within 8% and the ratio within 0.25 of its reference.
    One odd dot can reflect Cloud Agents or meter lag. Look for repeated shifts in the same direction.</p>"""


def findings(stamp, version, quota, stats, rolling, start, history, changes, points, rate, caps, facts=(),
             glance=None, summary_lines=(), model_lines=(), value_lines=()):
    path = ROOT / "FINDINGS.md"
    marker = "<!-- end automatic summary -->"
    quick_marker = "<!-- end quick status -->"
    original = path.read_text() if path.exists() else ""
    if marker in original:
        notes = original.split(marker, 1)[1]
    elif "## 3. Earlier" in original:
        notes = "\n\n## 3. Earlier" + original.split("## 3. Earlier", 1)[1]
    else:
        notes = "\n\n" + original

    lines = [
        "# Antigravity usage on this phone",
        "",
        f"Updated {stamp} local time · CLI {version} · {len(history)} saved quota readings",
        "",
    ]

    if glance:
        lines.append("## At a glance")
        lines.append("")
        for item in glance:
            lines.append(f"- {item}")
        lines.append("")

    lines += [
        "## 1. Live quota & status",
        "",
        "| Pool | 5 hours left | Week left | Comparable checks |",
        "| --- | ---: | ---: | ---: |",
    ]
    for pool, label in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
        def left(key):
            v = quota.get(pool+"_"+key)
            return f"{v:.2%}" if v is not None else "Unavailable"
        count = sum(p["pool"] == pool for p in points)
        lines.append(f'| {label} | {left("5h")} | {left("weekly")} | {count} |')

    g_ratio = (caps["gemini_weekly"] / caps["gemini_5h"]) if caps["gemini_5h"] > 0 else 0.0
    p_ratio = (caps["3p_weekly"] / caps["3p_5h"]) if caps["3p_5h"] > 0 else 0.0
    lines += [
        "",
        f'Reference limits: Gemini ${caps["gemini_5h"]:g}/5h and ${caps["gemini_weekly"]:g}/week ({g_ratio:g}:1). '
        f'Claude & GPT: ~${caps["3p_5h"]:.2f}/5h and ~${caps["3p_weekly"]:.2f}/week ({p_ratio:.2g}:1).',
        "",
        quick_marker,
        "",
    ]

    if changes:
        lines.append("### Latest check notes")
        lines.append("")
        lines.extend("- " + n for n in changes)
        lines.append("")

    if summary_lines:
        lines.append("### What changed & why")
        lines.append("")
        lines.extend("- " + s for s in summary_lines)
        lines.append("")

    if model_lines:
        lines.append("### Most-used models")
        lines.append("")
        lines.extend("- " + m for m in model_lines)
        lines.append("")

    if value_lines:
        lines.append("### Value & caching")
        lines.append("")
        lines.extend("- " + v for v in value_lines)
        lines.append("")
    elif facts:
        lines.append("### What stands out")
        lines.append("")
        lines.extend("- " + fact for fact in facts)
        lines.append("")

    lines += [
        "## 2. Usage in retained conversations",
        "",
        "| Period | Calls | Tokens | Cache hit | Gemini | Claude & GPT | Total |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, s in [(f"Since {start}", stats), *rolling]:
        lines.append(f'| {label} | {s["calls"]:,} | {s["total"]:,} | {s["cache_hit_pct"]:.2f}% | '
                     f'${s["gemini_cost"]:.2f} | ${s["3p_cost"]:.2f} | ${s["cost"]:.2f} |')
    lines += [
        "",
        "| Token type | Tokens | Estimated cost |",
        "| --- | ---: | ---: |",
    ]
    for label, key, cost in (("Fresh input", "fresh_in", "fresh"), ("Cached input", "cache_read", "cache"),
                             ("Thinking", "thinking", "thinking"), ("Visible output", "visible", "visible")):
        lines.append(f'| {label} | {stats[key]:,} | ${stats["cost_"+cost]:.2f} |')
    lines += [
        "",
        f'Overall input cache hit rate: **{stats["cache_hit_pct"]:.1f}%**. '
        f'Reference rates: [{rate}.json](archive/rates/{rate}.json). '
        "Open [the dashboard](report.html) for charts or [the guide](README.md) for commands.",
        "",
        marker,
    ]
    save(path, "\n".join(lines) + notes)

"""Local-day comparisons and subscription periods. Only aggregates leave this module."""
import calendar
import csv
import math
import time as _time
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from statistics import median

from insights import weekly_cost_bridge
from observations import activity, med

TOOLS = ("Read files", "Terminal", "Write or edit", "Other")
POOLS = {"gemini": "Gemini", "3p": "Claude & GPT"}


def tool_mix(steps):
    counts = dict.fromkeys(TOOLS, 0)
    for e in steps:
        if e["kind"] != 132:
            continue
        category = e.get("category")
        if category in ("Edit files", "Write files"):
            category = "Write or edit"
        counts[category if category in TOOLS else "Other"] += 1
    return counts


def _parse_bound(raw, is_end=False):
    text = (raw or "").strip()
    if not text:
        raise ValueError
    if len(text) == 10:
        d = date.fromisoformat(text)
        return datetime.combine(d, time.max if is_end else time.min), False
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is not None:
        raise ValueError
    return dt, True


def cycles(path):
    """Private, inclusive local dates or local timestamps. A missing payment is allowed."""
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            start_dt, start_timed = _parse_bound(row.get("start"), is_end=False)
            end_dt, end_timed = _parse_bound(row.get("end"), is_end=True)
            paid_raw = (row.get("paid_inr") or "").strip()
            paid = float(paid_raw) if paid_raw else None
            if end_dt <= start_dt or (paid is not None and (not math.isfinite(paid) or paid <= 0)):
                raise ValueError
            flag = (row.get("transition") or "").strip().lower()
            if flag not in ("", "no", "yes"):
                raise ValueError
            if flag == "yes" and (end_timed or start_dt.date() == end_dt.date()):
                raise ValueError
            rows.append((start_dt, end_dt, paid, flag == "yes", start_timed, end_timed))
    rows.sort(key=lambda r: r[0])
    if not rows or any(a[1] >= b[0] for a, b in zip(rows, rows[1:])):
        raise ValueError
    return rows


def day(ts):
    tm = _time.localtime(ts)
    return date(tm.tm_year, tm.tm_mon, tm.tm_mday)


def _clock(dt, timed):
    return dt.strftime("%H:%M") if timed else ""


def period_data(group, steps, direct, start_dt, end_dt, paid, today, agg, caps, earliest,
                start_timed=False, end_timed=False):
    start, end = start_dt.date(), end_dt.date()
    lo, hi = start_dt.timestamp(), end_dt.timestamp()
    subset = [c for c in group if lo <= c["ts"] <= hi]
    events = [e for e in steps if lo <= e["ts"] <= hi]
    stats = agg(subset)
    days = ((end_dt - start_dt).total_seconds() / 86400
            if (start_timed or end_timed) else (end - start).days + 1)
    return dict(start=start, end=end, lo=lo, hi=hi,
                start_time=_clock(start_dt, start_timed), end_time=_clock(end_dt, end_timed),
                paid=paid, through=min(end, today), stats=stats,
                recorded_from=max(start, earliest) if earliest and earliest <= end else None,
                partial=earliest is None or earliest > start,
                priced=all(c["known_price"] for c in subset),
                activity=activity(subset, events, direct),
                potential={key: caps[key + "_weekly"] * days / 7 for key in POOLS})


def typical(group, steps, direct):
    """Per-call medians and elapsed time for single-model messages only."""
    def middle(key):
        return med(c["values"].get(key) for c in group)
    a = activity(group, steps, direct)
    return {
        "First token": middle("First token"), "Speed": middle("Speed"),
        "Thinking time": middle("Thinking time"), "Reasoning tokens": middle("Reasoning tokens"),
        "Reply tokens": middle("Reply tokens"),
        "Input tokens": med(c["fresh_in"] + c["cache_read"] for c in group),
        "Input reused": middle("Input reused"),
        "Calls / message": a["median_calls"], "Tools / message": a["median_tools"],
        "Message time": a["duration"],
    }


def pace(group, all_dated, today, caps, call_day=None):
    """Replay the phone's call counts at one model's observed mean cost."""
    if not group or not all(c["known_price"] for c in group):
        return {}
    pool = group[0]["pool"]
    cost = sum(c["cost"] for c in group) / len(group)
    if call_day is not None:
        counts = Counter(d for c in all_dated if (d := call_day[id(c)]) < today)
    else:
        counts = Counter(d for c in all_dated if (d := day(c["ts"])) < today)
    if not counts or not cost or not caps.get(pool + "_weekly") or not caps.get(pool + "_5h"):
        return {}
    # A rolling peak is a workload stress test, independent of live reset windows.
    times = sorted(c["ts"] for c in all_dated)
    left = peak = 0
    for i, ts in enumerate(times):
        while times[left] <= ts - 18000:
            left += 1
        peak = max(peak, i - left + 1)
    week = caps[pool + "_weekly"] / cost
    short = caps[pool + "_5h"] / cost
    return dict(usual=median(counts.values()) * 7 / week, heavy=max(counts.values()) * 7 / week,
                burst=peak / short, short=int(short), week=int(week), days=len(counts))


def build(calls, events, now, agg, caps, data, direct, plans=()):
    day_cache = {}
    def cached_day(ts):
        key = int(ts)
        d = day_cache.get(key)
        if d is None:
            d = day(ts)
            day_cache[key] = d
        return d

    today = datetime.fromtimestamp(now).date()
    yesterday = today - timedelta(days=1)
    cutoff = (datetime.fromtimestamp(now) - timedelta(days=1)).timestamp()
    dated = [c for c in calls if c.get("timed") and c["ts"] <= now]
    steps = [e for e in events if e.get("ts") and e["ts"] <= now]
    call_day = {id(c): cached_day(c["ts"]) for c in dated}
    step_day = {id(e): cached_day(e["ts"]) for e in steps}
    first = min(call_day.values(), default=None)
    models = defaultdict(set)
    for c in calls:
        if c.get("run") and not c["is_sub"]:
            models[c["run"]].add(c["model"])
    for e in events:
        if e.get("run") and not e["sub"] and e.get("model"):
            models[e["run"]].add(e["model"])

    def pair(items, day_map):
        return ([c for c in items if day_map[id(c)] == yesterday and c["ts"] <= cutoff],
                [c for c in items if day_map[id(c)] == today])

    before, current = pair(dated, call_day)
    ok = data["history_ok"]
    now_dt = datetime.fromtimestamp(now)
    result = dict(previous=agg(before) if ok and first and first < yesterday else None,
                  yesterday=yesterday, today=today, profiles={}, cycles=[], transitions=[], gaps=[],
                  drivers=weekly_cost_bridge(before, current, agg) if ok and first and first < yesterday else None)
    for name in data["profiles"]:
        batch = [c for c in calls if c["model"] == name]
        linked = {r for r in direct if models[r] == {name}}
        selected = [c for c in dated if c["model"] == name]
        samples = pair(selected, call_day)
        days = defaultdict(list)
        for c in selected:
            days[call_day[id(c)]].append(c)
        series = {}
        for key in ("Speed", "First token", "Reasoning tokens", "Reply tokens", "Input reused"):
            series[key] = [med(c["values"][key] for c in days[today - timedelta(days=i)])
                           for i in range(13, -1, -1)]
        # Include the user message even when the CLI leaves its model blank.
        actions = pair([e for e in steps if e.get("run") in linked and not e["sub"]], step_day)
        result["profiles"][name] = dict(
            mix=tool_mix(e for e in events if e.get("model") == name),
            samples=[len(g) for g in samples], series=series if ok else {},
            comparison=[typical(g, es, linked) for g, es in zip(samples, actions)] if ok else [],
            pace=pace(batch, dated, today, caps, call_day=call_day) if ok else {})
    ranges = []
    transition_days = set()
    for row in plans:
        raw_start, raw_end, paid, *rest = row
        is_transition = bool(rest[0]) if rest else False
        start_timed = bool(rest[1]) if len(rest) > 1 else isinstance(raw_start, datetime)
        end_timed = bool(rest[2]) if len(rest) > 2 else isinstance(raw_end, datetime)
        start_dt = raw_start if isinstance(raw_start, datetime) else datetime.combine(raw_start, time.min)
        end_dt = raw_end if isinstance(raw_end, datetime) else datetime.combine(raw_end, time.max)
        if start_dt > now_dt:
            continue
        if is_transition:
            end_day = end_dt.date()
            transition_days.add(end_day)
            if end_day <= today:
                result["transitions"].append((end_day, agg([c for c in dated if call_day[id(c)] == end_day])))
            end_dt = datetime.combine(end_day - timedelta(days=1), time.max)
            end_timed = False
        ranges.append((start_dt, end_dt, paid, start_timed, end_timed))
    # Track dated calls falling in any gap between paid plans (e.g., Free-plan days).
    for older_r, newer_r in zip(ranges, ranges[1:]):
        lo, hi = older_r[1].timestamp(), newer_r[0].timestamp()
        gap_calls = [c for c in dated if lo < c["ts"] < hi and call_day[id(c)] not in transition_days]
        if gap_calls:
            gap_start = older_r[1] if older_r[4] else datetime.combine(older_r[1].date() + timedelta(days=1), time.min)
            if not older_r[4]:
                while gap_start.date() in transition_days:
                    gap_start += timedelta(days=1)
            gap_end = newer_r[0] if newer_r[3] else datetime.combine(newer_r[0].date() - timedelta(days=1), time.max)
            result["gaps"].append(dict(
                after=newer_r[0].date(),
                start=gap_start.date(), start_time=_clock(gap_start, older_r[4]),
                end=gap_end.date(), end_time=_clock(gap_end, newer_r[3]),
                stats=agg(gap_calls),
                priced=all(c["known_price"] for c in gap_calls),
            ))
    # Calendar fallback is a separate view. Never compare it with a paid cycle.
    result["calendar"] = not ranges or ranges[-1][1] < now_dt
    if result["calendar"]:
        cal_start = datetime.combine(today.replace(day=1), time.min)
        cal_end = datetime.combine(today.replace(day=calendar.monthrange(today.year, today.month)[1]), time.max)
        ranges.append((cal_start, cal_end, None, False, False))
    for start_dt, end_dt, paid, start_timed, end_timed in reversed(ranges):
        result["cycles"].append(period_data(dated, steps, direct, start_dt, end_dt, paid, today,
                                            agg, caps, first, start_timed, end_timed))
    plans_only = result["cycles"][int(result["calendar"]):]
    result["plan_count"] = len(plans_only)
    result["comparisons"] = []
    if ok:
        for newer, older in zip(plans_only, plans_only[1:]):
            change = compare_plans(older, newer, dated, steps, now, agg)
            if change:
                result["comparisons"].append(change)
    return result


def compare_plans(older, newer, calls, steps, now, agg):
    """Match days since purchase, excluding unobserved days at either end."""
    plans = (older, newer)
    if any(p["recorded_from"] is None for p in plans):
        return None
    first = max((p["recorded_from"] - p["start"]).days for p in plans)
    last = min((p["through"] - p["start"]).days for p in plans)
    if first > last:
        return None
    local = datetime.fromtimestamp(now)
    ongoing = newer["start"] + timedelta(days=last) == local.date()
    start_clock = time.min
    if first == 0:
        for plan in plans:
            if plan.get("start_time") and plan.get("lo", float("-inf")) > float("-inf"):
                start_clock = max(start_clock, datetime.fromtimestamp(plan["lo"]).time())
            elif plan.get("start_time"):
                h, m = map(int, plan["start_time"].split(":"))
                start_clock = max(start_clock, time(h, m))
    end_clock = local.time() if ongoing else time.max
    for plan in plans:
        if plan.get("end") and plan["start"] + timedelta(days=last) == plan["end"] and plan.get("end_time"):
            if plan.get("hi", float("inf")) < float("inf"):
                end_clock = min(end_clock, datetime.fromtimestamp(plan["hi"]).time())
            else:
                h, m = map(int, plan["end_time"].split(":"))
                end_clock = min(end_clock, time(h, m))
    samples = []
    for plan in plans:
        start = plan["start"] + timedelta(days=first)
        end = plan["start"] + timedelta(days=last)
        lo = max(datetime.combine(start, start_clock).timestamp(), plan.get("lo", float("-inf")))
        hi = min(datetime.combine(end, end_clock).timestamp(), plan.get("hi", float("inf")))
        if lo > hi:
            return None
        batch = [c for c in calls if lo <= c["ts"] <= hi]
        tools = [e for e in steps if lo <= e["ts"] <= hi and e["kind"] == 132]
        groups = defaultdict(list)
        for c in batch:
            groups[c["model"]].append(c)
        profiles = {}
        for name, group in groups.items():
            values = {key: med(c["values"].get(key) for c in group)
                      for key in ("Speed", "First token", "Thinking time", "Reasoning tokens",
                                  "Reply tokens", "Input reused", "API value")}
            profiles[name] = dict(calls=len(group), values=values,
                                  mix=tool_mix(e for e in tools if e.get("model") == name))
        samples.append(dict(start=start, end=end, stats=agg(batch), models=profiles,
                            priced=all(c["known_price"] for c in batch)))
    common = samples[0]["models"].keys() & samples[1]["models"].keys()
    ranked = sorted(common, key=lambda k: (-samples[1]["models"][k]["calls"], k))
    return dict(samples=samples, ranked=ranked[:3], first=first+1, last=last+1,
                start_from=start_clock.strftime("%H:%M") if first == 0 and start_clock > time.min else "",
                until=end_clock.strftime("%H:%M") if end_clock < time.max else "")

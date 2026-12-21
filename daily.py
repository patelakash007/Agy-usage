"""Local-day comparisons and subscription periods. Only aggregates leave this module."""
import calendar
import csv
import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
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


def cycles(path):
    """Private, inclusive local dates. A missing payment is allowed."""
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            start, end = (date.fromisoformat(row[k]) for k in ("start", "end"))
            paid = float(row["paid_inr"]) if row.get("paid_inr") else None
            if end < start or (paid is not None and (not math.isfinite(paid) or paid <= 0)):
                raise ValueError
            flag = (row.get("transition") or "").strip().lower()
            if flag not in ("", "no", "yes") or (flag == "yes" and start == end):
                raise ValueError
            rows.append((start, end, paid, flag == "yes"))
    rows.sort(key=lambda r: r[0])
    if not rows or any(a[1] >= b[0] for a, b in zip(rows, rows[1:])):
        raise ValueError
    return rows


def day(ts):
    return datetime.fromtimestamp(ts).date()


def period_data(group, steps, direct, start, end, paid, today, agg, caps, earliest):
    subset = [c for c in group if start <= day(c["ts"]) <= end]
    events = [e for e in steps if start <= day(e["ts"]) <= end]
    stats = agg(subset)
    days = (end - start).days + 1
    return dict(start=start, end=end, paid=paid, through=min(end, today), stats=stats,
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


def pace(group, all_dated, today, caps):
    """Replay the phone's call counts at one model's observed mean cost."""
    if not group or not all(c["known_price"] for c in group):
        return {}
    pool = group[0]["pool"]
    cost = sum(c["cost"] for c in group) / len(group)
    counts = Counter(day(c["ts"]) for c in all_dated if day(c["ts"]) < today)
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
    today = datetime.fromtimestamp(now).date()
    yesterday = today - timedelta(days=1)
    cutoff = (datetime.fromtimestamp(now) - timedelta(days=1)).timestamp()
    dated = [c for c in calls if c.get("timed") and c["ts"] <= now]
    steps = [e for e in events if e.get("ts") and e["ts"] <= now]
    first = min((day(c["ts"]) for c in dated), default=None)
    models = defaultdict(set)
    for c in calls:
        if c.get("run") and not c["is_sub"]:
            models[c["run"]].add(c["model"])
    for e in events:
        if e.get("run") and not e["sub"] and e.get("model"):
            models[e["run"]].add(e["model"])

    def pair(items):
        return ([c for c in items if day(c["ts"]) == yesterday and c["ts"] <= cutoff],
                [c for c in items if day(c["ts"]) == today])

    before, current = pair(dated)
    ok = data["history_ok"]
    result = dict(previous=agg(before) if ok and first and first < yesterday else None,
                  yesterday=yesterday, today=today, profiles={}, cycles=[], transitions=[],
                  drivers=weekly_cost_bridge(before, current, agg) if ok and first and first < yesterday else None)
    for name in data["profiles"]:
        batch = [c for c in calls if c["model"] == name]
        linked = {r for r in direct if models[r] == {name}}
        selected = [c for c in dated if c["model"] == name]
        samples = pair(selected)
        days = defaultdict(list)
        for c in selected:
            days[day(c["ts"])].append(c)
        series = {}
        for key in ("Speed", "First token", "Reasoning tokens", "Reply tokens", "Input reused"):
            series[key] = [med(c["values"][key] for c in days[today - timedelta(days=i)])
                           for i in range(13, -1, -1)]
        # Include the user message even when the CLI leaves its model blank.
        actions = pair([e for e in steps if e.get("run") in linked and not e["sub"]])
        result["profiles"][name] = dict(
            mix=tool_mix(e for e in events if e.get("model") == name),
            samples=[len(g) for g in samples], series=series if ok else {},
            comparison=[typical(g, es, linked) for g, es in zip(samples, actions)] if ok else [],
            pace=pace(batch, dated, today, caps) if ok else {})
    ranges = []
    for start, end, paid, *flag in plans:
        if start > today:
            continue
        if flag and flag[0]:
            if end <= today:
                result["transitions"].append((end, agg([c for c in dated if day(c["ts"]) == end])))
            end -= timedelta(days=1)
        ranges.append((start, end, paid))
    # Calendar fallback is a separate view. Never compare it with a paid cycle.
    result["calendar"] = not ranges or ranges[-1][1] < today
    if result["calendar"]:
        ranges.append((today.replace(day=1), today.replace(day=calendar.monthrange(today.year, today.month)[1]), None))
    for start, end, paid in reversed(ranges):
        result["cycles"].append(period_data(dated, steps, direct, start, end, paid, today, agg, caps, first))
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
    samples = []
    for plan in plans:
        start = plan["start"] + timedelta(days=first)
        end = plan["start"] + timedelta(days=last)
        stop = local.time() if ongoing else datetime.max.time()
        lo = datetime.combine(start, datetime.min.time()).timestamp()
        hi = datetime.combine(end, stop).timestamp()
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
                until=local.strftime("%H:%M") if ongoing else "")

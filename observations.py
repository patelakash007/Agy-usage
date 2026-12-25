"""Turn temporary CLI metadata into anonymous aggregates for the offline report."""
from collections import Counter, defaultdict
from datetime import datetime
import json
import time
from statistics import median

import insights
import records

EXIT_LABELS = {1: "Error", 2: "User cancelled", 3: "Invocation limit", 4: "No more tool calls",
               6: "Forced call limit", 7: "Early continuation", 8: "Final step",
               9: "Custom hook", 10: "Injected response", 11: "Token budget", 12: "Chained"}
METRICS = ("Speed", "First token", "Thinking time", "Reasoning tokens", "Reply tokens", "Input reused", "API value")
BANDS = ("Under 50k", "50k–100k", "100k–200k", "200k+")


def stamp(ts):
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def med(items):
    values = [x for x in items if x is not None]
    return median(values) if values else None


def band(c):
    size = c["fresh_in"] + c["cache_read"]
    if size < 50000:
        return 0
    if size < 100000:
        return 1
    return 2 if size < 200000 else 3


def _day_str(ts):
    tm = time.localtime(ts)
    return f"{tm.tm_year:04d}-{tm.tm_mon:02d}-{tm.tm_mday:02d}"


def _compare_meta(batch):
    meta = {}
    for c in batch:
        cid = id(c)
        if cid in meta:
            continue
        if not (c.get("timed") and c.get("preceding") and c.get("stage") is not None
                and c.get("failed") is False and c.get("gap")):
            continue
        size = c["fresh_in"] + c["cache_read"]
        b = 0 if size < 50000 else 1 if size < 100000 else 2 if size < 200000 else 3
        reuse = c["cache_read"] / size if size else 0
        no_cache = (c["model"], c.get("slug"), c["is_sub"], c.get("helper"), c["stage"],
                    c["preceding"], c["gap"], b, None)
        with_cache = (*no_cache[:-1], (reuse >= .5, reuse >= .9))
        out = c["out"]
        out_band = 0 if out < 100 else 1 if out < 500 else 2 if out < 2000 else 3
        tm = time.localtime(c["ts"])
        meta[cid] = (no_cache, with_cache, size // 25000, out_band, tm.tm_hour // 6)
    return meta


def metrics(c):
    size = c["fresh_in"] + c["cache_read"]
    return {
        "Speed": c["out"] / c["gen_s"] if insights._has_speed(c) else None,
        "First token": c["ttft_s"] if insights._has_wait(c) else None,
        "Thinking time": c.get("think_s"),
        "Reasoning tokens": c["thinking"] if c.get("split_known", True) else None,
        "Reply tokens": c.get("visible") if c.get("split_known", True) else None,
        "Input reused": 100 * c["cache_read"] / size if size else None,
        "API value": c["cost"] if c.get("known_price") else None,
    }


def direct_runs(events):
    inputs = Counter(e["run"] for e in events if e.get("run") and e["kind"] == 14 and not e["sub"])
    return {key for key, n in inputs.items() if n == 1}


def prepare(calls, events):
    """Link only single-message main executions, with no proximity guesses."""
    pools = defaultdict(set)
    for c in calls:
        if c.get("run"):
            pools[c["run"]].add(c["pool"])
    for e in events:
        keys = pools.get(e.get("run"), set())
        if len(keys) == 1 and not e.get("pool"):
            e["pool"] = next(iter(keys))
    tool_count = Counter(e["run"] for e in events if e["kind"] == 132 and e.get("run"))
    last = {}
    for c in calls:
        c["tool_heavy"] = tool_count[c.get("run")] >= 5
        c["values"] = metrics(c)
        if not c.get("timed"):
            continue
        prev = last.get(c["cid"])
        start = c.get("started")
        if prev is None:
            c["gap"] = "first"
        elif start is None or start > c["ts"]:
            c["gap"] = "unknown"
        else:
            c["gap"] = "near" if start - prev < 300 else "break"
        last[c["cid"]] = c["ts"]
    return direct_runs(events)


def activity(group, steps, direct):
    messages = [e for e in steps if e["kind"] == 14 and not e["sub"]]
    eligible = {e["run"] for e in messages if e["run"] in direct}
    tools = [e for e in steps if e["kind"] == 132]
    runs = defaultdict(list)
    tool_counts = Counter(e["run"] for e in tools if e["run"] in eligible and not e["sub"])
    for c in group:
        if c.get("run") in eligible and not c["is_sub"]:
            runs[c["run"]].append(c)
    costs = [sum(c["cost"] for c in cs) for cs in runs.values() if all(c["known_price"] for c in cs)]
    counts = [len(cs) for cs in runs.values()]
    linked = sum(counts)
    linked_tools = sum(tool_counts[k] for k in runs)
    ends = {}
    for e in steps:
        if e["kind"] in (15, 132, 23) and e["run"] in runs and e.get("end"):
            ends[e["run"]] = max(ends.get(e["run"], 0), e["end"])
    durations = [ends[e["run"]] - e["ts"] for e in messages if e.get("ts") and
                 e["run"] in ends and ends[e["run"]] >= e["ts"]]
    interrupted = {e["run"] for e in steps if e.get("run") and e["state"] in (6, 12)}
    affected = [c for c in group if c.get("retries") or c.get("run") in interrupted]
    priced_costs = sum(c["cost"] for c in group if c["known_price"])
    linked_cost = sum(c["cost"] for cs in runs.values() for c in cs if c["known_price"])
    return dict(affected=len(affected), affected_cost=sum(c["cost"] for c in affected if c["known_price"]),
                steps=len(steps), messages=len(messages), responses=sum(e["kind"] == 15 for e in steps),
                tools=len(tools), calls=len(group), chats=len({c["cid"] for c in group if not c["is_sub"]}),
                helpers=len({c["cid"] for c in group if c["is_sub"]}),
                linked=linked, linked_tools=linked_tools, linked_cost=linked_cost, interactions=len(runs),
                unlinked_cost=max(0.0, priced_costs - linked_cost),
                tool_free=sum(tool_counts[k] == 0 for k in runs),
                median_calls=med(counts), max_calls=max(counts, default=0),
                median_tools=med(tool_counts[k] for k in runs),
                median_cost=med(costs), max_cost=max(costs, default=0),
                median_tokens=med(sum(c["total"] for c in cs) for cs in runs.values()),
                median_thinking=med(sum(c["thinking"] for c in cs) for cs in runs.values()
                                    if all(c.get("split_known", True) for c in cs)),
                duration=med(durations), durations=len(durations),
                thinking=sum(c["thinking"] for c in group), replies=sum(c["visible"] for c in group),
                categories=Counter(e.get("category", "Unknown") for e in tools),
                statuses=Counter(e["state"] for e in tools), errors=sum(e["failed"] for e in steps),
                interruptions=sum(e["state"] in (6, 12) for e in steps),
                checkpoints=sum(e["kind"] == 23 for e in steps),
                retries=sum(c.get("retries") or 0 for c in group),
                retries_sample=sum(c.get("retries") is not None for c in group))


def compare(before, after, narrow=False, balanced=False, _meta=None):
    """Average within-group medians with identical weights in both samples."""
    meta = _meta if _meta is not None else _compare_meta(before + after)
    if not meta:
        return {}
    elig = ([c for c in before if id(c) in meta], [c for c in after if id(c) in meta])
    if not elig[0] or not elig[1]:
        return {}
    result = {}
    for metric in METRICS:
        match_cache = metric != "Input reused"
        is_speed = metric == "Speed"
        is_wait = metric == "First token"
        groups = defaultdict(lambda: ([], []))
        for side, sample in enumerate(elig):
            for c in sample:
                v = c["values"][metric]
                if v is None:
                    continue
                no_cache, with_cache, size_25k, out_band, hour_band = meta[id(c)]
                key = with_cache if match_cache else no_cache
                if narrow:
                    key += (size_25k,)
                if is_speed:
                    key += (out_band,)
                elif is_wait:
                    key += (hour_band,)
                groups[key][side].append((c, v))
        sums, weight, diffs = [0., 0.], 0, []
        samples = [[], []]
        for valid in groups.values():
            w = min(len(valid[0]), len(valid[1]))
            if w < 3:
                continue
            if balanced:
                mids = []
                for batch in valid:
                    by_chat = defaultdict(list)
                    for c, v in batch:
                        by_chat[c["cid"]].append(v)
                    mids.append(median(median(values) for values in by_chat.values()))
            else:
                mids = [median(v for _, v in batch) for batch in valid]
            weight += w
            diffs.append(mids[1]-mids[0])
            for i in range(2):
                sums[i] += w * mids[i]
                samples[i].extend(c for c, _ in valid[i])
        chats = [len({c["cid"] for c in batch}) for batch in samples]
        if weight < 10 or min(chats) < 2:
            continue
        old, new = [v/weight for v in sums]
        days = [len({_day_str(c["ts"]) for c in batch}) for batch in samples]
        agreeing = sum(diff * (new-old) > 0 for diff in diffs)
        result[metric] = dict(old=old, new=new, groups=len(diffs), agreeing=agreeing,
                              calls=list(map(len, samples)), chats=chats, days=days)
    return result


def change_size(key, r):
    if not r:
        return None
    if key == "Input reused":
        return r["new"] - r["old"]
    return 100 * (r["new"]/r["old"] - 1) if r["old"] else None


def _thresholds(key):
    return (2.5, 5.0) if key == "Input reused" else (10.0, 20.0)


def reviewed(before, after):
    """Rebuild the matching groups after each exclusion. No IDs leave this function."""
    meta = _compare_meta(before + after)
    rows = compare(before, after, _meta=meta)
    if not rows:
        return rows
    variants = []
    day_of = {id(c): _day_str(c["ts"]) for c in before + after if c.get("ts")}
    for get, label in ((lambda c: c["cid"], "chat"), (lambda c: day_of.get(id(c), ""), "day")):
        leaders = [Counter(map(get, batch)).most_common(1)[0] for batch in (before, after)]
        for side, (leader, _count) in enumerate(leaders):
            if side and leader == leaders[0][0]:
                continue
            reduced = [[c for c in batch if get(c) != leader] for batch in (before, after)]
            removed = sum(get(c) == leader for batch in (before, after) for c in batch)
            title = "Both" if leaders[0][0] == leaders[1][0] else ("Earlier" if not side else "Later")
            variants.append((f"{title} · busiest {label}", removed, compare(*reduced, _meta=meta)))
        if leaders[0][0] != leaders[1][0]:
            reduced = [[c for c in batch if get(c) not in {leaders[0][0], leaders[1][0]}]
                       for batch in (before, after)]
            variants.append((f"Both busiest {label}s", None, compare(*reduced, _meta=meta)))
    variants.append(("25k input groups", None, compare(before, after, narrow=True, _meta=meta)))
    variants.append(("One vote per chat in each group", None, compare(before, after, balanced=True, _meta=meta)))
    for key, r in rows.items():
        delta = change_size(key, r)
        steady_limit, alert_limit = _thresholds(key)
        checks = [(name, n, change_size(key, test.get(key))) for name, n, test in variants]
        r["checks"] = checks
        r["coverage"] = [sum(c["values"][key] is not None for c in batch)/len(batch)
                         for batch in (before, after)]
        cov_gap = abs(r["coverage"][1]-r["coverage"][0]) >= .15
        if delta is None:
            r["steady"] = False
            r["fragile"] = True
        elif abs(delta) < steady_limit:
            # Tiny shifts near zero naturally flip sign on resamples; only flag if coverage
            # shifted sharply or removing an outlier uncovers a large hidden shift.
            masked = any(v is not None and abs(v) >= alert_limit for _, _, v in checks)
            r["steady"] = not (cov_gap or masked)
            r["fragile"] = cov_gap or masked
        else:
            r["steady"] = False
            r["fragile"] = cov_gap or any(
                v is None or v*delta <= 0 or abs(v) < abs(delta)/2 for _, _, v in checks
            )
    return rows


def switch_study(batch, spans):
    """Compare adjacent runs of a specific pair of assignments inside each chat."""
    chats = defaultdict(list)
    for c in batch:
        if c.get("assignment"):
            chats[c["cid"], c.get("slug")].append(c)
    edges = defaultdict(list)
    for chat, calls in chats.items():
        segments = []
        for c in calls:
            if not segments or segments[-1][0]["assignment"] != c["assignment"]:
                segments.append([])
            segments[-1].append(c)
        for i, (left, right) in enumerate(zip(segments, segments[1:])):
            pair = left[0]["assignment"], right[0]["assignment"]
            back = segments[i+2] if i+2 < len(segments) and segments[i+2][0]["assignment"] == pair[0] else []
            edges[pair].append((chat[0], left, right, back))
    if not edges:
        return {}
    pair = max(edges, key=lambda p: len({e[0] for e in edges[p]}))
    switches = edges[pair]
    seen = set()
    changes = defaultdict(list)
    upgrades = 0
    switch_dates = []
    for cid, left, right, back in switches:
        if cid in seen:
            continue
        seen.add(cid)
        switch_dates.append(stamp(right[0]["ts"]))
        upgrades += any(left[-1]["ts"] < t <= right[0]["ts"] for _, t, _ in spans[1:])
        for key in METRICS:
            def typical(group):
                return med(c["values"][key] for c in group if c.get("failed") is False)
            a, b = typical(left[-5:]), typical(right[:5])
            if a is None or b is None:
                continue
            later, returned = typical(right[5:10]), typical(back[:5])
            changes[key].append((a, b, later, returned))
    result = {}
    for key, values in changes.items():
        if len(values) < 3:
            continue
        delta = med(b-a for a,b,_,_ in values)
        keep = [(a,b,v) for a,b,v,_ in values if v is not None]
        reverse = [(a,b,v) for a,b,_,v in values if v is not None]
        result[key] = dict(n=len(values), delta=delta, up=sum(b>a for a,b,_,_ in values),
                           down=sum(b<a for a,b,_,_ in values),
                           persisted=(sum((b-a)*(v-a)>0 for a,b,v in keep), len(keep)),
                           reversed=(sum(abs(v-a)<abs(b-a) for a,b,v in reverse), len(reverse)))
    order = list(dict.fromkeys(c["assignment"] for c in batch if c.get("assignment")))
    return dict(pair=[order.index(k)+1 for k in pair], chats=len(seen), upgrades=upgrades, results=result,
                dates=(min(switch_dates), max(switch_dates)))


def signals(comparison):
    """Only surface broad changes in multiple groups, days and chats."""
    for key, r in comparison.items():
        if r.get("fragile"):
            continue
        if min(r["days"]) < 2 or min(r["chats"]) < 3 or r["agreeing"] < 2 or r["agreeing"]*3 < r["groups"]*2:
            continue
        delta = r["new"] - r["old"]
        if key == "Input reused":
            if abs(delta) >= 5:
                yield key, f"{delta:+.1f} points"
        elif r["old"] > 0 and abs(delta / r["old"]) >= .2:
            yield key, f'{delta / r["old"]:+.0%}'


def profile(batch, direct, steps):
    split = Counter()
    support, proxy, priced_splits = 0, 0., 0
    linked = defaultdict(float)
    for c in batch:
        parts = c.get("context", {})
        split.update(parts)
        if parts and c["known_price"]:
            extra = sum(parts.values()) - parts.get("Messages", 0)
            support += extra
            proxy += extra * c["rates"][0] / 1_000_000
            priced_splits += 1
        if c.get("run") in direct and not c["is_sub"]:
            linked[c["run"]] += c["cost"]
    def summary(group):
        return dict(n=len(group), values={k: med(c["values"][k] for c in group) for k in METRICS},
                    coverage={k: sum(c["values"][k] is not None for c in group) for k in METRICS})
    stats = summary(batch)
    for key, flag, metric in (("breaks", lambda c: c.get("gap") == "break", "Input reused"),
                              ("busy", lambda c: c["tool_heavy"], "API value")):
        values = [c["values"][metric] for c in batch if flag(c) and c["values"][metric] is not None]
        stats[key] = (len(values), med(values) if len(values) >= 10 else None)
    stats.update(support=support, proxy=proxy, priced_splits=priced_splits, chats=len({c["cid"] for c in batch}), messages=len(linked), per_message=med(linked.values()),
                 tools=sum(e["kind"] == 132 for e in steps), errors=sum(e["failed"] for e in steps),
                 retries=sum(c.get("retries") or 0 for c in batch),
                 context=split, splits=sum(bool(c.get("context")) for c in batch),
                 compressed=sum(bool(c.get("compressed")) for c in batch),
                 tiers={label: summary(sub) for i, label in enumerate(BANDS)
                        if (sub := [c for c in batch if band(c) == i])})
    return stats


def versions(history, now, version, rate, timeline):
    spans = []
    previous_rate = None
    for row in [*history, dict(timestamp_local=datetime.fromtimestamp(now).isoformat(), cli_version=version, rate_id=rate)]:
        ts = insights._parse_iso_ts(row.get("timestamp_local"))
        v = row.get("cli_version")
        if ts is None or ts > now:
            continue
        current = row.get("rate_id")
        if current and previous_rate and current != previous_rate:
            timeline.append((stamp(ts), "Pricing", "Tracker rates or allowance references changed."))
        previous_rate = current or previous_rate
        if not v or v == "unknown":
            continue
        if spans and spans[-1][0] == v:
            spans[-1][2] = ts
        else:
            if spans:
                timeline.append((stamp(ts), "CLI", f"{spans[-1][0]} → {v} first observed"))
            spans.append([v, ts, ts])
    return spans


def assignments(batch):
    last, groups, changes = {}, defaultdict(list), Counter()
    for c in batch:
        a = c.get("assignment")
        if not a:
            continue
        groups[a].append(c)
        key = (c["cid"], c.get("slug"))
        if key in last and last[key] != a:
            changes[stamp(c["ts"])[:10]] += 1
        last[key] = a
    return list(groups.values()), changes


def version_stats(calls, events):
    tools = [e for e in events if e["kind"] == 132]
    context = Counter()
    for c in calls:
        context.update(c.get("context", {}))
    return dict(n=len(calls), models={c["model"] for c in calls}, tools=len(tools),
                errors=sum(e["failed"] for e in tools), retries=sum(c.get("retries") or 0 for c in calls),
                think=sum(c.get("think_s") is not None for c in calls),
                overhead=(100 - 100 * context["Messages"]/sum(context.values())) if context else None,
                coverage=sum(bool(c.get("context")) for c in calls))


def message_samples(calls, direct):
    runs = defaultdict(list)
    for c in calls:
        if c.get("run") in direct and not c["is_sub"]:
            runs[c["run"]].append(c)
    samples = defaultdict(list)
    for group in runs.values():
        if not all(c["known_price"] for c in group) or len({c["pool"] for c in group}) != 1:
            continue
        pool = group[0]["pool"]
        price = sum(c["cost"] for c in group)
        samples[pool, None].append(price)
        if len({c["model"] for c in group}) == 1:
            samples[pool, group[0]["model"]].append(price)
    return {key: (len(costs), median(costs)) for key, costs in samples.items()
            if len(costs) >= 10 and median(costs) > 0}


def investigate(batch, pool, spans, ok, include_experiments=True):
    row = {}
    win = pool.get("weekly", {})
    if ok and "previous" in win:
        a = [c for c in batch if win["old_start"] <= c["ts"] <= win["old_stop"]]
        b = [c for c in batch if win["start"] <= c["ts"]]
        row["weekly"] = reviewed(a, b)
        row["dates"] = [stamp(win[k]) for k in ("old_start", "old_stop", "start")]
        row["counts"] = (len(a), len(b))
        if include_experiments:
            row["switches"] = tuple(sum(assignments(group)[1].values()) for group in (a, b))
    if include_experiments:
        sets, changes = assignments(batch)
        row.update(changes=changes, sets=[(stamp(g[0]["ts"]), stamp(g[-1]["ts"]), len(g)) for g in sets])
        # Compare the two most represented sets, chosen without looking at performance.
        largest = sorted(range(len(sets)), key=lambda i: -len(sets[i]))[:2]
        if ok and len(largest) == 2:
            i, j = sorted(largest)
            row["study"] = switch_study(batch, spans)
            row["experiment"] = reviewed(sets[i], sets[j])
            row["pair"] = (i+1, j+1)
    else:
        row.update(changes={}, sets=[])
    if ok and len(spans) >= 2:
        groups = [[c for c in batch if start <= c["ts"] <= end] for _, start, end in spans[-2:]]
        row["version"] = reviewed(*groups)
        row["version_counts"] = list(map(len, groups))
    return row


def helper_stats(calls, meta):
    helpers = defaultdict(list)
    totals, with_helpers = Counter(), Counter()
    for c in calls:
        if c["is_sub"]:
            helpers[c.get("helper", "Other")].append(c)
            parent = meta.get(c["cid"], {}).get("parent_id")
            if parent:
                with_helpers[parent] += c["cost"]
        else:
            totals[c["cid"]] += c["cost"]
    rows = []
    for label, group in helpers.items():
        cost = sum(c["cost"] for c in group)
        n = len({c["cid"] for c in group})
        rows.append((label, n, len(group), cost))
    joint = [totals[k]+v for k, v in with_helpers.items() if k in totals]
    return dict(rows=rows, parents=len(joint), typical=med(joint), maximum=max(joint, default=0))


def cycle_detail(group, steps, direct):
    totals = activity(group, steps, direct)
    totals.update(inputs=med(c["fresh_in"]+c["cache_read"] for c in group),
                  reasoning=med(c["values"]["Reasoning tokens"] for c in group),
                  model=Counter(c["model"] for c in group).most_common(1),
                  reused=med(c["values"]["Input reused"] for c in group),
                  value=sum(c["cost"] for c in group if c["known_price"]))
    return totals


def near_limits(group, ends, kind, cap, earliest_ts=None):
    """Use non-overlapping completed periods with priced records reaching the start."""
    duration = insights.QUOTA_LENGTHS[kind]
    blocks = []
    if not group or not cap:
        return blocks
    floor_ts = earliest_ts if earliest_ts is not None else group[0]["ts"]
    for end in ends:
        if floor_ts > end-duration or (blocks and blocks[-1][0] > end-duration):
            continue
        batch = [c for c in group if end-duration <= c["ts"] < end]
        if batch and all(c["known_price"] for c in batch):
            blocks.append((end, sum(c["cost"] for c in batch)/cap))
    return blocks


def build(calls, diag, meta, periods, history, now, version, rate, stability=(), caps=None,
          include_experiments=True, include_unused=True, refills=None):
    events = diag.get("events", [])
    direct = prepare(calls, events)
    dated = [c for c in calls if c.get("timed") and c["ts"] <= now]
    earliest_ts = min((c["ts"] for c in dated), default=None)
    midnight = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    def select(start, key=None, stop=now, detail=False):
        batch = [c for c in dated if start <= c["ts"] <= stop and (key is None or c["pool"] == key)]
        steps = [e for e in events if e.get("ts") and start <= e["ts"] <= stop
                 and (key is None or e.get("pool") == key)]
        return batch, (cycle_detail if detail else activity)(batch, steps, direct)

    periods_activity = {"lifetime": activity(calls, events, direct), "day": select(midnight)[1]}
    pools = {p["key"]: p for p in periods["pools"]}
    active, pressure, workload = [], [], {}
    windows = insights.quota_windows(now, None, history) if include_unused else None
    for key, pool in pools.items():
        sample = [c for c in dated if c["pool"] == key] if include_unused else ()
        win = pool["weekly"]
        if "previous" in win and periods["history_ok"]:
            workload[pool["name"]] = (select(win["old_start"], key, win["old_stop"], True)[1],
                                      select(win["start"], key, detail=True)[1])
        for kind in ("weekly", "5h"):
            if include_unused and periods["history_ok"] and caps:
                ends = [end for end in windows[key, kind]["ends"] if end <= pool[kind].get("start", now)]
                blocks = near_limits(sample, ends, kind, caps.get(key+"_"+kind), earliest_ts=earliest_ts)
                if blocks:
                    pressure.append((pool["name"], kind, len(blocks), sum(x >= .85 for _, x in blocks),
                                     max(x for _, x in blocks)))
            if "start" in pool[kind]:
                group, periods_activity[key, kind] = select(pool[kind]["start"], key)
                if kind == "weekly":
                    active.extend(group)
    counts = Counter(c["model"] for c in active)
    ranked = [m for m, _ in counts.most_common(3)]
    all_counts = Counter(c["model"] for c in calls)
    ranked += [m for m, _ in all_counts.most_common() if m not in ranked][:3-len(ranked)]
    timeline, profiles, investigations = [], {}, {}
    spans = versions(history, now, version, rate, timeline)
    version_samples = [version_stats([c for c in dated if start <= c["ts"] <= end],
                                     [e for e in events if e.get("ts") and start <= e["ts"] <= end])
                       for _, start, end in spans[-2:]] if periods["history_ok"] else []
    for name in ranked:
        batch = [c for c in calls if c["model"] == name]
        profiles[name] = profile(batch, direct, [e for e in events if e.get("model") == name])
        ordered = [c for c in dated if c["model"] == name]
        investigations[name] = investigate(ordered, pools.get(batch[0]["pool"], {}), spans,
                                           periods["history_ok"], include_experiments=include_experiments)
        if include_experiments:
            for day, n in investigations[name]["changes"].items():
                word = "switch" if n == 1 else "switches"
                timeline.append((day, "Experiments", f"{name} · {n} assignment {word} in ongoing chats"))
    first = {}
    for c in dated:
        first.setdefault(c["model"], stamp(c["ts"]))
    for name, first_ts in first.items():
        timeline.append((first_ts, "Model", f"{name} first in retained records"))
    alerts = []
    for name, row in investigations.items():
        for metric, change in signals(row.get("weekly", {})):
            alerts.append((name, metric, change))
    for s in stability or ():
        if s["level"] == "warn":
            alerts.append((s["label"], "Allowance", s["status"]))
    bonus_list = refills if refills is not None else records.bonus_resets(history, caps)
    for refill in bonus_list:
        when = refill["end"][:16] or stamp(now)
        mode = "silent " if refill["kind"] == "silent" else ""
        timeline.append((when, "Bonus reset",
                         f"{refill['label']} · {mode}{'full' if refill['full_reset'] else 'partial'} refill "
                         f"(est. +${refill['usd']:.2f} / +{refill['pct']:.1%}, weekly reset unchanged)"))
    exits = Counter()
    for reason, n in diag.get("exits", {}).items():
        exits[EXIT_LABELS.get(reason, "Other")] += n
    tools = [e for e in events if e["kind"] == 132] if include_unused else ()
    cautions = []
    for name, row in investigations.items():
        for label, result in row.get("weekly", {}).items():
            delta = change_size(label, result)
            if result["fragile"] and delta is not None and abs(delta) >= (5 if label == "Input reused" else 20):
                cautions.append((name, label, delta))
    cautions.sort(key=lambda item: -abs(item[2]) / (5.0 if item[1] == "Input reused" else 20.0))
    return dict(cautions=cautions, history_ok=periods["history_ok"], activity=periods_activity, pressure=pressure, workload=workload, profiles=profiles,
                active=counts, investigations=investigations, version_samples=version_samples,
                messages=message_samples(calls, direct) if periods["history_ok"] else {},
                versions=spans, timeline=timeline, alerts=alerts,
                helpers=helper_stats(calls, meta) if include_unused else None, exits=exits,
                duration=med(e.get("duration") for e in tools) if include_unused else None,
                queue=med(e.get("queue") for e in tools) if include_unused else None,
                timed_tools=sum("duration" in e for e in tools) if include_unused else 0, timed=len(dated),
                experiments=sum(bool(c.get("assignment")) for c in calls) if include_experiments else 0,
                sets=len({c["assignment"] for c in calls if c.get("assignment")}) if include_experiments else 0,
                coverage=profile(calls, direct, events) if include_unused else None,
                unassigned=sum(not e.get("pool") for e in events))


def journal(data, now, save=False):
    """Retain aggregate change notices only. A preview never writes local history."""
    file = records.ROOT / "archive" / "changes.json"
    try:
        previous = json.loads(file.read_text())
        if not isinstance(previous, dict):
            raise ValueError
        notices = []
        for item in previous["events"]:
            if len(item) == 3 and all(isinstance(i, str) for i in item):
                ts, kind, text = item
                notices.append((ts, kind, records.canonical_model_text(text)))
        last = previous["active"]
        if not isinstance(last, list) or not isinstance(previous["events"], list) or len(notices) != len(previous["events"]):
            raise ValueError
    except FileNotFoundError:
        notices, last = [], []
    except (OSError, ValueError, KeyError, TypeError):
        data["timeline"].append((stamp(now), "History", "Saved change history unreadable. File left untouched."))
        return
    active = []
    for name, label, change in data["alerts"]:
        direction = change[:1] if change.startswith(("+", "-")) else change
        key = [name, label, direction]
        active.append(key)
        if key not in last:
            notices.append((stamp(now), "Observed", f"{name} · {label} {change}"))
    # Keep first sightings even if a conversation is later removed from the phone.
    # A day can gain new switches between two manual refreshes.
    def event_key(event):
        when, kind, text = event
        if kind == "Experiments":
            return when, kind, text.rsplit(" · ", 1)[0]
        if kind == "Bonus reset":
            parts = text.split(" · ", 1)
            mode = parts[1].split(" (", 1)[0] if len(parts) > 1 else ""
            return when, kind, parts[0], mode
        return event
    combined = sorted({event_key(event): event for event in notices + data["timeline"]}.values())
    data["timeline"] = combined
    for name, metric, _ in data.get("cautions", []):
        data["timeline"] = [(ts, "Sample sensitive", text + " · see current checks")
                            if kind == "Observed" and text.startswith(f"{name} · {metric} ") else (ts, kind, text)
                            for ts, kind, text in data["timeline"]]
    if save:
        records.save(file, json.dumps(dict(events=combined, active=active), ensure_ascii=False))

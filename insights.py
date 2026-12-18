"""Aggregate-only analysis for the local CLI report."""
import json
import re
import statistics
from collections import defaultdict
from datetime import date, datetime, timedelta
from html import escape

DAY = 86400
WEEK = 7 * DAY
CATEGORIES = ("fresh", "cache", "thinking", "visible")


def table(head, rows):
    headers = "".join(f'<th>{escape(k)}</th>' for k in head)
    body = []
    for row in rows:
        cells = "".join(f"<td>{escape(str(v))}</td>" for v in row)
        body.append(f"<tr>{cells}</tr>")
    if not body:
        return '<p class="kpi-sub">No observations yet.</p>'
    return (f'<div class="tbl-wrap"><table><thead><tr>{headers}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def fold(title, content, opened=False):
    return ('<details class="insight"' + (' open' if opened else '') +
            f'><summary>{escape(title)}</summary>{content}</details>')


def per(s, field):
    return s[field] / s["calls"] if s["calls"] else 0


def change(a, b):
    if not a:
        return "—"
    return f"{(b / a - 1):+.1%}"


def drivers(old, new):
    """Reconcile the entire cost change with volume and category costs per call."""
    factor = new["calls"] / old["calls"]
    parts = {"call volume": (factor - 1) * old["cost"]}
    for label, key in zip(("fresh input", "cached input", "thinking", "visible output"), CATEGORIES):
        parts[label + " per call"] = new["cost_" + key] - old["cost_" + key] * factor
    return sorted(parts.items(), key=lambda x: -abs(x[1]))


def _describe_shift(old, new, label):
    """Plain-English explanation of why estimated local spend changed week over week."""
    cost_chg = change(old["cost"], new["cost"])
    call_pct = (new["calls"] / old["calls"] - 1) * 100
    avg_old, avg_new = per(old, "cost"), per(new, "cost")
    avg_pct = (avg_new / avg_old - 1) * 100 if avg_old else 0.0
    cache_diff = new["cache_hit_pct"] - old["cache_hit_pct"]

    if abs(call_pct) < 2:
        call_phrase = f"call count stayed steady ({old['calls']:,} → {new['calls']:,})"
    elif call_pct > 0:
        call_phrase = f"you made {call_pct:.1f}% more calls ({old['calls']:,} → {new['calls']:,})"
    else:
        call_phrase = f"you made {abs(call_pct):.1f}% fewer calls ({old['calls']:,} → {new['calls']:,})"

    if abs(avg_pct) < 3:
        avg_phrase = f"average cost per call stayed similar (${avg_old:.4f} → ${avg_new:.4f})"
    elif avg_pct > 0:
        avg_phrase = f"each call cost {avg_pct:.1f}% more on average (${avg_old:.4f} → ${avg_new:.4f})"
    else:
        avg_phrase = f"each call cost {abs(avg_pct):.1f}% less on average (${avg_old:.4f} → ${avg_new:.4f})"

    if cache_diff >= 1.0:
        cache_phrase = f"caching actually improved ({old['cache_hit_pct']:.1f}% → {new['cache_hit_pct']:.1f}%)"
    elif cache_diff <= -1.0:
        cache_phrase = f"cache hit rate fell ({old['cache_hit_pct']:.1f}% → {new['cache_hit_pct']:.1f}%)"
    else:
        cache_phrase = f"cache hit rate held steady ({old['cache_hit_pct']:.1f}% → {new['cache_hit_pct']:.1f}%)"

    return (f"{label} usage went from ${old['cost']:.2f} to ${new['cost']:.2f} ({cost_chg}): "
            f"{call_phrase} and {avg_phrase}, while {cache_phrase}.")


def weekly(calls, now, agg):
    recent = [c for c in calls if now-WEEK < c["ts"] <= now]
    prior = [c for c in calls if now-2*WEEK < c["ts"] <= now-WEEK]
    complete = bool(calls and calls[0]["ts"] <= now-2*WEEK)
    facts = []
    for pool, label in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
        a, b = [agg([c for c in group if c["pool"] == pool]) for group in (prior, recent)]
        if not complete:
            facts.append("Two full weeks of local history are needed to compare week-over-week changes.")
            break
        if not a["calls"] or not b["calls"]:
            facts.append(f'{label} local usage went from ${a["cost"]:.2f} to ${b["cost"]:.2f} (one week had no recorded calls).')
            continue
        facts.append(_describe_shift(a, b, label))
    return prior, recent, complete, facts, ""


def peak_value(calls, seconds):
    """Highest sum over (end - seconds, end] for time-ordered, dated calls."""
    left = 0
    running = peak = 0.0
    end = None
    for call in calls:
        running += call["cost"]
        while calls[left]["ts"] <= call["ts"] - seconds:
            running -= calls[left]["cost"]
            left += 1
        if running > peak:
            peak, end = running, call["ts"]
    return peak, end


def usage_peaks(calls, caps):
    rows = []
    for pool, name in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
        dated = [c for c in calls if c["pool"] == pool and c.get("timed") and c.get("known_price")]
        if not dated:
            continue
        for suffix, label, seconds in (("5h", "5 hours", 18000), ("weekly", "7 days", WEEK)):
            cost, end = peak_value(dated, seconds)
            if end is not None:
                rows.append(dict(name=name, period=label, cost=cost, cap=caps[pool+"_"+suffix],
                                 end=datetime.fromtimestamp(end).strftime("%b %d · %H:%M")))
    return rows


def overview_week(calls, prior, recent, now, caps, agg):
    """Use equal rolling periods, including quiet days, even just after midnight."""
    dated = [c for c in recent if c.get("timed") and c.get("known_price")]
    first = next((c["ts"] for c in calls if c.get("timed")), now)
    full_week = first <= now - WEEK
    reliable = all(c.get("timed") and c.get("known_price") for c in prior + recent)
    before = agg(prior) if reliable and first <= now - 2 * WEEK else None
    totals = agg(recent)
    impact = chat_contribution(prior, recent, before["cost"], totals["cost"]) if before else None
    # Each pair ends at the same hour, seven days apart. Never use a file
    # modification time to infer a day's activity or a five-hour peak.
    days = []
    if full_week and len(dated) == len(recent):
        for i in range(7):
            end = now - (6 - i) * DAY
            current = sum(c["cost"] for c in recent if end-DAY < c["ts"] <= end)
            previous = (sum(c["cost"] for c in prior if end-DAY-WEEK < c["ts"] <= end-WEEK)
                        if before else None)
            days.append((datetime.fromtimestamp(end).strftime("%a"), current, previous))
    pools = []
    for pool, name in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
        group = [c for c in dated if c["pool"] == pool]
        if not group:
            continue
        burst, _ = peak_value(group, 5 * 3600)
        pools.append(dict(pool=pool, name=name, cost=sum(c["cost"] for c in group),
                          weekly=caps[pool + "_weekly"], burst=burst, short=caps[pool + "_5h"]))
    pools.sort(key=lambda p: max(p["cost"]/p["weekly"], p["burst"]/p["short"]), reverse=True)
    counts = defaultdict(int)
    for c in recent:
        counts[c["model"]] += 1
    top = max(counts, key=counts.get, default=None)
    return dict(pools=pools, full_week=full_week, excluded=len(recent)-len(dated),
                totals=totals, before=before, days=days, impact=impact, top=top, count=counts.get(top, 0))


def max_count(calls, seconds):
    left = peak = 0
    for right, call in enumerate(calls):
        while calls[left]["ts"] <= call["ts"] - seconds:
            left += 1
        peak = max(peak, right - left + 1)
    return peak


def workload(calls, days, caps, by_model, recent, now):
    five, seven = max_count(calls, 18000), max_count(calls, WEEK)
    counts = [s["calls"] for d, s in sorted(days.items())[:-1]]
    active = [n for n in counts if n]
    normal = statistics.median(active) if active else 0
    typical = statistics.mean(counts)*7 if counts else 0
    busy = max((s["calls"] for s in days.values()), default=0)
    full_week = bool(calls and calls[0]["ts"] <= now-WEEK)
    sim_cards, notes, strips = [], [], []
    verdict_pills = {
        "Fits comfortably": "pill-mint",
        "Fits with little room": "pill-sun",
        "Heavy sessions can exceed limits": "pill-primary",
        "Weekly pace exceeds limit": "pill-primary",
        "Limited sample": "pill-blue",
        "Estimated rate": "pill-pink",
    }
    for name, s in by_model:
        price = per(s, "cost")
        if price <= 0:
            continue
        short, week = caps[s["pool"]+"_5h"], caps[s["pool"]+"_weekly"]
        burst, peak = price*five/short, price*seven/week
        last, usual = price*len(recent)/week, price*typical/week
        if not s["known_price"]:
            verdict = "Estimated rate"
        elif s["calls"] < 10 or not full_week:
            verdict = "Limited sample"
        elif last > 1 or usual > 1:
            verdict = "Weekly pace exceeds limit"
        elif max(burst, peak) > 1:
            verdict = "Heavy sessions can exceed limits"
        elif max(burst, peak, usual) >= .85:
            verdict = "Fits with little room"
        else:
            verdict = "Fits comfortably"
        last_lbl = f"{last:.0%}" if full_week else "—"
        usual_lbl = f"{usual:.0%}" if counts else "—"
        norm_lbl = f"${normal*price:.2f}" if active else "—"
        v_pill = verdict_pills.get(verdict, "")
        c_last = "red" if (full_week and last > 1) else ("amber" if (full_week and last >= .85) else "mint")
        c_burst = "red" if burst > 1 else ("amber" if burst >= .85 else "blue")
        w_last = min(last / 1.2, 1.0) * 100.0 if full_week else 0.0
        w_burst = min(burst / 1.2, 1.0) * 100.0
        sim_cards.append(
            '<div class="sim-card">'
            f'<div class="row-between"><strong>{escape(name)}</strong>'
            f'<span class="pill {v_pill}">{escape(verdict)}</span></div>'
            '<div class="sim-bars">'
            f'<div class="sim-bar-row"><span>Last 7d</span><div class="bar-wrap bar-cap"><div class="bar-fill" style="width:{w_last:.1f}%;background:var(--{c_last})"></div><span class="cap-mark"></span></div><strong>{last_lbl}</strong></div>'
            f'<div class="sim-bar-row"><span>Peak 5h</span><div class="bar-wrap bar-cap"><div class="bar-fill" style="width:{w_burst:.1f}%;background:var(--{c_burst})"></div><span class="cap-mark"></span></div><strong>{burst:.0%}</strong></div>'
            '</div>'
            '<div class="sim-chips">'
            f'<div><span>Peak 7d</span><b>{peak:.0%}</b></div>'
            f'<div><span>Avg wk</span><b>{usual_lbl}</b></div>'
            f'<div><span>Avg/call</span><b>${price:.4f}</b></div>'
            f'<div><span>Calls/5h</span><b>{int(short/price):,}</b></div>'
            f'<div><span>Calls/wk</span><b>{int(week/price):,}</b></div>'
            f'<div><span>Typ/Busy</span><b>{norm_lbl} / ${busy*price:.2f}</b></div>'
            '</div></div>'
        )
        if s["known_price"] and s["calls"] >= 10 and full_week:
            color = "red" if last > 1 else "amber" if last >= .85 else "green"
            # 0% -> 120% scale so the 100% limit line sits cleanly at 83.3%
            bar_w = min(last / 1.2, 1.0)
            strips.append((s["calls"], s["cost"], f'<div class="row-between"><strong>{escape(name)}</strong>'
                           f'<span>{last:.0%} of weekly cap · {burst:.0%} of 5h cap at peak · <span class="muted-sm">{escape(verdict)}</span></span></div>'
                           f'<div class="bar-wrap bar-cap"><div class="bar-fill" style="width:{bar_w:.1%};'
                           f'background:var(--{color})"></div><span class="cap-mark" title="100% weekly limit"></span></div>',
                           f'{name} alone would use {last:.0%} of a week at your recent pace and {burst:.0%} of five hours at your busiest burst ({verdict.lower()}).'))
    top_strips = sorted(strips, key=lambda item: (-item[0], -item[1]))[:4]
    notes = [item[3] for item in top_strips]
    burst_strip = (
        '<div class="burst-strip">'
        f'<div class="burst-chip"><span>Busiest 5h</span><strong>{five:,} calls</strong></div>'
        f'<div class="burst-chip"><span>Busiest 7d</span><strong>{seven:,} calls</strong></div>'
        f'<div class="burst-chip"><span>Busiest day</span><strong>{busy:,} calls</strong></div>'
        '</div>'
    )
    sim_block = (
        '<div class="viz-sub">'
        '<div class="row-between"><strong>Compare every model against your limits</strong>'
        f'<span class="pill pill-lav">{len(sim_cards)} {"model" if len(sim_cards) == 1 else "models"}</span></div>'
        '<p class="kpi-sub">Simulates running every recorded call on one model at its average observed cost. '
        'Dashed mark = 100% limit. Different models can carry different chat sizes and take more or fewer calls for the same task.</p>'
        f'<div class="sim-grid">{"".join(sim_cards)}</div></div>'
    ) if sim_cards else '<p class="kpi-sub">No observations yet.</p>'
    chart = ""
    if top_strips:
        chart = ('<div class="row-between"><span class="kpi-sub">Your most-used models — if you ran all of last week’s calls on just one model:</span>'
                 '<span class="kpi-sub"><strong>┆ 100% weekly limit</strong></span></div>' +
                 "".join(item[2] for item in top_strips))
    return burst_strip + chart + sim_block, notes


def _has_wait(c):
    return c.get("ttft_s") is not None and 0 < c["ttft_s"] < 300


def _has_speed(c):
    return c.get("gen_s") is not None and 0.05 <= c["gen_s"] < 600 and c["out"] >= 20


def model_tables(agg, prior, recent, complete, by_model, step_stats=None):
    def buckets(group):
        grouped = defaultdict(list)
        for c in group:
            grouped[c["model"]].append(c)
        result = {}
        for name, group in grouped.items():
            stats = agg(group)
            timed = [c for c in group if _has_wait(c)]
            speeds = [c["out"]/c["gen_s"] for c in timed if _has_speed(c)]
            stats["wait"] = statistics.median(c["ttft_s"] for c in timed) if len(timed) >= 10 else None
            stats["speed"] = statistics.median(speeds) if len(speeds) >= 10 else None
            result[name] = stats
        return result
    old, new = buckets(prior), buckets(recent)
    shift, highlights = [], []
    for name, _ in by_model:
        a, b = old.get(name), new.get(name)
        if not complete or not a or not b:
            continue
        steps = (step_stats or {}).get("by_model", {}).get(name, {})
        for period, stats in (("prior", a), ("recent", b)):
            counts = steps.get(period, {})
            turns = counts.get("turns", 0)
            stats["tools"] = counts.get("tools", 0)/turns if turns >= 10 else None
        shift.append((name, a, b))
        if min(a["calls"], b["calls"]) >= 20:
            for field, label in (("thinking", "thinking tokens"), ("cost", "average cost")):
                x, y = per(a, field), per(b, field)
                if x and abs(y/x-1) >= .25:
                    highlights.append((abs(b["cost"]-a["cost"]), f'{name} averaged {change(x,y)} '
                                       f'{label} per call versus the previous week '
                                       f'({a["calls"]} → {b["calls"]} calls).'))
    shift.sort(key=lambda row: -row[2]["calls"])
    return shift, [t for _, t in sorted(highlights, reverse=True)]


def chat_contribution(prior, recent, old, new):
    """Remove the same main chat from both periods, keeping helpers in totals."""
    delta = new - old
    if min(old, new) <= 0 or abs(delta) < max(0.01, 0.03 * old):
        return None
    costs = defaultdict(lambda: [0.0, 0.0])
    for i, group in enumerate((prior, recent)):
        for c in group:
            if not c.get("is_sub") and c.get("cid"):
                costs[c["cid"]][i] += c["cost"]
    if not costs:
        return None
    a, b = max(costs.values(), key=lambda pair: (pair[1] - pair[0]) * delta)
    if (b - a) / delta < 0.25:
        return None
    return dict(before=a, after=b, rest_before=max(0, old-a), rest_after=max(0, new-b))


def weekly_summary(calls, now, agg, prior=None, recent=None, complete=None):
    """Structured week-over-week metrics for clean visual comparison."""
    if prior is None or recent is None or complete is None:
        recent = [c for c in calls if now - WEEK < c["ts"] <= now]
        prior = [c for c in calls if now - 2 * WEEK < c["ts"] <= now - WEEK]
        complete = bool(calls and calls[0]["ts"] <= now - 2 * WEEK)
    pools = []
    if complete:
        for pool, label in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
            groups = [[c for c in group if c["pool"] == pool] for group in (prior, recent)]
            a, b = map(agg, groups)
            if a["calls"] or b["calls"]:
                impact = chat_contribution(*groups, a["cost"], b["cost"])
                pools.append(dict(pool=pool, label=label, prior=a, recent=b, impact=impact))
    return dict(complete=complete, pools=pools)


def _pool_label(pool):
    return "Gemini" if pool == "gemini" else "Claude & GPT"


def _build_chat_fit(pool, chats, caps):
    chats.sort(key=lambda item: item[0])
    c5, cw = caps[pool + "_5h"], caps[pool + "_weekly"]
    if not chats or c5 <= 0 or cw <= 0:
        return None
    label = _pool_label(pool)
    if len(chats) == 1:
        tot, p5 = chats[0]
        tiers = [
            dict(label=f"Your {label} chat", sub="recorded", cost=tot,
                 fit_5h=c5 / p5, fit_wk=cw / tot),
        ]
    elif len(chats) == 2:
        (t0, p0), (t1, p1) = chats[0], chats[1]
        tiers = [
            dict(label="Smaller chat", sub="smaller", cost=t0,
                 fit_5h=c5 / p0, fit_wk=cw / t0),
            dict(label="Biggest chat", sub="biggest ever", cost=t1,
                 fit_5h=c5 / p1, fit_wk=cw / t1),
        ]
    else:
        mid = len(chats) // 2
        if len(chats) % 2 == 1:
            med_t, med_p5 = chats[mid]
        else:
            med_t = (chats[mid - 1][0] + chats[mid][0]) / 2.0
            med_p5 = (chats[mid - 1][1] + chats[mid][1]) / 2.0
        heavy_idx = min(len(chats) - 2, max(1, int((len(chats) - 1) * 0.9)))
        heavy_t, heavy_p5 = chats[heavy_idx]
        mar_t, mar_p5 = chats[-1]
        tiers = [
            dict(label="Typical chat", sub="median", cost=med_t,
                 fit_5h=c5 / med_p5, fit_wk=cw / med_t),
            dict(label="Heavy chat", sub="top 10%", cost=heavy_t,
                 fit_5h=c5 / heavy_p5, fit_wk=cw / heavy_t),
            dict(label="Marathon chat", sub="biggest ever", cost=mar_t,
                 fit_5h=c5 / mar_p5, fit_wk=cw / mar_t),
        ]
    return dict(pool=pool, pool_label=label, chat_count=len(chats), cap_5h=c5, cap_weekly=cw, tiers=tiers)


def chat_fit_stats(calls, caps, pool=None):
    """Estimate how many typical, heavy, and biggest chats fit in 5h & weekly caps.

    Defaults to whichever pool has the most qualifying multi-turn chat calls (no pool lock-in),
    and attaches any other qualifying pool under ``other_pools``.
    """
    by_pool_cid = defaultdict(lambda: defaultdict(list))
    for c in calls:
        if c.get("is_sub"):
            continue
        p = c.get("pool")
        if p not in ("gemini", "3p") or (pool is not None and p != pool):
            continue
        by_pool_cid[p][c["cid"]].append(c)

    built = []
    for p, by_cid in by_pool_cid.items():
        chats = []
        total_calls = 0
        total_cost = 0.0
        for grp in by_cid.values():
            if len(grp) < 2:
                continue
            tot = sum(c["cost"] for c in grp)
            if tot <= 0:
                continue
            dated = sorted((c for c in grp if c.get("timed")), key=lambda c: c["ts"])
            peak_5h = peak_value(dated, 5 * 3600)[0] if dated else tot
            if peak_5h <= 0:
                peak_5h = tot
            chats.append((tot, peak_5h))
            total_calls += len(grp)
            total_cost += tot
        entry = _build_chat_fit(p, chats, caps)
        if entry:
            built.append((total_calls, total_cost, entry))
    if not built:
        return None
    built.sort(key=lambda item: (-item[0], -item[1], item[2]["pool"]))
    primary = built[0][2]
    primary["other_pools"] = [item[2] for item in built[1:]]
    return primary


def top_chats_data(calls, caps, limit=5):
    """Anonymous leaderboard of heaviest main chats (zero titles or IDs stored)."""
    by_cid = defaultdict(list)
    for c in calls:
        if not c.get("is_sub"):
            by_cid[c["cid"]].append(c)
    rows = []
    for cs in by_cid.values():
        cost = sum(c["cost"] for c in cs)
        if cost <= 0:
            continue
        cr = sum(c["cache_read"] for c in cs)
        fi = sum(c["fresh_in"] for c in cs)
        hit = cr / (cr + fi) * 100.0 if (cr + fi) > 0 else 0.0
        peak_ctx = max((c["fresh_in"] + c["cache_read"]) for c in cs)
        dated = [c for c in cs if c.get("timed")]
        # Pick whichever pool this chat pressed closest to its 5h limit (tie-broken by pool spend).
        pool_candidates = []
        for p in sorted({c["pool"] for c in cs if c.get("pool") in ("gemini", "3p")}):
            p_cost = sum(c["cost"] for c in cs if c["pool"] == p)
            p_dated = [c for c in dated if c["pool"] == p]
            p_peak, _ = peak_value(p_dated, 18000)
            p_cap = caps.get(p + "_5h", 0.0)
            p_pct = (p_peak / p_cap * 100.0) if (p_dated and p_cap > 0) else 0.0
            pool_candidates.append((p_pct, p_cost, p, p_peak, bool(p_dated)))
        if pool_candidates:
            pct_5h, _, pool, peak, has_dated = max(pool_candidates, key=lambda x: (x[0], x[1]))
        else:
            pool, peak, pct_5h, has_dated = "gemini", 0.0, 0.0, False
        span = dated[-1]["ts"] - dated[0]["ts"] if len(dated) > 1 else None
        pool_label = _pool_label(pool)
        ts_raw = max((c["ts"] for c in cs if c.get("ts")), default=0)
        if ts_raw:
            ts = ts_raw / 1000.0 if ts_raw > 1e12 else float(ts_raw)
            day_lbl = datetime.fromtimestamp(ts).astimezone().strftime("%b %d")
        else:
            day_lbl = "—"
        rows.append(dict(
            day=day_lbl,
            calls=len(cs),
            cost=cost,
            cache_hit_pct=hit,
            peak_ctx=peak_ctx,
            pool=pool,
            pool_label=pool_label,
            span=span, peak=peak if has_dated else None,
            pct_5h=pct_5h,
        ))
    if not rows:
        return None
    rows.sort(key=lambda r: (-r["cost"], -r["calls"]))
    return dict(total_chats=len(rows), rows=rows[:limit])


def subagent_split_data(calls):
    """Split spend and call counts between main chats and helper subagents."""
    if not calls:
        return None
    main_c = [c for c in calls if not c.get("is_sub")]
    sub_c = [c for c in calls if c.get("is_sub")]
    main_cost = sum(c["cost"] for c in main_c)
    sub_cost = sum(c["cost"] for c in sub_c)
    tot_cost = main_cost + sub_cost
    if tot_cost > 0:
        main_pct = main_cost / tot_cost * 100.0
        sub_pct = 100.0 - main_pct
    else:
        tot_n = max(1, len(calls))
        main_pct = len(main_c) / tot_n * 100.0
        sub_pct = 100.0 - main_pct
    return dict(
        main_calls=len(main_c),
        sub_calls=len(sub_c),
        main_cost=main_cost,
        sub_cost=sub_cost,
        main_pct=main_pct,
        sub_pct=sub_pct,
        main_chats=len({c["cid"] for c in main_c}),
        sub_runs=len({c["cid"] for c in sub_c}),
    )


def context_depth_data(calls):
    """Distribution of how deep chats grow (input context size per call)."""
    valid = [c for c in calls if (c["fresh_in"] + c["cache_read"]) > 0]
    if not valid:
        return None
    specs = (
        ("quick", "Quick (<50K)", 0, 50_000),
        ("medium", "Medium (50K–100K)", 50_000, 100_000),
        ("deep", "Deep (100K–200K)", 100_000, 200_000),
        ("marathon", "Marathon (200K+)", 200_000, float("inf")),
    )
    tot_n = len(valid)
    tot_cost = sum(c["cost"] for c in valid)
    peak_ctx = max(c["fresh_in"] + c["cache_read"] for c in valid)
    main_cids = defaultdict(int)
    for c in valid:
        if not c.get("is_sub"):
            main_cids[c["cid"]] += 1
    avg_turns = (sum(main_cids.values()) / len(main_cids)) if main_cids else 0.0

    tiers = []
    for key, label, lo, hi in specs:
        grp = [c for c in valid if lo <= (c["fresh_in"] + c["cache_read"]) < hi]
        n = len(grp)
        cost = sum(c["cost"] for c in grp)
        cr = sum(c["cache_read"] for c in grp)
        fi = sum(c["fresh_in"] for c in grp)
        hit = cr / (cr + fi) * 100.0 if (cr + fi) > 0 else 0.0
        tiers.append(dict(
            key=key,
            label=label,
            calls=n,
            call_pct=n / tot_n * 100.0,
            cost=cost,
            cost_pct=cost / tot_cost * 100.0 if tot_cost > 0 else 0.0,
            cache_hit_pct=hit,
        ))
    return dict(total_calls=tot_n, peak_ctx=peak_ctx, avg_turns=avg_turns, tiers=tiers)


def _pct(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int((len(sorted_vals) - 1) * q)))
    return sorted_vals[idx]


def speed_stats(calls):
    """Aggregate TTFT, streaming tokens/sec, speed over time, and context-vs-wait metrics."""
    ttft_calls = [c for c in calls if _has_wait(c)]
    if not ttft_calls:
        return None
    speed_calls = [c for c in ttft_calls if _has_speed(c)]
    ttfts = sorted(c["ttft_s"] for c in ttft_calls)
    tps_vals = sorted(c["out"] / c["gen_s"] for c in speed_calls)
    turn_vals = sorted(c["ttft_s"] + c["gen_s"] for c in speed_calls)
    ctx_ceilings = sorted({c.get("ctx_limit", 0) for c in calls if c.get("ctx_limit", 0) > 0})

    # Per-model speed race
    by_m = defaultdict(list)
    for c in speed_calls:
        by_m[c["model"]].append(c)
    min_m = 5 if any(len(v) >= 5 for v in by_m.values()) else 1
    models = []
    for mname, cs in by_m.items():
        if len(cs) < min_m:
            continue
        models.append(dict(
            model=mname,
            pool=cs[0]["pool"],
            calls=len(cs),
            med_ttft=statistics.median(c["ttft_s"] for c in cs),
            med_gen=statistics.median(c["gen_s"] for c in cs),
            med_tps=statistics.median(c["out"] / c["gen_s"] for c in cs),
            med_turn=statistics.median(c["ttft_s"] + c["gen_s"] for c in cs),
        ))
    # Pick top 8 most-used models first, then rank those 8 fastest-to-slowest.
    models.sort(key=lambda r: (-r["calls"], -r["med_tps"]))
    models = models[:8]
    models.sort(key=lambda r: (-r["med_tps"], -r["calls"]))

    # Pick top model (most timed speed calls) so daily speed & context curves are apples-to-apples.
    top_model = max(by_m.items(), key=lambda kv: len(kv[1]))[0] if by_m else None
    trend_src = by_m[top_model] if (top_model and len(by_m[top_model]) >= 5) else speed_calls
    trend_label = top_model if (top_model and len(by_m[top_model]) >= 5) else "All models"
    by_day = defaultdict(list)
    for c in trend_src:
        if c.get("timed", True) and c.get("ts"):
            ts = c["ts"] / 1000.0 if c["ts"] > 1e12 else float(c["ts"])
            day = datetime.fromtimestamp(ts).astimezone().strftime("%Y-%m-%d")
            by_day[day].append(c)
    min_d = 3 if sum(1 for v in by_day.values() if len(v) >= 3) >= 3 else 1
    trend_days = []
    for day in sorted(by_day):
        cs = by_day[day]
        if len(cs) < min_d:
            continue
        trend_days.append((
            day,
            statistics.median(c["ttft_s"] for c in cs),
            statistics.median(c["out"] / c["gen_s"] for c in cs),
            len(cs),
        ))
    trend_days = trend_days[-16:]

    # TTFT by context size (apples-to-apples on the model with the most measured wait-time calls)
    by_m_ttft = defaultdict(list)
    for c in ttft_calls:
        by_m_ttft[c["model"]].append(c)
    ctx_top = max(by_m_ttft.items(), key=lambda kv: len(kv[1]))[0] if by_m_ttft else None
    ctx_src = by_m_ttft[ctx_top] if (ctx_top and len(by_m_ttft[ctx_top]) >= 20) else ttft_calls
    ctx_label = ctx_top if (ctx_top and len(by_m_ttft[ctx_top]) >= 20) else "All models"
    specs = (
        ("quick", "Quick (<50K)", 0, 50_000),
        ("medium", "Medium (50K–100K)", 50_000, 100_000),
        ("deep", "Deep (100K–200K)", 100_000, 200_000),
        ("marathon", "Marathon (200K+)", 200_000, float("inf")),
    )
    by_context = []
    for key, label, lo, hi in specs:
        grp = [c for c in ctx_src if lo <= (c["fresh_in"] + c["cache_read"]) < hi]
        if not grp:
            continue
        grp_sp = [c for c in grp if _has_speed(c)]
        by_context.append(dict(
            key=key,
            label=label,
            calls=len(grp),
            med_ttft=statistics.median(c["ttft_s"] for c in grp),
            med_tps=statistics.median(c["out"] / c["gen_s"] for c in grp_sp) if grp_sp else 0.0,
        ))

    # Compare warm vs cold TTFT only on comparable larger turns (>=50K context) so tiny first turns don't skew it.
    big_src = [c for c in ctx_src if (c["fresh_in"] + c["cache_read"]) >= 50_000]
    warm = [c["ttft_s"] for c in big_src if c["cache_read"] / (c["fresh_in"] + c["cache_read"]) >= 0.80]
    cold = [c["ttft_s"] for c in big_src if c["cache_read"] / (c["fresh_in"] + c["cache_read"]) < 0.20]
    cache_ttft = (
        dict(warm=statistics.median(warm), cold=statistics.median(cold), warm_n=len(warm), cold_n=len(cold))
        if len(warm) >= 5 and len(cold) >= 5 else None
    )

    return dict(
        n_calls=len(ttft_calls),
        n_speed=len(speed_calls),
        med_ttft=statistics.median(ttfts),
        p90_ttft=_pct(ttfts, 0.90),
        med_tps=statistics.median(tps_vals) if tps_vals else 0.0,
        med_turn=statistics.median(turn_vals) if turn_vals else 0.0,
        ctx_ceilings=ctx_ceilings,
        models=models,
        trend_model=trend_label,
        trend_days=trend_days,
        ctx_model=ctx_label,
        by_context=by_context,
        cache_ttft=cache_ttft,
    )


def tools_stats(step_stats):
    """Aggregate tool calls, prompts -> turns -> tools effort, reliability, and per-model efficiency."""
    if not step_stats or step_stats.get("total_steps", 0) <= 0:
        return None
    total = step_stats["total_steps"]
    prompts = step_stats.get("user_prompts", 0)
    turns = step_stats.get("ai_turns", 0)
    tools = step_stats.get("tool_calls", 0)
    compactions = step_stats.get("compactions", 0)
    errors = step_stats.get("error_steps", 0)
    durs = sorted(step_stats.get("tool_durs") or ())

    by_m_raw = step_stats.get("by_model") or {}
    min_turns = 10 if any(v.get("turns", 0) >= 10 for v in by_m_raw.values()) else 1
    models = []
    for mname, v in by_m_raw.items():
        mt = v.get("turns", 0)
        if mt < min_turns:
            continue
        mtools = v.get("tools", 0)
        merr = v.get("errors", 0)
        mdurs = v.get("tool_durs") or ()
        models.append(dict(
            model=mname,
            turns=mt,
            tools=mtools,
            tools_per_turn=mtools / mt if mt else 0.0,
            errors=merr,
            err_pct=merr / max(1, mt + mtools) * 100.0,
            med_tool_s=statistics.median(mdurs) if mdurs else 0.0,
        ))
    models.sort(key=lambda r: (-r["turns"], -r["tools"]))
    models = models[:8]

    by_day_raw = step_stats.get("by_day") or {}
    min_dt = 3 if sum(1 for v in by_day_raw.values() if v.get("turns", 0) >= 3) >= 3 else 1
    daily = []
    for day in sorted(by_day_raw):
        v = by_day_raw[day]
        dt = v.get("turns", 0)
        if dt < min_dt:
            continue
        daily.append((day, v.get("tools", 0) / dt, v.get("tools", 0), dt, v.get("prompts", 0)))
    daily = daily[-16:]

    return dict(
        total_steps=total,
        user_prompts=prompts,
        ai_turns=turns,
        tool_calls=tools,
        compactions=compactions,
        error_steps=errors,
        success_pct=(1.0 - errors / total) * 100.0,
        tools_per_turn=tools / turns if turns else 0.0,
        turns_per_prompt=turns / prompts if prompts else 0.0,
        tools_per_prompt=tools / prompts if prompts else 0.0,
        med_tool_s=statistics.median(durs) if durs else 0.0,
        p90_tool_s=_pct(durs, 0.90) if durs else 0.0,
        models=models,
        daily=daily,
    )


def _cache_cost_components(calls):
    fresh_c = sum(c["cost_uncached"] - c["cost_visible"] - c["cost_thinking"] for c in calls)
    cached_c = sum((c["cache_read"] + c["fresh_in"]) * c["rates"][1] / 1e6 for c in calls)
    out_c = sum(c["cost_visible"] + c["cost_thinking"] for c in calls)
    return fresh_c, cached_c, out_c


def cache_upside_data(calls, stats, caps):
    """Realistic cache upside ladder (current avg vs higher targets) + fresh-input miss causes."""
    cur_hit = stats["cache_hit_pct"]
    cur_cost = stats["cost"]
    if not calls or cur_cost <= 0:
        return None
    cur_miss = max(0.0, 1.0 - cur_hit / 100.0)
    reducible_savings = sum(c["fresh_in"] * max(0.0, c["rates"][0] - c["rates"][1]) / 1e6 for c in calls)

    # Best real multi-turn chat cache hit (for context note)
    by_cid = defaultdict(lambda: [0, 0, 0])
    for c in calls:
        if not c.get("is_sub"):
            st = by_cid[c["cid"]]
            st[0] += 1
            st[1] += c["cache_read"]
            st[2] += c["fresh_in"]
    best_chat_hit = max(
        (cr / (cr + fi) * 100.0 for n, cr, fi in by_cid.values() if n >= 10 and (cr + fi) > 0),
        default=None,
    )

    active_pools = sorted({c["pool"] for c in calls if c.get("pool") in ("gemini", "3p")}) or ["gemini", "3p"]
    ref_5h = sum(caps[p + "_5h"] for p in active_pools)
    ref_wk = sum(caps[p + "_weekly"] for p in active_pools)
    rows = [
        dict(label=f"Your average ({cur_hit:.1f}%)", pct=cur_hit, cost=cur_cost,
             stretch=1.0, eff_5h=ref_5h, eff_wk=ref_wk, current=True)
    ]
    if cur_hit >= 92.0:
        targets = [t for t in (96.0, 98.0, 99.0) if t > cur_hit + 0.3]
    else:
        above = [t for t in (60.0, 75.0, 85.0, 90.0, 95.0, 98.0, 99.0) if t > cur_hit + 2.0]
        if len(above) <= 3:
            targets = above
        else:
            targets = [above[0], above[len(above) // 2], above[-1]]
    for target in targets:
        if cur_miss <= 1e-9:
            continue
        desc = f"What if you reached {target:g}%?" if target == targets[-1] else f"At {target:g}%"
        scale = (1.0 - target / 100.0) / cur_miss
        est = cur_cost - (1.0 - scale) * reducible_savings
        if est <= 0 or est >= cur_cost / 1.005:
            continue
        stretch = cur_cost / est
        rows.append(dict(
            label=desc, pct=target, cost=est, stretch=stretch,
            eff_5h=ref_5h * stretch, eff_wk=ref_wk * stretch, current=False,
        ))

    # Breakdown of where uncached (fresh_in) tokens come from
    last = {}
    overlap = 0
    overlap_value = 0.0
    causes = {"new_turn": 0, "cold_break": 0, "first_turn": 0, "model_switch": 0}
    for c in calls:
        prev = last.get(c["cid"])
        last[c["cid"]] = c
        fi = c["fresh_in"]
        tot_in = c["cache_read"] + fi
        call_hit = (c["cache_read"] / tot_in) if tot_in > 0 else 0.0
        if not prev:
            causes["first_turn"] += fi
        elif (c["model"], c["slug"]) != (prev["model"], prev["slug"]):
            causes["model_switch"] += fi
        elif c["cache_read"] == 0 or (c.get("timed") and prev.get("timed") and (c["ts"] - prev["ts"]) >= 300 and call_hit < 0.50):
            causes["cold_break"] += fi
        else:
            causes["new_turn"] += fi
        # Input length alone cannot confirm shared content. Test a bounded
        # scenario only for calls following a switch or a cold start.
        if prev and ((c["model"], c["slug"]) != (prev["model"], prev["slug"])
                     or c["cache_read"] == 0):
            candidate = min(fi, max(0, prev["fresh_in"] + prev["cache_read"] - c["cache_read"]))
            overlap += candidate
            overlap_value += candidate * max(0, c["rates"][0] - c["rates"][1]) / 1e6
    tot_fi = sum(causes.values())
    miss_parts = []
    if tot_fi > 0:
        for key, lbl in (
            ("new_turn", "Other follow-ups"),
            ("cold_break", "Cold starts or long gaps"),
            ("first_turn", "First calls"),
            ("model_switch", "After model switches"),
        ):
            v = causes[key]
            if v > 0:
                miss_parts.append(dict(key=key, label=lbl, tokens=v, pct=v / tot_fi * 100.0))

    best_row = rows[-1] if len(rows) > 1 else None
    return dict(
        cur_hit=cur_hit,
        cur_cost=cur_cost,
        cost_uncached=stats["cost_uncached"],
        cache_saved=stats["cache_saved"],
        best_chat_hit=best_chat_hit,
        best_target=best_row["pct"] if best_row else None,
        best_stretch=best_row["stretch"] if best_row else 1.0,
        rows=rows,
        miss_parts=miss_parts,
        overlap=overlap,
        overlap_value=overlap_value,
        overlap_hit=100 * (stats["cache_read"] + overlap) / max(1, stats["total_in"]),
    )


def cache_scenarios(calls):
    fresh, cached, output = _cache_cost_components(calls)
    return [(pct, output+fresh*(1-pct/100)+cached*pct/100) for pct in (0, 50, 90, 95, 100)]


def reuse_groups(calls):
    groups = defaultdict(list)
    last = {}
    for c in calls:
        if c["ctx_used"]:
            groups["Context ≥100k" if c["ctx_used"] >= 100000 else "Context below 100k"].append(c)
        prev = last.get(c["cid"])
        last[c["cid"]] = c
        if not prev or not c["timed"] or not prev["timed"]:
            continue
        minutes = (c["ts"]-prev["ts"])/60
        if minutes <= 0:
            continue
        if (c["model"], c["slug"]) != (prev["model"], prev["slug"]):
            groups["After a model or effort switch"].append(c)
            continue
        groups["Unchanged model and effort"].append(c)
        for end, label in ((5, "Under 5 min"), (15, "5–15 min"), (30, "15–30 min"),
                           (60, "30–60 min"), (float("inf"), "60+ min")):
            if minutes < end:
                groups[label].append(c)
                break
    return groups


def cache_panel(calls, stats, agg):
    groups = reuse_groups(calls)
    facts = []
    gap_specs = (
        ("Under 5 min", "<5m"),
        ("5–15 min", "5–15m"),
        ("15–30 min", "15–30m"),
        ("30–60 min", "30–60m"),
        ("60+ min", "60m+"),
    )
    w, h = 420, 148
    pl, pr, pt, pb = 18, 18, 22, 34
    pw, ph = w - pl - pr, h - pt - pb
    step = pw / len(gap_specs)
    bar_w = min(44.0, step * 0.62)
    grid = [
        f'<line x1="{pl}" y1="{pt + ph * (1 - f):.1f}" x2="{w-pr}" y2="{pt + ph * (1 - f):.1f}" '
        'stroke="var(--line)" stroke-width="1.2" stroke-dasharray="4 4"/>'
        for f in (0.5, 1.0)
    ]
    bars = []
    has_gap = False
    for idx, (name, short_lbl) in enumerate(gap_specs):
        subset = groups[name]
        cx = pl + step * (idx + 0.5)
        if subset:
            has_gap = True
            s = agg(subset)
            reused = sum(c["cache_read"] > 0 for c in subset)
            hit_pct = max(0.0, min(100.0, s["cache_hit_pct"]))
            any_pct = reused / len(subset) * 100.0
            bh = max(4.0, hit_pct / 100.0 * ph) if hit_pct > 0 else 0.0
            by = pt + ph - bh
            fill = "url(#hatch-mint)" if hit_pct >= 75 else ("url(#hatch-amber)" if hit_pct >= 40 else "url(#hatch-coral)")
            if bh > 0:
                bars.append(f'<rect x="{cx - bar_w/2 + 2:.1f}" y="{by + 2:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" fill="var(--shadow-ink)" opacity=".16"/>')
                bars.append(
                    f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" '
                    f'fill="{fill}" stroke="var(--border-ink)" stroke-width="1.6">'
                    f'<title>{escape(name)}: {hit_pct:.1f}% input reused · {any_pct:.0f}% any reuse · {len(subset):,} calls · {per(s,"fresh_in"):,.0f} fresh/call</title></rect>'
                )
            bars.append(f'<text x="{cx:.1f}" y="{max(12.0, by - 5.0):.1f}" text-anchor="middle" font-size="9.5" font-weight="900" fill="var(--ink)">{hit_pct:.0f}%</text>')
            cnt_lbl = f'{len(subset):,} · {any_pct:.0f}% hit'
            if name in ("15–30 min", "30–60 min") and len(subset) >= 3:
                facts.append(f"{name}: {reused} of {len(subset)} follow-ups reused cached input.")
        else:
            bars.append(f'<text x="{cx:.1f}" y="{pt + ph - 5.0:.1f}" text-anchor="middle" font-size="9" font-weight="750" fill="var(--muted)">—</text>')
            cnt_lbl = '0 calls'
        bars.append(
            f'<text x="{cx:.1f}" y="{h-19}" text-anchor="middle" font-size="9.5" font-weight="850" fill="var(--ink)">{escape(short_lbl)}</text>'
            f'<text x="{cx:.1f}" y="{h-7}" text-anchor="middle" font-size="7.6" font-weight="700" fill="var(--muted)">{escape(cnt_lbl)}</text>'
        )
    base = f'<path d="M{pl-2} {pt+ph:.1f} H{w-pr+2}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
    gap_chart = (
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Cache input reused by break duration">'
        f'{"".join(grid)}{"".join(bars)}{base}</svg>'
    ) if has_gap else '<p class="kpi-sub">No follow-up gap timings recorded yet.</p>'

    def _reuse_card(label, subset, is_switch=False):
        cls = "reuse-card is-switch" if is_switch else "reuse-card"
        if not subset:
            return (f'<div class="{cls}"><span class="kpi-lbl">{escape(label)}</span>'
                    '<div class="rc-big">—</div><div class="rc-meta">No calls recorded yet</div></div>')
        s = agg(subset)
        reused = sum(c["cache_read"] > 0 for c in subset)
        return (
            f'<div class="{cls}"><span class="kpi-lbl">{escape(label)}</span>'
            f'<div class="rc-big">{s["cache_hit_pct"]:.1f}%</div>'
            f'<div class="rc-meta">{reused/len(subset):.0%} any reuse · {len(subset):,} calls<br>'
            f'{per(s,"fresh_in"):,.0f} new input / call</div></div>'
        )

    same = groups["Unchanged model and effort"]
    switched = groups["After a model or effort switch"]
    if len(switched) >= 3:
        reused_sw = sum(c["cache_read"] > 0 for c in switched)
        facts.append(f"After a model or effort switch: {reused_sw} of {len(switched)} follow-ups reused cached input.")
    detail = (
        '<div class="viz-sub">'
        '<div class="row-between"><strong>Cache reuse after breaks &amp; model switches</strong>'
        '<span class="pill pill-blue">% input reused</span></div>'
        '<div class="kpi-sub">Compares consecutive calls in the same chat. Gaps include processing time.</div>'
        f'{gap_chart}'
        '<div class="reuse-pair">'
        f'{_reuse_card("Same model & effort", same, False)}'
        f'{_reuse_card("After model switch", switched, True)}'
        '</div></div>'
    )
    if stats["cost"]:
        facts.insert(0, f'Caching stretched your budget by about {stats["cost_uncached"]/stats["cost"]:.2f}× '
                     f'(estimated cost fell from ${stats["cost_uncached"]:,.2f} to ${stats["cost"]:,.2f}, saving ${stats["cache_saved"]:,.2f}).')
    if len(same) >= 3 and len(switched) >= 3:
        facts.append(f'Staying on the same model reused {agg(same)["cache_hit_pct"]:.1f}% of input vs. '
                     f'{agg(switched)["cache_hit_pct"]:.1f}% after switching models or effort.')
    return detail, facts


def value_panel(days, stats, pace, caps, paid, fx, plan_cost=20.0):
    lines = [f'Your 30-day pace is ${pace:.2f} at API rates ({pace/plan_cost:.1f}× the ${plan_cost:g}/mo reference plan).']
    lines.append(f'Retained local usage (${stats["cost"]:.2f}) equals {stats["cost"]/plan_cost:.1f} months of a ${plan_cost:g} plan at API rates.')
    if paid:
        lines.append(f'Against your ₹{paid:g} bill (at ₹{fx:g}/USD), that pace is {pace*fx/paid:.1f}× what you pay.')
    if stats["total"] and stats["cost"]:
        output = stats["cost_thinking"]+stats["cost_visible"]
        lines.append(f'Output + thinking is just {stats["out"]/stats["total"]:.2%} of your tokens, but {output/stats["cost"]:.1%} of estimated cost.')
    ordered = sorted(days.items(), reverse=True)
    max_day = max((s["cost"] for _, s in ordered), default=0.0) or 1.0
    rows = []
    for ds, s in ordered:
        gc, pc, tot, sav = s["gemini_cost"], s["3p_cost"], s["cost"], s["cache_saved"]
        gw = (gc / max_day * 100.0) if gc > 0 else 0.0
        pw = (pc / max_day * 100.0) if pc > 0 else 0.0
        if gc > 0 and gw < 2.0:
            gw = 2.0
        if pc > 0 and pw < 2.0:
            pw = 2.0
        bar_segs = (
            (f'<div style="width:{gw:.1f}%;background:var(--mint)" title="Gemini ${gc:.2f}"></div>' if gc > 0 else '')
            + (f'<div style="width:{pw:.1f}%;background:var(--lav)" title="Claude & GPT ${pc:.2f}"></div>' if pc > 0 else '')
        )
        split_txt = f'Gem ${gc:.2f} · C/G ${pc:.2f}' if (gc > 0 and pc > 0) else (f'Gemini ${gc:.2f}' if gc > 0 else (f'Claude/GPT ${pc:.2f}' if pc > 0 else 'Rest day'))
        rows.append(
            '<div class="ledger-row">'
            f'<div class="ledger-day"><strong>{escape(ds)}</strong><span>{s["calls"]:,.0f} calls</span></div>'
            f'<div class="ledger-mid"><div class="stack-bar">{bar_segs}</div>'
            f'<div class="ledger-split">{escape(split_txt)}</div></div>'
            f'<div class="ledger-amt"><strong>${tot:,.2f}</strong>'
            f'<span class="saved-tag">saved ${sav:,.2f}</span></div>'
            '</div>'
        )
    ledger = f'<div class="ledger-list">{"".join(rows)}</div>' if rows else '<p class="kpi-sub">No observations yet.</p>'
    text = (
        '<div class="viz-sub">'
        '<div class="row-between"><strong>Daily totals</strong>'
        f'<span class="pill pill-mint">{len(rows)} {"day" if len(rows) == 1 else "days"}</span></div>'
        '<div class="legend" style="margin-top:5px">'
        '<span><span class="dot" style="background:var(--mint)"></span>Gemini</span>'
        '<span><span class="dot" style="background:var(--lav)"></span>Claude &amp; GPT</span>'
        '</div>'
        f'{ledger}</div>'
    )
    return text, lines


def match_model_pattern(pat, key):
    return bool(re.search(
        r"(?<![a-z0-9.])" + re.escape(pat) + r"(?![a-z0-9.]|-[0-9]|\s+[0-9]|-(?:pro|turbo|ultra|max|mini|lite)\b)",
        key,
    ))


def repricing(calls, previous, rate, root):
    if not previous or previous == rate or not all(ch in "0123456789abcdef" for ch in previous):
        return ""
    path = root / "archive" / "rates" / (previous+".json")
    if not path.is_file():
        return "Previous rate file unavailable."
    old = json.loads(path.read_text())
    changes = defaultdict(float)
    for c in calls:
        key = (c["model"]+" "+c["slug"]).lower()
        before = next((r for pat, r, _ in old["patterns"] if match_model_pattern(pat, key)), None)
        if not before:
            before = old["exact"].get(c["slug"].lower(), [None])[0]
        if not before or not c["known_price"]:
            continue
        if list(c["rates"]) != before:
            changes[c["model"]] += c["cost"] - sum(t*r/1e6 for t, r in zip(
                (c["fresh_in"], c["cache_read"], c["out"]), before))
    if not changes:
        return "The reference rate file changed, but no matching retained calls changed price."
    return (f"Repricing the same retained calls changes the estimate by {sum(changes.values()):+.2f} USD "
            f"across {len(changes)} models.")


def analyze(calls, days, by_model, now, agg, caps, pace, paid, fx, step_stats=None, plan_cost=20.0):
    stats = agg(calls)
    prior, recent, complete, summary, _ = weekly(calls, now, agg)
    week_viz = weekly_summary(calls, now, agg, prior=prior, recent=recent, complete=complete)
    chat_fit = chat_fit_stats(calls, caps)
    top_chats = top_chats_data(calls, caps)
    sub_split = subagent_split_data(calls)
    ctx_depth = context_depth_data(calls)
    speed = speed_stats(calls)
    tools = tools_stats(step_stats)
    cache_upside = cache_upside_data(calls, stats, caps)
    score, simulations = workload(calls, days, caps, by_model, recent, now)
    model_changes, shifts = model_tables(agg, prior, recent, complete, by_model, step_stats)
    cache, reuse = cache_panel(calls, stats, agg)
    value, worth = value_panel(days, stats, pace, caps, paid, fx, plan_cost=plan_cost)
    facts = summary + worth + reuse + simulations + shifts[:3]

    recent_by_model = defaultdict(float)
    for c in recent:
        recent_by_model[c["model"]] += c["cost"]

    return dict(
        score=score,
        models=model_usage(recent, agg, caps),
        switching=switch_reuse(calls, agg),
        burst=max_count([c for c in recent if c["timed"]], 18000),
        overview=overview_week(calls, prior, recent, now, caps, agg),
        model_changes=model_changes,
        peaks=usage_peaks(calls, caps),
        week_viz=week_viz,
        chat_fit=chat_fit,
        top_chats=top_chats,
        sub_split=sub_split,
        ctx_depth=ctx_depth,
        speed=speed,
        tools=tools,
        cache_upside=cache_upside,
        cache_details=cache,
        value_details=value,
        recent_by_model=dict(recent_by_model),
        facts=facts,
        summary=summary,
        shifts=shifts[:3],
        simulations=simulations,
        reuse=reuse,
        worth=worth,
    )


def delta(prev, cur, key):
    try:
        return float(cur[key])-float(prev[key])
    except (TypeError, KeyError, ValueError):
        return None


def meter_forecast(history, key, reset_id, reset, now, remaining, rate):
    """Seconds to zero at the observed all-device drain rate, or None.

    Use only the uninterrupted tail of this meter's current reset window.
    A five-hour reset doesn't replenish the weekly meter. Meter movement
    never gets attributed to a particular device, model or dollar cost.
    """
    short = key.endswith("_5h")
    length = 18000 if short else WEEK
    end = now.timestamp()
    if not reset_id or not reset or not 0 < reset - end <= length or not remaining:
        return None
    start, earliest, drops = end, round(remaining, 8), 0
    for row in reversed(history):
        if (row.get(key + "_reset") != reset_id
                or row.get("rate_id") != rate or row.get("quality") != "complete"):
            break
        try:
            # Saved timestamps are local wall times, without a UTC offset.
            stamp = datetime.fromisoformat(row["timestamp_local"])
            ts = stamp.replace(tzinfo=now.tzinfo).timestamp()
            left = float(row[key + "_rem"])
        except (KeyError, TypeError, ValueError, OverflowError):
            break
        if not reset - length <= ts <= start or not earliest <= left <= 1:
            break
        if ts == start and earliest != left:
            break
        drops += left > earliest
        start, earliest = ts, left
    span = end - start
    used = earliest - round(remaining, 8)
    if drops < 2 or used < .01 - 1e-9 or span < (900 if short else DAY):
        return None
    return remaining * span / used


def daily_spike(days, today):
    """Largest unusual day in the latest week against the preceding seven days."""
    end = date.fromisoformat(today)
    keys = [(end - timedelta(days=i)).isoformat() for i in range(14)]
    # The first day of retained history might itself be partial.
    if not all(k in days for k in keys) or min(days) >= keys[-1]:
        return None
    baseline = [days[k]["cost"] for k in keys[7:]]
    if sum(x > 0 for x in baseline) < 4:
        return None
    typical = statistics.median(baseline)
    mad = statistics.median(abs(x - typical) for x in baseline)
    peak = max(keys[:7], key=lambda k: days[k]["cost"])
    if days[peak]["cost"] >= max(2 * typical, typical + 3 * mad, typical + .01):
        return peak, typical
    return None


def model_usage(recent, agg, caps):
    """Observed model costs and one like-for-like price comparison."""
    groups = defaultdict(list)
    for c in recent:
        groups[c["model"]].append(c)
    rows, candidates = [], []
    for name, group in groups.items():
        prices = {(c["pool"], c["rates"]) for c in group if c["known_price"]}
        known = len(prices) == 1 and all(c["known_price"] for c in group)
        pool, rates = group[0]["pool"], group[0]["rates"]
        rows.append((name, dict(agg(group), pool=pool, rates=rates if known else None)))
        main = [c for c in group if not c["is_sub"] and c["timed"]]
        if known and len(main) >= 10:
            candidates.append((name, dict(agg(main), pool=pool, rates=rates)))
    rows.sort(key=lambda pair: -pair[1]["cost"])
    # Prefer frequently used alternatives in the same pool. Holding actual
    # token counts fixed isolates pricing from task and effort differences.
    candidates.sort(key=lambda pair: -pair[1]["calls"])
    for name, source in sorted(candidates, key=lambda pair: -pair[1]["cost"]):
        for target, other in candidates:
            if source["pool"] != other["pool"] or source["rates"] == other["rates"]:
                continue
            replay = sum(source[k] * r / 1e6 for k, r in
                         zip(("fresh_in", "cache_read", "out"), other["rates"]))
            saving = source["cost"] - replay
            if saving >= .01:
                return rows, dict(source=name, target=target, calls=source["calls"], saving=saving,
                                  share=saving / caps[source["pool"] + "_weekly"])
    return rows, None


def switch_reuse(calls, agg):
    groups = reuse_groups(calls)
    result = []
    for label in ("Unchanged model and effort", "After a model or effort switch"):
        group = [c for c in groups[label] if c["fresh_in"] + c["cache_read"]]
        if len(group) < 3:
            return None
        result.append((len(group), agg(group)["cache_hit_pct"]))
    return result

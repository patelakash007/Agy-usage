"""Aggregate-only analysis for the local CLI report."""
import json
from bisect import bisect_left, bisect_right
import re
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from html import escape

DAY = 86400
WEEK = 7 * DAY
CATEGORIES = ("fresh", "cache", "thinking", "visible")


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


def weekly_cost_bridge(prior, recent, agg):
    """Reprice one factor at a time, holding later factors at prior-week levels.

    A new model enters at its observed average. A departing model leaves at its
    old average. Neither contributes to within-model changes without both weeks.
    """
    if min(len(prior), len(recent)) < 10:
        return None
    groups = defaultdict(lambda: ([], []))
    for i, week in enumerate((prior, recent)):
        for c in week:
            if not (c.get("known_price") and c.get("timed") and c.get("rates")):
                return None
            groups[c["model"], tuple(c["rates"])][i].append(c)

    old = sum(c["cost"] for c in prior)
    new = sum(c["cost"] for c in recent)
    volume = old * (len(recent) / len(prior) - 1)
    mix = -old - volume
    size = cache = thinking = reply = 0.0
    for (_, (fresh_rate, cache_rate, _)), (before, after) in groups.items():
        if not after:
            continue
        b = agg(after)
        if not before:
            mix += b["cost"]
            continue
        a = agg(before)
        factor = len(after) / len(before)
        mix += a["cost"] * factor
        # With no prior input, use the new split and assign it all to size.
        hit = (a if a["total_in"] else b)["cache_hit_pct"] / 100
        unit = fresh_rate * (1 - hit) + cache_rate * hit
        size += (b["total_in"] - factor * a["total_in"]) * unit / 1e6
        cache += (b["cache_read"] - hit * b["total_in"]) * (cache_rate - fresh_rate) / 1e6
        thinking += b["cost_thinking"] - factor * a["cost_thinking"]
        reply += b["cost_visible"] - factor * a["cost_visible"]
    parts = [("Call count", volume), ("Model mix", mix), ("Input size", size),
             ("Cache reuse", cache), ("Thinking", thinking), ("Replies", reply)]
    # Suppress inconsistent or incomplete pricing records instead of inventing a residual.
    if abs(sum(amount for _, amount in parts) - (new - old)) > 1e-6:
        return None
    return dict(delta=new - old, parts=parts)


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
        if not group or min(caps[pool + "_weekly"], caps[pool + "_5h"]) <= 0:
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
            speeds = [c["out"]/c["gen_s"] for c in group if _has_speed(c)]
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
                                       f'{label} per call versus the same point in the previous observed cycle '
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
                priced = not a["unpriced"] and not b["unpriced"]
                impact = chat_contribution(*groups, a["cost"], b["cost"]) if priced else None
                pools.append(dict(pool=pool, label=label, prior=a, recent=b, impact=impact, priced=priced))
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
        typical_idx = (len(chats) - 1) // 2
        heavy_idx = min(len(chats) - 2, int((len(chats) - 1) * 0.9))
        mar_idx = len(chats) - 1
        chosen = [("Typical chat", "median", typical_idx)]
        if heavy_idx not in (typical_idx, mar_idx):
            chosen.append(("Heavy chat", "top 10%", heavy_idx))
        chosen.append(("Marathon chat", "biggest ever", mar_idx))
        tiers = []
        for label_text, sub, idx in chosen:
            tot, p5 = chats[idx]
            tiers.append(dict(label=label_text, sub=sub, cost=tot,
                              fit_5h=c5 / p5, fit_wk=cw / tot))
    return dict(pool=pool, pool_label=label, chat_count=len(chats), cap_5h=c5, cap_weekly=cw, tiers=tiers)


def chat_fit_stats(calls, caps, pool=None, short_ends=None):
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
            if short_ends is not None:
                peak_5h = chat_quota_peak(dated, short_ends.get(p, ()))
                if not peak_5h or len(dated) != len(grp):
                    continue
            else:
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


def top_chats_data(calls, caps, limit=5, short_ends=None, baseline_pct=None):
    """Anonymous leaderboard of heaviest main chats (zero titles or IDs stored)."""
    if baseline_pct is None:
        all_in = sum(c["fresh_in"] + c["cache_read"] for c in calls)
        baseline_pct = (sum(c["cache_read"] for c in calls) / all_in * 100.0) if all_in else None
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
            if short_ends is None:
                p_peak, _ = peak_value(p_dated, 18000)
            else:
                p_peak = chat_quota_peak(p_dated, short_ends.get(p, ()))
            p_cap = caps.get(p + "_5h", 0.0)
            p_pct = (p_peak / p_cap * 100.0) if (p_dated and p_cap > 0) else 0.0
            pool_candidates.append((p_pct, p_cost, p, p_peak, bool(p_peak)))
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
            cache_vs=cache_vs_baseline(cs, baseline_pct),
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

    def usage(group):
        cached = sum(c["cache_read"] for c in group)
        inputs = cached + sum(c["fresh_in"] for c in group)
        return dict(tokens=inputs + sum(c["out"] for c in group),
                    hit=100 * cached / inputs if inputs else None)

    return dict(
        main_usage=usage(main_c), sub_usage=usage(sub_c),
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
            fresh_cost=sum(c["cost_fresh"] for c in grp),
            cache_cost=sum(c["cost_cache"] for c in grp),
            output_cost=sum(c["cost_thinking"] + c["cost_visible"] for c in grp),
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


def cache_vs_baseline(calls, baseline_pct):
    """Compare a batch of calls' caching against an overall baseline hit rate (e.g. lifetime %)."""
    if not calls or baseline_pct is None:
        return None
    priced = [c for c in calls if c.get("known_price") and c.get("rates")]
    tot_in_all = sum(c["fresh_in"] + c["cache_read"] for c in calls)
    if not tot_in_all:
        return None
    ratio = max(0.0, min(1.0, baseline_pct / 100.0))
    if not priced:
        hit_pct = sum(c["cache_read"] for c in calls) / tot_in_all * 100.0
        return dict(
            calls=len(calls),
            hit_pct=hit_pct,
            baseline_pct=baseline_pct,
            diff_pts=hit_pct - baseline_pct,
            saved_usd=None,
            actual_cost=None,
            baseline_cost=None,
            unpriced=len(calls),
        )
    tot_in_priced = sum(c["fresh_in"] + c["cache_read"] for c in priced)
    if tot_in_priced:
        hit_pct = sum(c["cache_read"] for c in priced) / tot_in_priced * 100.0
    else:
        hit_pct = sum(c["cache_read"] for c in calls) / tot_in_all * 100.0
    actual_in_cost = 0.0
    expected_in_cost = 0.0
    for c in priced:
        in_t = c["fresh_in"] + c["cache_read"]
        r_in, r_ca = c["rates"][0], c["rates"][1]
        actual_in_cost += (c["fresh_in"] * r_in + c["cache_read"] * r_ca) / 1_000_000.0
        expected_in_cost += in_t * ((1.0 - ratio) * r_in + ratio * r_ca) / 1_000_000.0
    saved_usd = expected_in_cost - actual_in_cost
    actual_total = sum(c["cost"] for c in priced)
    return dict(
        calls=len(calls),
        hit_pct=hit_pct,
        baseline_pct=baseline_pct,
        diff_pts=hit_pct - baseline_pct,
        saved_usd=saved_usd,
        actual_cost=actual_total,
        baseline_cost=actual_total + saved_usd,
        unpriced=len(calls) - len(priced),
    )


def cache_upside_data(calls, stats, *, pool=None):
    """Bound possible extra reuse by the length of the preceding input in each chat."""
    if not calls or stats["cost"] <= 0:
        return None

    # Breakdown of where uncached (fresh_in) tokens come from
    last = {}
    overlap = 0
    overlap_value = 0.0
    causes = {"new_turn": 0, "cold_break": 0, "first_turn": 0, "model_switch": 0}
    for c in calls:
        prev = last.get(c["cid"])
        last[c["cid"]] = c
        # Preserve the actual previous turn even when a chat crosses pools.
        if pool is not None and c["pool"] != pool:
            continue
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
        if (_dated_followup(prev, c) and c.get("known_price") and prev["pool"] == c["pool"]
                and ((c["model"], c["slug"]) != (prev["model"], prev["slug"]) or c["cache_read"] == 0)):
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

    return dict(
        hit=stats["cache_hit_pct"], cost=stats["cost"], count=stats["calls"],
        miss_parts=miss_parts, overlap=overlap, overlap_value=overlap_value,
        overlap_hit=100 * (stats["cache_read"] + overlap) / max(1, stats["total_in"]),
    )


def allowance_comparisons(calls, prior, recent, complete, agg, caps):
    """Use each pool's own API-value references. Never export conversation IDs."""
    chats = defaultdict(list)
    for c in calls:
        if not c.get("is_sub"):
            chats[c["cid"]].append(c)
    # Mixed chats cannot be priced as examples of a single model.
    samples = defaultdict(list)
    for chat in chats.values():
        if len(chat) >= 2 and len({c["model"] for c in chat}) == 1:
            samples[chat[0]["pool"], chat[0]["model"]].append(sum(c["cost"] for c in chat))

    def capacity(group, budgets, name=None):
        st = agg(group)
        if st["calls"] < 10 or st["cost"] <= 0 or not all(c.get("known_price") for c in group):
            return None
        costs = samples.get((group[0]["pool"], name), ())
        typical = statistics.median(costs) if len(costs) >= 3 else None
        windows = []
        for budget in budgets:
            scale = budget / st["cost"]
            windows.append(dict(tokens=st["total"] * scale, calls=st["calls"] * scale,
                                **{k: st[k]*scale for k in ("fresh_in", "cache_read", "thinking", "visible")},
                                chats=budget / typical if typical else None))
        return dict(name=name, count=st["calls"], windows=windows,
                    helpers=sum(bool(c.get("is_sub")) for c in group))

    result = []
    for key in ("gemini", "3p"):
        short, week = caps.get(key + "_5h", 0), caps.get(key + "_weekly", 0)
        group = [c for c in calls if c["pool"] == key]
        if not group or min(short, week) <= 0:
            continue
        budgets = (short, week)
        models = defaultdict(list)
        for c in group:
            models[c["model"]].append(c)
        rows = [capacity(batch, budgets, name) for name, batch in
                sorted(models.items(), key=lambda item: -len(item[1]))]
        item = dict(pool=key, label=_pool_label(key), budgets=budgets,
                    mix=capacity(group, budgets), models=[r for r in rows if r])
        priced = [c for c in group if c.get("known_price")]
        depth = context_depth_data(priced)
        if depth:
            item["context"] = [tier for tier in depth["tiers"] if tier["calls"]]
            item["unpriced"] = len(group) - len(priced)
        last = [c for c in recent if c["pool"] == key]
        before = [c for c in prior if c["pool"] == key]
        if last and all(c.get("known_price") and c.get("timed") for c in last):
            b = agg(last)
            if b["total_in"] and b["cost"] > 0:
                item["cache"] = cache_upside_data(recent, b, pool=key)
            if complete and min(len(before), len(last)) >= 10 and all(c.get("known_price") and c.get("timed") for c in before):
                a = agg(before)
                if min(a["cost"], b["cost"]) > 0:
                    item["efficiency"] = dict(
                        old=per(a, "cost"), new=per(b, "cost"),
                        old_hit=a["cache_hit_pct"], new_hit=b["cache_hit_pct"],
                        call_change=per(a, "cost") / per(b, "cost") - 1,
                    )
        result.append(item)
    return result


def _dated_followup(previous, current):
    return (previous is not None and previous["timed"] and current["timed"]
            and previous["ts"] < current["ts"])


def reuse_groups(calls):
    groups = defaultdict(list)
    last = {}
    for c in calls:
        if c["ctx_used"]:
            groups["Context ≥100k" if c["ctx_used"] >= 100000 else "Context below 100k"].append(c)
        prev = last.get(c["cid"])
        last[c["cid"]] = c
        if not _dated_followup(prev, c):
            continue
        minutes = (c["ts"] - prev["ts"]) / 60
        if (c["model"], c["slug"]) != (prev["model"], prev["slug"]):
            # Only same-pool switches can lose a reusable prompt cache.
            if prev.get("pool") == c.get("pool"):
                groups["After a model or effort switch"].append(c)
            continue
        groups["Unchanged model and effort"].append(c)
        for end, label in ((5, "Under 5 min"), (15, "5–15 min"), (30, "15–30 min"),
                           (60, "30–60 min"), (float("inf"), "60+ min")):
            if minutes < end:
                groups[label].append(c)
                break
    return groups


def cache_gap_stats(calls, agg, groups=None):
    """Structured cache reuse percentages across break-duration buckets."""
    groups = groups if groups is not None else reuse_groups(calls)
    specs = (
        ("Under 5 min", "<5m"),
        ("5–15 min", "5–15m"),
        ("15–30 min", "15–30m"),
        ("30–60 min", "30–60m"),
        ("60+ min", "60m+"),
    )
    buckets = []
    for name, short_lbl in specs:
        subset = groups[name]
        if subset:
            s = agg(subset)
            reused = sum(c["cache_read"] > 0 for c in subset)
            buckets.append(dict(
                name=name,
                short=short_lbl,
                calls=len(subset),
                hit_pct=max(0.0, min(100.0, s["cache_hit_pct"])),
                any_pct=reused / len(subset) * 100.0,
                fresh_per_call=per(s, "fresh_in"),
            ))
        else:
            buckets.append(dict(name=name, short=short_lbl, calls=0, hit_pct=0.0, any_pct=0.0, fresh_per_call=0.0))
    return buckets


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
    if stats["total_in"]:
        facts.insert(0, f'Overall input cache hit rate is {stats["cache_hit_pct"]:.1f}% '
                     f'({100.0 - stats["cache_hit_pct"]:.1f}% fresh input).')
    if len(same) >= 3 and len(switched) >= 3:
        facts.append(f'Staying on the same model reused {agg(same)["cache_hit_pct"]:.1f}% of input vs. '
                     f'{agg(switched)["cache_hit_pct"]:.1f}% after switching models or effort.')
    return detail, facts


def value_panel(days, stats, pace, caps, paid, fx, plan_cost=20.0, calls=None):
    lines = [f'Lifetime API value on this device · ${stats["cost"]:,.2f}']
    if paid and paid > 0:
        lines.append(f'At ₹{fx:g}/USD, lifetime API value is about ₹{stats["cost"]*fx:,.0f}.')
    if stats["total"] and stats["cost"]:
        output = stats["cost_thinking"]+stats["cost_visible"]
        lines.append(f'Output + thinking is just {stats["out"]/stats["total"]:.2%} of your tokens, but {output/stats["cost"]:.1%} of estimated cost.')
    overall_pct = stats.get("cache_hit_pct", 0.0) if stats.get("total_in") else None
    by_day_calls = defaultdict(list)
    for c in calls or ():
        if c.get("timed"):
            ds_key = datetime.fromtimestamp(c["ts"]).astimezone().strftime("%Y-%m-%d")
            by_day_calls[ds_key].append(c)
    ordered = sorted(days.items(), reverse=True)
    max_day = max((s["cost"] for _, s in ordered), default=0.0) or 1.0
    rows = []
    for ds, s in ordered:
        gc, pc, tot = s["gemini_cost"], s["3p_cost"], s["cost"]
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
        day_cmp = cache_vs_baseline(by_day_calls.get(ds, ()), overall_pct) if overall_pct is not None else None
        if day_cmp:
            diff_u = day_cmp["saved_usd"]
            if abs(diff_u) < 0.005:
                cache_tag = f'{day_cmp["hit_pct"]:.1f}% cache · on avg'
            elif diff_u > 0:
                cache_tag = f'{day_cmp["hit_pct"]:.1f}% cache · -${diff_u:,.2f} vs avg'
            else:
                cache_tag = f'{day_cmp["hit_pct"]:.1f}% cache · +${abs(diff_u):,.2f} vs avg'
        elif s["calls"] and overall_pct is not None and s.get("total_in"):
            cache_tag = f'{s["cache_hit_pct"]:.1f}% ({s["cache_hit_pct"] - overall_pct:+.1f} pts)'
        else:
            cache_tag = "—"
        rows.append(
            '<div class="ledger-row">'
            f'<div class="ledger-day"><strong>{escape(ds)}</strong><span>{s["calls"]:,.0f} calls</span></div>'
            f'<div class="ledger-mid"><div class="stack-bar">{bar_segs}</div>'
            f'<div class="ledger-split">{escape(split_txt)}</div></div>'
            f'<div class="ledger-amt"><strong>${tot:,.2f}</strong>'
            f'<span class="saved-tag">{escape(cache_tag)}</span></div>'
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
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
        patterns = old["patterns"]
        exact = old["exact"]
        if not isinstance(patterns, list) or not isinstance(exact, dict):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        return "Previous rate file unreadable."
    changes = defaultdict(float)
    for c in calls:
        key = (c["model"]+" "+c["slug"]).lower()
        before = next((r for pat, r, _ in patterns if match_model_pattern(pat, key)), None)
        if not before:
            entry = exact.get(c["slug"].lower())
            before = entry[0] if isinstance(entry, (list, tuple)) and entry else None
        if not before or not c["known_price"]:
            continue
        if list(c["rates"]) != before:
            changes[c["model"]] += c["cost"] - sum(t*r/1e6 for t, r in zip(
                (c["fresh_in"], c["cache_read"], c["out"]), before))
    if not changes:
        return "The reference rate file changed, but no matching retained calls changed price."
    return (f"Repricing the same retained calls changes the estimate by {sum(changes.values()):+.2f} USD "
            f"across {len(changes)} models.")


def _parse_iso_ts(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _fmt_hrs(hours):
    if hours is None:
        return "—"
    mins = max(0, int(round(hours * 60)))
    days, rem_m = divmod(mins, 1440)
    hrs, m = divmod(rem_m, 60)
    if days >= 2:
        return f"{days}d {hrs}h" if hrs else f"{days}d"
    if days == 1:
        return f"1d {hrs}h" if hrs else "1d"
    if hrs > 0:
        return f"{hrs}h {m}m" if m else f"{hrs}h"
    return f"{m}m"


def quota_forecast(live_quota, caps, now_ts):
    """Estimate safe daily budgets until reset and exhaustion risk from live quota readings."""
    if not live_quota or not live_quota.get("ok"):
        return dict(ok=False, pools=[], headline=None)
    pools_out = []
    for p in live_quota.get("pools") or ():
        pool_key = p.get("pool")
        if not pool_key:
            lname = (p.get("name") or "").lower()
            if "gemini" in lname:
                pool_key = "gemini"
            elif "claude" in lname or "gpt" in lname or "3p" in lname:
                pool_key = "3p"
            else:
                pool_key = ""
        cap_5h = float(caps.get(pool_key + "_5h", 0.0)) if pool_key else 0.0
        cap_wk = float(caps.get(pool_key + "_weekly", 0.0)) if pool_key else 0.0
        rem_5h = None if p.get("rem_5h") is None else max(0.0, min(1.0, float(p["rem_5h"])))
        rem_wk = None if p.get("rem_weekly") is None else max(0.0, min(1.0, float(p["rem_weekly"])))
        rst_5h_ts = _parse_iso_ts(p.get("reset_5h_iso", ""))
        rst_wk_ts = _parse_iso_ts(p.get("reset_weekly_iso", ""))
        hrs_5h = max(0.0, (rst_5h_ts - now_ts) / 3600.0) if rst_5h_ts else None
        hrs_wk = max(0.0, (rst_wk_ts - now_ts) / 3600.0) if rst_wk_ts else None
        rem_5h_usd = (rem_5h * cap_5h) if (rem_5h is not None and cap_5h > 0) else None
        rem_wk_usd = (rem_wk * cap_wk) if (rem_wk is not None and cap_wk > 0) else None
        base_daily = (cap_wk / 7.0) if cap_wk > 0 else None

        is_wk_idle = rem_wk is not None and rem_wk >= 0.9999 and rst_wk_ts is None
        safe_mode = "unknown"
        safe_daily_usd = None
        safe_label = "Reset time unavailable"
        if rem_wk is None or cap_wk <= 0:
            safe_mode = "unpriced"
            safe_label = "No dollar reference for this pool"
        elif is_wk_idle:
            safe_mode = "idle"
            safe_daily_usd = base_daily
            safe_label = f"Full · idle (~${base_daily:.2f}/d normal pace)"
        elif rem_wk <= 0.001:
            safe_mode = "empty"
            safe_daily_usd = 0.0
            safe_label = f"Exhausted · resets in {_fmt_hrs(hrs_wk)}" if hrs_wk is not None else "Exhausted · waiting for reset"
        elif hrs_wk is None:
            safe_mode = "unknown"
            safe_label = f"~${rem_wk_usd:.2f} est. left (reset time unavailable)"
        elif hrs_wk == 0.0:
            safe_mode = "imminent"
            safe_daily_usd = rem_wk_usd
            safe_label = f"Reset passed — refreshing soon (~${rem_wk_usd:.2f} left)"
        elif hrs_wk < 1.0:
            safe_mode = "imminent"
            safe_daily_usd = rem_wk_usd
            safe_label = f"Resets shortly ({_fmt_hrs(hrs_wk)}) · ~${rem_wk_usd:.2f} left"
        elif hrs_wk < 24.0:
            safe_mode = "under_24h"
            safe_daily_usd = rem_wk_usd
            safe_label = f"~${rem_wk_usd:.2f} left for the next {_fmt_hrs(hrs_wk)}"
        else:
            days_left = hrs_wk / 24.0
            safe_daily_usd = rem_wk_usd / days_left
            safe_mode = "daily"
            safe_label = f"~${safe_daily_usd:.2f}/day for {_fmt_hrs(hrs_wk)}"

        # Weekly exhaustion forecast (strictly from observed live window drain when >=12h elapsed & >=5% used)
        wk_status = "unknown"
        wk_note = ""
        wk_burn_pct_day = None
        wk_burn_usd_day = None
        wk_hrs_to_empty = None
        if rem_wk is not None:
            if is_wk_idle:
                wk_status = "idle"
                wk_note = "Full · idle — no active weekly drain."
            elif rem_wk <= 0.001:
                wk_status = "exhausted"
                wk_note = f"Weekly quota reached 0% — resets in {_fmt_hrs(hrs_wk)}." if hrs_wk is not None else "Weekly quota reached 0%."
            elif hrs_wk is not None:
                if hrs_wk <= 0.0:
                    wk_status = "unknown"
                    wk_note = "Weekly reset time passed — refresh after the window rolls over."
                else:
                    elapsed_days = max(0.0, 7.0 - hrs_wk / 24.0)
                    used_frac = 1.0 - rem_wk
                    if elapsed_days >= 0.5 and used_frac >= 0.05:
                        wk_burn_pct_day = (used_frac / elapsed_days) * 100.0
                        wk_burn_usd_day = (used_frac / elapsed_days) * cap_wk if cap_wk > 0 else None
                        wk_hrs_to_empty = (rem_wk / (used_frac / elapsed_days)) * 24.0
                        usd_bit = f" · ~${wk_burn_usd_day:.0f}/d" if wk_burn_usd_day is not None else ""
                        if wk_hrs_to_empty < hrs_wk - 0.5:
                            wk_status = "at_risk"
                            shortfall = hrs_wk - wk_hrs_to_empty
                            wk_note = (
                                f"Est. at this week’s pace ({wk_burn_pct_day:.1f}%/d{usd_bit}): "
                                f"would hit 0% in ~{_fmt_hrs(wk_hrs_to_empty)} (~{_fmt_hrs(shortfall)} before reset)."
                            )
                        else:
                            wk_status = "on_track"
                            wk_note = (
                                f"Est. at this week’s pace ({wk_burn_pct_day:.1f}%/d{usd_bit}): "
                                "on track to last through reset."
                            )
                    else:
                        wk_status = "early"
                        wk_note = "Too early in this weekly window to forecast exhaustion reliably."

        # 5-hour session forecast (only when >=30 min elapsed & >=10% used)
        s5_status = "unknown"
        s5_note = ""
        s5_hrs_to_empty = None
        if rem_5h is not None:
            is_5h_idle = rem_5h >= 0.9999 and rst_5h_ts is None
            if is_5h_idle:
                s5_status = "idle"
            elif rem_5h <= 0.001:
                s5_status = "exhausted"
                s5_note = f"5-hour quota reached 0% — resets in {_fmt_hrs(hrs_5h)}." if hrs_5h is not None else "5-hour quota reached 0%."
            elif hrs_5h is not None:
                if hrs_5h <= 0.0:
                    s5_status = "unknown"
                else:
                    elapsed_5h = max(0.0, 5.0 - hrs_5h)
                    used_5h = 1.0 - rem_5h
                    if elapsed_5h >= 0.5 and used_5h >= 0.10:
                        s5_hrs_to_empty = rem_5h / (used_5h / elapsed_5h)
                        if s5_hrs_to_empty < hrs_5h - 0.15:
                            s5_status = "at_risk"
                            s5_note = f"Current 5h burst pace would run out in ~{_fmt_hrs(s5_hrs_to_empty)} (reset in {_fmt_hrs(hrs_5h)})."
                        else:
                            s5_status = "on_track"
                    else:
                        s5_status = "early"

        pools_out.append(dict(
            pool=pool_key,
            name=p.get("name", pool_key),
            cap_5h=cap_5h,
            cap_wk=cap_wk,
            rem_5h=rem_5h,
            rem_wk=rem_wk,
            rem_5h_usd=rem_5h_usd,
            rem_wk_usd=rem_wk_usd,
            reset_5h=p.get("reset_5h", "—"),
            reset_weekly=p.get("reset_weekly", "—"),
            hrs_5h=hrs_5h,
            hrs_wk=hrs_wk,
            base_daily_usd=base_daily,
            safe_mode=safe_mode,
            safe_daily_usd=safe_daily_usd,
            safe_label=safe_label,
            wk_status=wk_status,
            wk_note=wk_note,
            wk_burn_pct_day=wk_burn_pct_day,
            wk_burn_usd_day=wk_burn_usd_day,
            wk_hrs_to_empty=wk_hrs_to_empty,
            s5_status=s5_status,
            s5_note=s5_note,
            s5_hrs_to_empty=s5_hrs_to_empty,
        ))

    # Pick the most constrained priced pool for the top KPI tile
    priced = [x for x in pools_out if x["cap_wk"] > 0 and x["rem_wk"] is not None]
    headline = None
    if priced:
        active_priced = [x for x in priced if x["safe_mode"] != "idle"]
        headline = min(active_priced or priced, key=lambda x: (x["rem_wk"], -x["cap_wk"]))
    return dict(ok=True, pools=pools_out, headline=headline)


def spending_spikes(days, calls, daily_budget=None, today_excluded=False):
    """Detect unusual high-spend days using robust median + IQR and explain what drove each spike."""
    ordered = sorted(days.items())
    if not ordered:
        return dict(ready=False, active_days=0, median=0.0, threshold=None, spike_days=set(), spikes=[])
    base_entries = ordered[:-1] if (today_excluded and len(ordered) > 1) else ordered
    active_base = [(d, s) for d, s in base_entries if s.get("calls", 0) > 0]
    if len(active_base) < 5:
        med = statistics.median([s["cost"] for _, s in active_base]) if active_base else 0.0
        return dict(ready=False, active_days=len(active_base), median=med, threshold=None, spike_days=set(), spikes=[])

    costs = sorted(s["cost"] for _, s in active_base)
    med = statistics.median(costs)
    q1 = _pct(costs, 0.25)
    q3 = _pct(costs, 0.75)
    iqr = max(0.0, q3 - q1)
    threshold = max(med * 2.0, q3 + 0.5 * iqr, 5.0)
    med_calls = statistics.median(s["calls"] for _, s in active_base) or 1.0

    # Group calls by local day only for days that cross the threshold
    flagged_days = {d for d, s in ordered if s.get("cost", 0.0) >= threshold}
    calls_by_day = defaultdict(list)
    if flagged_days:
        for c in calls:
            if c.get("timed") and c.get("ts"):
                ts = c["ts"] / 1000.0 if c["ts"] > 1e12 else float(c["ts"])
                day_k = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone().strftime("%Y-%m-%d")
                if day_k in flagged_days:
                    calls_by_day[day_k].append(c)

    spikes = []
    for day_k, s in reversed(ordered):
        cost = s.get("cost", 0.0)
        if cost < threshold:
            continue
        mult = cost / med if med > 0 else 0.0
        day_calls = calls_by_day.get(day_k, [])
        by_m = defaultdict(float)
        by_chat = defaultdict(float)
        for c in day_calls:
            by_m[c["model"]] += c["cost"]
            if not c.get("is_sub") and c.get("cid"):
                by_chat[c["cid"]] += c["cost"]
        reasons = []
        if med_calls > 0 and s["calls"] >= med_calls * 1.4:
            reasons.append(f'{s["calls"]:,} calls ({s["calls"]/med_calls:.1f}× typical)')
        else:
            reasons.append(f'{s["calls"]:,} calls (heavier turns)')
        if by_m and cost > 0:
            top_m, top_mc = max(by_m.items(), key=lambda kv: kv[1])
            share = top_mc / cost * 100.0
            if share >= 40.0:
                reasons.append(f'{top_m} drove {share:.0f}%')
        if by_chat and cost > 0:
            top_cc = max(by_chat.values())
            c_share = top_cc / cost * 100.0
            if c_share >= 35.0:
                reasons.append(f'1 chat accounted for ${top_cc:.2f} ({c_share:.0f}%)')
        if daily_budget and daily_budget > 0 and cost > daily_budget:
            reasons.append(f'{cost/daily_budget:.1f}× daily ref budget')
        spikes.append(dict(
            day=day_k,
            cost=cost,
            calls=s["calls"],
            cache_hit_pct=s.get("cache_hit_pct", 0.0),
            mult=mult,
            reason=" · ".join(reasons),
        ))
    return dict(
        ready=True,
        active_days=len(active_base),
        median=med,
        threshold=threshold,
        spike_days=flagged_days,
        spikes=spikes,
    )


def weekly_explanations(prior, recent, complete, agg, caps, *, explain_cost=True):
    """Plain-English explanation of what changed week over week, why, and what it means for quota."""
    if not complete:
        return dict(complete=False, headline="Waiting for a current reset and a previous weekly cycle with dated records.", pools=[])
    tot_a, tot_b = agg(prior), agg(recent)
    if not tot_a["calls"] and not tot_b["calls"]:
        return dict(complete=True, headline="No recorded calls in the matched periods.", pools=[])

    pools = []
    for pool, label in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
        gp = [c for c in prior if c["pool"] == pool]
        gr = [c for c in recent if c["pool"] == pool]
        a, b = agg(gp), agg(gr)
        if not a["calls"] and not b["calls"]:
            continue
        cap_wk = caps.get(pool + "_weekly", 0.0)
        priced = (a["unpriced"] == 0 and b["unpriced"] == 0)
        cap_pct = (b["cost"] / cap_wk * 100.0) if (cap_wk > 0 and priced) else 0.0
        why_parts = []
        if not priced:
            if a["calls"] and b["calls"]:
                call_pct = (b["calls"] / a["calls"] - 1.0) * 100.0
                if abs(call_pct) >= 5:
                    why_parts.append(f'{"more" if call_pct > 0 else "fewer"} calls ({call_pct:+.0f}%)')
                cd = b["cache_hit_pct"] - a["cache_hit_pct"]
                if cd >= 1.5:
                    why_parts.append(f'caching improved ({a["cache_hit_pct"]:.1f}% → {b["cache_hit_pct"]:.1f}%)')
                elif cd <= -1.5:
                    why_parts.append(f'cache hit fell ({a["cache_hit_pct"]:.1f}% → {b["cache_hit_pct"]:.1f}%)')
            why_parts.append("unpriced model calls excluded from dollar comparison")
            sentence = (f'{label} calls moved from {a["calls"]:,} to {b["calls"]:,} '
                        '(dollar comparison paused while unpriced models are present).')
        elif a["calls"] and b["calls"]:
            d_list = drivers(a, b)
            vol_usd = dict(d_list).get("call volume", 0.0)
            per_call_usd = (b["cost"] - a["cost"]) - vol_usd
            call_pct = (b["calls"] / a["calls"] - 1.0) * 100.0
            avg_a, avg_b = per(a, "cost"), per(b, "cost")
            avg_pct = (avg_b / avg_a - 1.0) * 100.0 if avg_a else 0.0
            if abs(call_pct) >= 5:
                v_sign = "+" if vol_usd >= 0 else "-"
                why_parts.append(f'{"more" if call_pct > 0 else "fewer"} calls ({call_pct:+.0f}%, {v_sign}${abs(vol_usd):.2f})')
            if abs(avg_pct) >= 5:
                p_sign = "+" if per_call_usd >= 0 else "-"
                why_parts.append(f'{"heavier" if avg_pct > 0 else "lighter"} turns ({avg_pct:+.0f}% avg/call, {p_sign}${abs(per_call_usd):.2f})')
            cd = b["cache_hit_pct"] - a["cache_hit_pct"]
            if cd >= 1.5:
                why_parts.append(f'caching improved ({a["cache_hit_pct"]:.1f}% → {b["cache_hit_pct"]:.1f}%)')
            elif cd <= -1.5:
                why_parts.append(f'cache hit fell ({a["cache_hit_pct"]:.1f}% → {b["cache_hit_pct"]:.1f}%)')

            # Biggest model spend swing within this pool
            m_old = defaultdict(float)
            m_new = defaultdict(float)
            for c in gp:
                m_old[c["model"]] += c["cost"]
            for c in gr:
                m_new[c["model"]] += c["cost"]
            all_m = set(m_old) | set(m_new)
            if all_m:
                top_m = max(all_m, key=lambda m: abs(m_new[m] - m_old[m]))
                m_delta = m_new[top_m] - m_old[top_m]
                if abs(m_delta) >= max(0.50, 0.25 * abs(b["cost"] - a["cost"])):
                    why_parts.append(f'{top_m} moved ${m_old[top_m]:.2f} → ${m_new[top_m]:.2f}')

            sentence = _describe_shift(a, b, label)
        else:
            sentence = f'{label} went from ${a["cost"]:.2f} to ${b["cost"]:.2f} (one week had no calls).'

        if cap_wk > 0 and priced:
            if cap_pct > 100.0:
                meaning = f'Local API value so far (${b["cost"]:.2f}) exceeded the ${cap_wk:g}/wk reference ({cap_pct:.0f}%).'
            elif cap_pct >= 80.0:
                meaning = f'Local API value so far equals {cap_pct:.0f}% of the ${cap_wk:g}/wk reference — running near weekly capacity.'
            else:
                meaning = f'Local API value so far equals {cap_pct:.0f}% of the ${cap_wk:g}/wk reference.'
        else:
            meaning = ""
        pools.append(dict(
            pool=pool,
            label=label,
            prior=a,
            recent=b,
            priced=priced,
            sentence=sentence,
            bridge=weekly_cost_bridge(gp, gr, agg) if (explain_cost and priced) else None,
            why=why_parts,
            meaning=meaning,
            cap_pct=cap_pct,
        ))

    if tot_a["unpriced"] or tot_b["unpriced"]:
        headline = f'Matched pools moved from {tot_a["calls"]:,} to {tot_b["calls"]:,} calls (unpriced models paused dollar comparison).'
    elif tot_a["cost"] > 0:
        tot_chg = (tot_b["cost"] / tot_a["cost"] - 1.0) * 100.0
        if abs(tot_chg) < 5:
            headline = f'API value across matched pools stayed steady (${tot_a["cost"]:.2f} → ${tot_b["cost"]:.2f}).'
        elif tot_chg > 0:
            headline = f'API value across matched pools rose {tot_chg:+.0f}% (${tot_a["cost"]:.2f} → ${tot_b["cost"]:.2f}).'
        else:
            headline = f'API value across matched pools fell {tot_chg:+.0f}% (${tot_a["cost"]:.2f} → ${tot_b["cost"]:.2f}).'
    else:
        headline = f'Matched pools totaled ${tot_b["cost"]:.2f} (no earlier calls).'
    return dict(complete=True, headline=headline, total_prior=tot_a, total_recent=tot_b, pools=pools)


def model_tradeoffs(calls, by_model, recent, caps, now):
    """Evidence-based, model-neutral comparison of the user's top model vs lighter models they already use."""
    if not by_model or not calls:
        return dict(ready=False, reason="Not enough model history yet to compare switching trade-offs.")
    # Determine dominant pool from recent calls (falling back to lifetime if recent has no priced calls)
    pool_spend = defaultdict(float)
    for source in (recent, calls) if recent else (calls,):
        for c in source:
            if c.get("known_price") and c.get("pool") in ("gemini", "3p"):
                pool_spend[c["pool"]] += c["cost"]
        if pool_spend:
            break
    if not pool_spend:
        return dict(ready=False, reason="Need priced model calls before comparing quota trade-offs.")
    dom_pool = max(pool_spend, key=pool_spend.get)
    pool_models = [(m, s) for m, s in by_model if s.get("pool") == dom_pool and s.get("known_price") and s.get("calls", 0) > 0]
    if not pool_models:
        return dict(ready=False, reason="No priced models available in your active pool.")

    # Pick top spend model in the dominant pool as anchor (need >=20 calls)
    anchor_name, anchor_s = max(pool_models, key=lambda kv: (kv[1]["cost"], kv[1]["calls"]))
    if anchor_s["calls"] < 20 or anchor_s["cost"] <= 0:
        return dict(ready=False, reason=f"Need at least 20 calls on {anchor_name} before comparing switching trade-offs.")
    anchor_avg = anchor_s["cost"] / anchor_s["calls"]

    # Gather median speed, wait, and public list rates per model directly from calls
    m_speed = defaultdict(list)
    m_wait = defaultdict(list)
    m_rates = {}
    recent_anchor_calls = 0
    for c in calls:
        mn = c["model"]
        if c.get("rates"):
            m_rates[mn] = c["rates"]
        if _has_wait(c):
            m_wait[mn].append(c["ttft_s"])
        if _has_speed(c):
            m_speed[mn].append(c["out"] / c["gen_s"])
    for c in (recent or ()):
        if c["model"] == anchor_name:
            recent_anchor_calls += 1

    anchor_rates = m_rates.get(anchor_name, (0, 0, 0))
    anchor_tps = statistics.median(m_speed[anchor_name]) if len(m_speed[anchor_name]) >= 10 else None
    anchor_ttft = statistics.median(m_wait[anchor_name]) if len(m_wait[anchor_name]) >= 10 else None
    cap_wk = float(caps.get(dom_pool + "_weekly", 0.0))

    alts = []
    for name, s in pool_models:
        if name == anchor_name or s["calls"] < 10 or s["cost"] <= 0:
            continue
        alt_avg = s["cost"] / s["calls"]
        if alt_avg > anchor_avg * 0.80:
            continue
        pct_cheaper = (1.0 - alt_avg / anchor_avg) * 100.0
        alt_rates = m_rates.get(name, (0, 0, 0))
        list_ratio = (alt_rates[2] / anchor_rates[2]) if anchor_rates[2] > 0 else None
        alt_tps = statistics.median(m_speed[name]) if len(m_speed[name]) >= 10 else None
        alt_ttft = statistics.median(m_wait[name]) if len(m_wait[name]) >= 10 else None

        est_wk_save = None
        est_wk_cap_pct = None
        shift_calls = 0
        if recent_anchor_calls >= 20 and cap_wk > 0:
            shift_calls = max(1, round(recent_anchor_calls * 0.25))
            est_wk_save = shift_calls * (anchor_avg - alt_avg)
            est_wk_cap_pct = est_wk_save / cap_wk * 100.0

        alts.append(dict(
            model=name,
            calls=s["calls"],
            avg_cost=alt_avg,
            pct_cheaper=pct_cheaper,
            rates=alt_rates,
            list_ratio=list_ratio,
            med_tps=alt_tps,
            med_ttft=alt_ttft,
            tps_ratio=(alt_tps / anchor_tps) if (alt_tps and anchor_tps) else None,
            ttft_delta=(alt_ttft - anchor_ttft) if (alt_ttft is not None and anchor_ttft is not None) else None,
            shift_calls=shift_calls,
            est_wk_save=est_wk_save,
            est_wk_cap_pct=est_wk_cap_pct,
        ))

    if not alts:
        return dict(
            ready=False,
            anchor=anchor_name,
            pool_label=_pool_label(dom_pool),
            reason=f"No lighter models with ≥10 calls in {_pool_label(dom_pool)} to compare against {anchor_name}.",
        )
    alts.sort(key=lambda a: (-a["calls"], -a["pct_cheaper"]))
    return dict(
        ready=True,
        pool=dom_pool,
        pool_label=_pool_label(dom_pool),
        anchor=anchor_name,
        anchor_calls=anchor_s["calls"],
        anchor_avg=anchor_avg,
        anchor_rates=anchor_rates,
        anchor_tps=anchor_tps,
        anchor_ttft=anchor_ttft,
        recent_anchor_calls=recent_anchor_calls,
        cap_wk=cap_wk,
        alternatives=alts[:3],
    )


def switch_impact_stats(calls, agg, groups=None):
    """Measure observed mid-chat model/effort switching impact on cache hit rate and cold-start cost."""
    groups = groups if groups is not None else reuse_groups(calls)
    same = groups["Unchanged model and effort"]
    switched = groups["After a model or effort switch"]
    s_same = agg(same)
    s_sw = agg(switched)

    # Use exactly the dated follow-ups counted by reuse_groups for the overlap bound.
    last = {}
    est_extra_usd = 0.0
    extra_tokens = 0
    for c in calls:
        prev = last.get(c["cid"])
        last[c["cid"]] = c
        if (
            _dated_followup(prev, c)
            and prev.get("pool") == c.get("pool")
            and (c["model"], c["slug"]) != (prev["model"], prev["slug"])
        ):
            cand = min(c["fresh_in"], max(0, prev["fresh_in"] + prev["cache_read"] - c["cache_read"]))
            extra_tokens += cand
            if c.get("known_price") and c.get("rates"):
                est_extra_usd += cand * max(0.0, c["rates"][0] - c["rates"][1]) / 1e6

    same_n = len(same)
    sw_n = len(switched)
    ready = same_n >= 5 and sw_n >= 3
    same_hit = s_same["cache_hit_pct"] if same_n else 0.0
    sw_hit = s_sw["cache_hit_pct"] if sw_n else 0.0
    return dict(
        ready=ready,
        same_count=same_n,
        same_hit_pct=same_hit,
        same_fresh_per_call=per(s_same, "fresh_in") if same_n else 0.0,
        switch_count=sw_n,
        switch_hit_pct=sw_hit,
        switch_fresh_per_call=per(s_sw, "fresh_in") if sw_n else 0.0,
        switch_cost=s_sw["cost"],
        hit_drop_pts=same_hit - sw_hit,
        est_extra_tokens=extra_tokens,
        est_extra_usd=est_extra_usd,
    )


def overview_brief(forecast, week_explain, spikes, switch_impact, tradeoffs, stability, by_model, stats):
    """Build a crisp 2–3 bullet plain-English summary and 1–2 concrete next steps for Overview."""
    bullets = []
    actions = []

    # 1. Quota & pacing situation
    if forecast and forecast.get("ok") and forecast.get("pools"):
        at_risk = [p for p in forecast["pools"] if p["wk_status"] in ("at_risk", "exhausted")]
        s5_risk = [p for p in forecast["pools"] if p["s5_status"] in ("at_risk", "exhausted")]
        if at_risk:
            p = min(at_risk, key=lambda x: x["rem_wk"] if x["rem_wk"] is not None else 1.0)
            if p["wk_status"] == "exhausted":
                bullets.append(("Quota", f'{p["name"]} weekly quota is exhausted (resets {p["reset_weekly"]}).'))
                actions.append(f'Wait for the {p["name"]} weekly reset ({p["reset_weekly"]}) or use another available pool.')
            else:
                usd_part = f' (~${p["rem_wk_usd"]:.0f} est.)' if p.get("rem_wk_usd") is not None else ''
                bullets.append(("Quota", f'{p["name"]} has {p["rem_wk"]*100:.1f}% weekly left{usd_part} and would run out before reset at this week’s pace.'))
                if p["safe_mode"] == "daily" and p["safe_daily_usd"] is not None:
                    actions.append(f'Keep {p["name"]} under ~${p["safe_daily_usd"]:.2f}/day until reset ({p["reset_weekly"]}).')
                elif p["safe_mode"] == "under_24h" and p["rem_wk_usd"] is not None:
                    actions.append(f'Keep {p["name"]} under ~${p["rem_wk_usd"]:.2f} total until reset ({p["reset_weekly"]}).')
        elif s5_risk:
            p = s5_risk[0]
            bullets.append(("Quota", f'{p["name"]} 5-hour quota is draining fast ({p["rem_5h"]*100:.1f}% left; {p["s5_note"]}).'))
            actions.append(f'Ease off heavy turns until the {p["name"]} 5h window resets ({p["reset_5h"]}).')
        else:
            hl = forecast.get("headline")
            if hl and hl["safe_mode"] == "idle":
                bullets.append(("Quota", f'{hl["name"]} weekly quota is full.'))
            elif hl and hl["rem_wk"] is not None:
                bullets.append(("Quota", f'{hl["name"]} has {hl["rem_wk"]*100:.1f}% weekly left — {hl["safe_label"]}.'))
    else:
        bullets.append(("Quota", "Live quota was unavailable during this refresh."))

    # 2. Usage change & spikes
    if week_explain and week_explain.get("complete") and week_explain.get("pools"):
        top_pool = max(week_explain["pools"], key=lambda x: x["recent"]["cost"])
        bullets.append(("Usage", "Weekly quota vs. the previous recorded cycle at the same point · " + top_pool["sentence"]))
    elif stats and stats.get("calls"):
        bullets.append(("Usage", f'Recorded {stats["calls"]:,} calls totaling ${stats["cost"]:,.2f} API-equivalent value ({stats["cache_hit_pct"]:.1f}% cached).'))
    else:
        bullets.append(("Usage", "No local calls recorded yet — run a few chats in Antigravity CLI and refresh."))

    # 3. Top cost driver or efficiency insight
    if by_model and stats and stats.get("cost", 0) > 0:
        top_m, top_ms = by_model[0]
        share = top_ms["cost"] / stats["cost"] * 100.0
        extra_bit = ""
        if switch_impact and switch_impact.get("ready") and switch_impact["hit_drop_pts"] >= 20:
            extra_bit = (f' Cache hits averaged {switch_impact["same_hit_pct"]:.0f}% on unchanged follow-ups '
                         f'and {switch_impact["switch_hit_pct"]:.0f}% after switches.')
        bullets.append(("Models & Cache", f'{top_m} accounts for {share:.0f}% of lifetime API value (${top_ms["cost"]:.2f}).{extra_bit}'))

    # Secondary actionable next steps (strictly evidence-based, max 2 total)
    if len(actions) < 2 and tradeoffs and tradeoffs.get("ready") and tradeoffs.get("alternatives"):
        alt = tradeoffs["alternatives"][0]
        if alt.get("est_wk_save") and alt["est_wk_save"] >= 2.0:
            actions.append(
                f'To stretch {tradeoffs["pool_label"]} quota, start routine chats on {alt["model"]} '
                f'(shifting 25% of {tradeoffs["anchor"]} calls saves ~${alt["est_wk_save"]:.0f} this cycle so far, est.).'
            )
    if len(actions) < 2 and switch_impact and switch_impact.get("ready") and switch_impact["est_extra_usd"] >= 1.0 and switch_impact["hit_drop_pts"] >= 20:
        actions.append("Pick your model at the start of a chat instead of switching mid-conversation to keep prompt caching warm.")
    if stability:
        shifted = [s for s in stability if s["level"] == "warn"]
        if shifted:
            actions.insert(0, f'Review Changes: {shifted[0]["label"]} showed a repeated shift across {shifted[0]["streak"][1]} checks.')
    if not actions:
        if not forecast or not forecast.get("ok"):
            actions.append("Refresh when connected to check remaining quota and reset times.")
        elif not stats or not stats.get("calls"):
            actions.append("Refresh after a few chats to see usage and caching patterns.")
        else:
            actions.append("Check the live meters before a long session. See Changes for allowance changes.")
    return dict(bullets=bullets[:3], actions=actions[:2])


QUOTA_LENGTHS = {"5h": 18000, "weekly": WEEK}


def quota_windows(now, live, history):
    """Match each live reset with earlier, non-overlapping observations for its pool."""
    readings = {p["pool"]: p for p in live["pools"]} if live and live.get("ok") else {}
    observed = defaultdict(set)
    for row in history:
        stamp = _parse_iso_ts(row.get("timestamp_local"))
        if stamp is None or stamp > now or row.get("quality") == "partial":
            continue
        for key in ("gemini", "3p"):
            for kind, duration in QUOTA_LENGTHS.items():
                end = _parse_iso_ts(row.get(f"{key}_{kind}_reset"))
                if end and end - duration <= stamp < end <= now:
                    observed[key, kind].add(end)

    windows = {}
    for key in ("gemini", "3p"):
        reading = readings.get(key, {})
        for kind, duration in QUOTA_LENGTHS.items():
            raw = reading.get(f"reset_{kind}_iso")
            end = _parse_iso_ts(raw)
            rem = reading.get("rem_" + kind)
            active = rem is not None and end is not None and end - duration <= now < end
            ends = sorted(e for e in observed[key, kind] if not active or e <= end - duration)
            window = windows[key, kind] = dict(left=rem, idle=rem == 1 and not raw, ends=ends)
            if active:
                window.update(start=end-duration, end=end)
                if ends:
                    window.update(old_start=ends[-1]-duration, old_stop=ends[-1]-(end-now))
    return windows


def usage_periods(calls, now, live, history, agg, caps, history_ok=True, include_peaks=True):
    """Use local midnight for Day and reset-derived, per-pool intervals for quotas."""
    midnight = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    timed = [c for c in calls if c.get("timed") and c["ts"] <= now]
    earliest_ts = min((c["ts"] for c in timed), default=None)
    periods = dict(day=agg([c for c in timed if c["ts"] >= midnight]), lifetime=agg(calls),
                   excluded=len(calls)-len(timed), history_ok=history_ok, pools=[])
    windows = quota_windows(now, live, history)
    prior, matched, current, peaks = [], [], [], []
    short_ends = {}
    for key in ("gemini", "3p"):
        group = sorted((c for c in timed if c["pool"] == key), key=lambda c: c["ts"])
        times = [c["ts"] for c in group]
        pool = dict(key=key, name=_pool_label(key))
        periods["pools"].append(pool)
        for kind, duration in QUOTA_LENGTHS.items():
            window = pool[kind] = windows[key, kind]
            ends = window.pop("ends")
            if kind == "5h":
                short_ends[key] = ends + ([window["end"]] if "end" in window else [])
            cap = caps.get(key + "_" + kind, 0)
            if include_peaks and ends and cap > 0 and history_ok:
                best = 0
                for stop in ends:
                    batch = group[bisect_left(times, stop-duration):bisect_left(times, stop)]
                    value = sum(c["cost"] for c in batch)
                    if value > best and all(c.get("known_price") for c in batch):
                        best, best_end = value, stop
                if best:
                    peaks.append(dict(name=pool["name"], period="5 hours" if kind == "5h" else "Weekly",
                                      cost=best, cap=cap, end=datetime.fromtimestamp(best_end).strftime("%d %b %Y %H:%M")))
            if "start" not in window:
                continue
            batch = group[bisect_left(times, window["start"]):]
            window.update(stats=agg(batch), priced=all(c.get("known_price") for c in batch))
            if kind == "weekly":
                current.extend(batch)
            if not history_ok or "old_start" not in window or earliest_ts is None or earliest_ts > window["old_start"]:
                continue
            before = group[bisect_left(times, window["old_start"]):bisect_right(times, window["old_stop"])]
            window["previous"] = agg(before)
            if kind == "weekly":
                prior.extend(before)
                matched.extend(batch)
    return periods, prior, matched, current, peaks, short_ends


def quota_model_fit(by_model, periods, caps):
    """Price the calls so far in each independent quota using a model's average."""
    pools = {p["key"]: p for p in periods["pools"]}
    entries = {}
    for name, stats in by_model:
        key = stats["pool"]
        if key not in pools or not stats["known_price"] or stats["calls"] < 10:
            continue
        shares = []
        for kind in ("5h", "weekly"):
            cap = caps.get(key + "_" + kind, 0)
            usage = pools[key][kind].get("stats")
            shares.append(usage["calls"] * per(stats, "cost") / cap if usage and cap else None)
        short, week = shares
        if not any(shares):
            continue
        peak = max(short or 0, week or 0)
        verdict = "Over reference" if peak > 1 else "Near reference" if peak >= .85 else "Within reference"
        entries[name] = dict(model=name, calls=stats["calls"], peak_5h=short, last_wk=week, verdict=verdict)
    top = [e for e in entries.values() if None not in (e["peak_5h"], e["last_wk"])]
    return dict(by_name=entries, top=sorted(top, key=lambda e: -e["calls"])[:3])


def chat_quota_peak(group, ends):
    totals = defaultdict(float)
    for c in group:
        idx = bisect_right(ends, c["ts"])
        if idx < len(ends) and ends[idx] - 18000 <= c["ts"]:
            totals[idx] += c["cost"]
    return max(totals.values(), default=0)


def analyze(calls, days, by_model, now, agg, caps, pace, paid, fx, step_stats=None, plan_cost=20.0,
            live_quota=None, today_excluded=False, daily_budget=None, stability=None, history_ok=True, history=(),
            include_unused=True):
    stats = agg(calls)
    periods, prior, matched, recent, peaks, short_ends = usage_periods(
        calls, now, live_quota, history, agg, caps, history_ok, include_peaks=include_unused)
    complete = bool(prior or matched)
    week_viz = weekly_summary(calls, now, agg, prior=prior, recent=matched, complete=complete)
    week_explain = weekly_explanations(prior, matched, complete, agg, caps)
    summary = ["Weekly quota at the same point · " + p["sentence"] for p in week_explain["pools"]]
    overview = None
    if include_unused:
        fit = []
        for pool in periods["pools"]:
            short, weekly = pool["5h"], pool["weekly"]
            key = pool["key"]
            if (short.get("priced") and weekly.get("priced")
                    and min(caps[key+"_5h"], caps[key+"_weekly"]) > 0):
                fit.append(dict(name=pool["name"], burst=short["stats"]["cost"], cost=weekly["stats"]["cost"],
                                short=caps[key+"_5h"], weekly=caps[key+"_weekly"]))
        overview = dict(today=periods["day"], history_ok=history_ok, pools=fit, full_week=bool(fit))
    overall_hit_pct = stats["cache_hit_pct"] if stats.get("total_in") else None
    midnight = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    today_calls = [c for c in calls if c.get("timed") and midnight <= c["ts"] <= now]
    cache_vs_overall = dict(
        overall_pct=overall_hit_pct,
        today=cache_vs_baseline(today_calls, overall_hit_pct),
        week=cache_vs_baseline(recent, overall_hit_pct),
    )
    spikes = spending_spikes(days, calls, daily_budget=daily_budget, today_excluded=today_excluded)
    cache_upside = cache_upside_data(calls, stats)
    groups = reuse_groups(calls)
    cache_gaps = cache_gap_stats(calls, agg, groups=groups)
    switch_impact = switch_impact_stats(calls, agg, groups=groups)
    tradeoffs = model_tradeoffs(calls, by_model, recent, caps, now)
    simulations = [f'{name} · {s["calls"]:,} lifetime calls' for name, s in
                   sorted(by_model, key=lambda item: -item[1]["calls"])[:3]]
    forecast = quota_forecast(live_quota, caps, now) if live_quota else None

    if include_unused:
        chat_fit = chat_fit_stats(calls, caps, short_ends=short_ends)
        top_chats = top_chats_data(calls, caps, short_ends=short_ends, baseline_pct=overall_hit_pct)
        sub_split = subagent_split_data(calls)
        ctx_depth = context_depth_data(calls)
        speed = speed_stats(calls)
        tools = tools_stats(step_stats)
        wl_models = quota_model_fit(by_model, periods, caps) if history_ok else {}
        model_changes, shifts = model_tables(agg, prior, matched, complete, by_model, step_stats)
        cache, reuse = cache_panel(calls, stats, agg)
        value, worth = value_panel(days, stats, pace, caps, paid, fx, calls=calls)
        brief = overview_brief(forecast, week_explain, spikes, switch_impact, tradeoffs, stability, by_model, stats)
        comparisons = allowance_comparisons(calls, prior, recent, complete, agg, caps) if history_ok else []
    else:
        chat_fit = top_chats = sub_split = ctx_depth = speed = tools = brief = None
        wl_models = {}
        model_changes, shifts = [], []
        cache = value = ""
        comparisons = []
        worth = [f'Lifetime API value on this device · ${stats["cost"]:,.2f}']
        if paid and paid > 0:
            worth.append(f'At ₹{fx:g}/USD, lifetime API value is about ₹{stats["cost"]*fx:,.0f}.')
        if stats["total"] and stats["cost"]:
            output = stats["cost_thinking"] + stats["cost_visible"]
            worth.append(f'Output + thinking is just {stats["out"]/stats["total"]:.2%} of your tokens, but {output/stats["cost"]:.1%} of estimated cost.')
        reuse = []
        if stats["total_in"]:
            reuse.append(f'Overall input cache hit rate is {stats["cache_hit_pct"]:.1f}% ({100.0 - stats["cache_hit_pct"]:.1f}% fresh input).')
        if switch_impact and switch_impact.get("ready"):
            reuse.append(f'Staying on the same model reused {switch_impact["same_hit_pct"]:.1f}% of input vs. '
                         f'{switch_impact["switch_hit_pct"]:.1f}% after switching models or effort.')

    facts = summary + worth + reuse + simulations + shifts[:3]

    recent_by_model = defaultdict(float)
    if include_unused:
        for c in recent:
            recent_by_model[c["model"]] += c["cost"]

    return dict(
        periods=periods,
        workload_models=wl_models,
        overview=overview,
        forecast=forecast,
        brief=brief,
        model_changes=model_changes,
        peaks=peaks,
        week_viz=week_viz,
        week_explain=week_explain,
        spikes=spikes,
        tradeoffs=tradeoffs,
        switch_impact=switch_impact,
        chat_fit=chat_fit,
        top_chats=top_chats,
        comparisons=comparisons,
        sub_split=sub_split,
        ctx_depth=ctx_depth,
        speed=speed,
        tools=tools,
        cache_upside=cache_upside,
        cache_vs_overall=cache_vs_overall,
        cache_gaps=cache_gaps,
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

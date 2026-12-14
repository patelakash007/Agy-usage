"""Aggregate-only analysis for the local CLI report."""
import json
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
    rows, facts = [], []
    for pool, label in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
        a, b = [agg([c for c in group if c["pool"] == pool]) for group in (prior, recent)]
        if not complete:
            facts.append("Two full weeks of local history are needed to compare week-over-week changes.")
            break
        if not a["calls"] or not b["calls"]:
            facts.append(f'{label} local usage went from ${a["cost"]:.2f} to ${b["cost"]:.2f} (one week had no recorded calls).')
            continue
        parts = drivers(a, b)
        facts.append(_describe_shift(a, b, label))
        rows.extend([label, name, f"{v:+.2f}"] for name, v in parts)
    detail = table(["Pool", "Source of change", "USD change"], rows)
    detail += ('<p class="kpi-sub">Compares the last 7 days with the preceding 7 days. '
               'A change in local spend comes from your call count, task size, model mix, or thinking length — it does not mean your limits changed.</p>')
    return prior, recent, complete, facts, detail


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
    rows, notes, strips = [], [], []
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
        rows.append([name, verdict, f"{last:.0%}" if full_week else "—", f"{burst:.0%}", f"{peak:.0%}",
                     f"{usual:.0%}" if counts else "—", f"${normal*price:.2f}" if active else "—",
                     f"${busy*price:.2f}", f"{int(short/price):,}", f"{int(week/price):,}", f"${price:.4f}"])
        if s["known_price"] and s["calls"] >= 10 and full_week:
            color = "red" if last > 1 else "amber" if last >= .85 else "green"
            strips.append((s["calls"], s["cost"], f'<div class="row-between"><strong>{escape(name)}</strong>'
                           f'<span>{last:.0%} of weekly cap · {burst:.0%} of peak 5h · <span class="muted-sm">{escape(verdict)}</span></span></div>'
                           f'<div class="bar-wrap"><div class="bar-fill" style="width:{min(last,1):.1%};'
                           f'background:var(--{color})"></div></div>',
                           f'{name} alone would use {last:.0%} of a week at your recent pace and {burst:.0%} of five hours at your busiest burst ({verdict.lower()}).'))
    top_strips = sorted(strips, key=lambda item: (-item[0], -item[1]))[:4]
    notes = [item[3] for item in top_strips]
    intro = (f'<p>Your busiest bursts were <strong>{five:,} calls in 5 hours</strong> and '
             f'<strong>{seven:,} calls in 7 days</strong> (busiest day: {busy:,} calls). '
             f'Across {len(counts)} completed days, {len(counts)-len(active)} were rest days with no calls.</p>')
    body = table(["Model", "If used alone", "Last 7d", "Peak 5h", "Peak 7d", "Avg week", "Typical active day",
                  "Busiest day", "Calls / 5h", "Calls / week", "Avg call"], rows)
    body += ('<p class="kpi-sub">Simulates running every recorded call on one model at its average observed cost. '
             'Above 100% exceeds that pool’s reference limit. Different models may take more or fewer calls for the same task.</p>')
    chart = ""
    if top_strips:
        chart = ('<p class="kpi-sub">Your most-used models — bars show your last 7 days of calls against each model’s weekly cap:</p>' +
                 "".join(item[2] for item in top_strips))
    return intro+chart+fold("Compare every model against your limits", body, not top_strips), notes


def model_tables(calls, now, agg, prior, recent, complete, by_model):
    def buckets(group):
        grouped = defaultdict(list)
        for c in group:
            grouped[c["model"]].append(c)
        return {k: agg(v) for k, v in grouped.items()}
    old, new = buckets(prior), buckets(recent)
    shift, highlights = [], []
    for name, _ in by_model:
        a, b = old.get(name), new.get(name)
        if not complete or not a or not b:
            continue
        dt = change(per(a, "thinking"), per(b, "thinking"))
        dc = change(per(a, "cost"), per(b, "cost"))
        shift.append([name, f'{a["calls"]} → {b["calls"]}', dt, dc,
                      f'{b["cache_hit_pct"]-a["cache_hit_pct"]:+.1f} pts',
                      change(per(a, "total"), per(b, "total"))])
        if min(a["calls"], b["calls"]) >= 20:
            for field, label in (("thinking", "thinking tokens"), ("cost", "average cost")):
                x, y = per(a, field), per(b, field)
                if x and abs(y/x-1) >= .25:
                    highlights.append((abs(b["cost"]-a["cost"]), f'{name} averaged {change(x,y)} '
                                       f'{label} per call versus the previous week '
                                       f'({a["calls"]} → {b["calls"]} calls).'))
    shift_fold = fold("Model shifts since last week", table(
        ["Model", "Calls", "Thinking / call", "Cost / call", "Cache hit", "Tokens / call"], shift)
        + '<p class="kpi-sub">Models used in both weeks. Different tasks or longer chats can change these numbers.</p>', False)
    history_folds = []
    for title, group in [("Last 7 days by model", new), ("Last 30 days by model", buckets(
            c for c in calls if now-30*DAY < c["ts"] <= now))]:
        rows = []
        for name, _ in by_model:
            if name not in group:
                continue
            s = group[name]
            rows.append([name, f'{s["calls"]:,}', f'{per(s,"thinking"):,.0f}', f'{per(s,"visible"):,.0f}',
                         f'{s["thinking_pct"]:.1f}%', f'{per(s,"total"):,.0f}', f'{s["cache_hit_pct"]:.1f}%',
                         f'${per(s,"cost"):.4f}', f'${s["cost"]:.2f}'])
        history_folds.append(fold(title, table(["Model", "Calls", "Thinking / call", "Visible / call", "Thinking %",
                                                "Tokens / call", "Cache hit", "Cost / call", "Total"], rows)))
    weekly_rows = defaultdict(list)
    for c in calls:
        d = datetime.fromtimestamp(c["ts"]).date()
        weekly_rows[((d-timedelta(days=d.weekday())).isoformat(), c["model"])].append(c)
    history = []
    for (start, name), group in sorted(weekly_rows.items(), reverse=True):
        s = agg(group)
        history.append([name, start, len(group), f'{per(s,"thinking"):,.0f}', f'{per(s,"visible"):,.0f}',
                        f'{s["cache_hit_pct"]:.1f}%', f'${per(s,"cost"):.4f}'])
    history_folds.append(fold("Weekly history by model", table(["Model", "Monday", "Calls", "Thinking / call", "Visible / call",
                                                                "Cache hit", "Cost / call"], history)))
    return shift_fold, "".join(history_folds), [t for _, t in sorted(highlights, reverse=True)]


def cache_scenarios(calls):
    fresh = sum(c["cost_uncached"] - c["cost_visible"] - c["cost_thinking"] for c in calls)
    cached = sum((c["cache_read"]+c["fresh_in"])*c["rates"][1]/1e6 for c in calls)
    output = sum(c["cost_visible"]+c["cost_thinking"] for c in calls)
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
    rows, facts = [], []
    for name in ["Under 5 min", "5–15 min", "15–30 min", "30–60 min", "60+ min",
                 "Unchanged model and effort", "After a model or effort switch",
                 "Context below 100k", "Context ≥100k"]:
        subset = groups[name]
        if not subset:
            rows.append([name, 0, "—", "—", "—"])
            continue
        s = agg(subset)
        reused = sum(c["cache_read"] > 0 for c in subset)
        rows.append([name, f'{len(subset):,}', f"{reused/len(subset):.1%}",
                     f'{s["cache_hit_pct"]:.1f}%', f'{per(s,"fresh_in"):,.0f}'])
        if name in ("15–30 min", "30–60 min", "After a model or effort switch") and len(subset) >= 3:
            facts.append(f"{name}: {reused} of {len(subset)} follow-ups reused cached input.")
    scenarios = cache_scenarios(calls)
    options = [[f"{p}%", f"${cost:,.2f}", f"{cost-stats['cost']:+,.2f}",
                f"{scenarios[0][1]/cost:.2f}×" if cost else "—"] for p, cost in scenarios]
    detail = fold("What if my cache hit rate changed?", table(
        ["Hit rate", "Estimated cost", "USD vs actual", "Work per dollar vs 0%"], options)
        + '<p class="kpi-sub">Holds your prompts, model mix, and output fixed. 100% is a theoretical ceiling.</p>', True)
    detail += fold("Cache reuse after breaks & model switches", table(
        ["Follow-ups or context", "Calls", "Any reuse", "Input reused", "Fresh / call"], rows)
        + '<p class="kpi-sub">Compares consecutive calls in the same chat. Gaps include processing time.</p>', False)
    if stats["cost"]:
        facts.insert(0, f'Caching stretched your budget by about {stats["cost_uncached"]/stats["cost"]:.2f}× '
                     f'(estimated cost fell from ${stats["cost_uncached"]:,.2f} to ${stats["cost"]:,.2f}, saving ${stats["cache_saved"]:,.2f}).')
    same = groups["Unchanged model and effort"]
    switched = groups["After a model or effort switch"]
    if len(same) >= 3 and len(switched) >= 3:
        facts.append(f'Staying on the same model reused {agg(same)["cache_hit_pct"]:.1f}% of input vs. '
                     f'{agg(switched)["cache_hit_pct"]:.1f}% after switching models or effort.')
    return detail, facts


def value_panel(days, stats, pace, caps, paid, fx):
    lines = [f'Your 30-day pace is ${pace:.2f} at API rates ({pace/20:.1f}× the $20/mo reference plan).']
    lines.append(f'Retained local usage (${stats["cost"]:.2f}) equals {stats["cost"]/20:.1f} months of a $20 plan at API rates.')
    if paid:
        lines.append(f'Against your ₹{paid:g} bill (at ₹{fx:g}/USD), that pace is {pace*fx/paid:.1f}× what you pay.')
    if stats["total"] and stats["cost"]:
        output = stats["cost_thinking"]+stats["cost_visible"]
        lines.append(f'Output + thinking is just {stats["out"]/stats["total"]:.2%} of your tokens, but {output/stats["cost"]:.1%} of estimated cost.')
    folds = []
    for kind in ("Month", "Week", "Day"):
        sums = defaultdict(lambda: defaultdict(float))
        for ds, s in sorted(days.items()):
            d = date.fromisoformat(ds)
            key = {"Day": ds, "Week": (d-timedelta(days=d.weekday())).isoformat(), "Month": ds[:7]}[kind]
            for field in ("cost", "cost_uncached", "cache_saved", "gemini_cost", "3p_cost", "calls"):
                sums[key][field] += s[field]
        head = ["Monday" if kind == "Week" else kind, "Calls", "Gemini", "Claude & GPT", "Combined", "No cache", "Saved"]
        rows = [[k, f'{s["calls"]:,.0f}', *[f"${s[f]:,.2f}" for f in
                 ("gemini_cost", "3p_cost", "cost", "cost_uncached", "cache_saved")]]
                for k, s in reversed(sums.items())]
        folds.append(fold("Totals by "+kind.lower(), table(head, rows), kind == "Month"))
    text = (f'<p class="kpi-sub">At your reference weekly limits, 30 days equals about '
            f'<strong>${caps["gemini_weekly"]*30/7:.2f}</strong> for Gemini and '
            f'<strong>${caps["3p_weekly"]*30/7:.2f}</strong> for Claude &amp; GPT (separate pools).</p>'
            + "".join(folds))
    return text, lines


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
        before = next((r for pat, r, _ in old["patterns"] if pat in key), None)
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


def analyze(calls, days, by_model, now, agg, caps, pace, paid, fx):
    stats = agg(calls)
    prior, recent, complete, summary, breakdown = weekly(calls, now, agg)
    score, simulations = workload(calls, days, caps, by_model, recent, now)
    shift_fold, history_folds, shifts = model_tables(calls, now, agg, prior, recent, complete, by_model)
    cache, reuse = cache_panel(calls, stats, agg)
    value, worth = value_panel(days, stats, pace, caps, paid, fx)
    facts = summary + worth + reuse + simulations + shifts[:3]

    def bullets(lines):
        if not lines:
            return ""
        return '<ul class="tips">'+''.join(f"<li>{escape(t)}</li>" for t in lines)+'</ul>'

    changes_card = (bullets(summary + shifts[:3])
                    + fold("See the exact dollar breakdown", breakdown)
                    + shift_fold)
    cache_card = bullets(reuse) + cache
    value_card = bullets(worth) + value

    # Preserve legacy keys for compatibility with tests while exposing clean sections.
    return dict(
        top=changes_card,
        score=score,
        panels=cache_card + value_card,
        changes_card=changes_card,
        model_history=history_folds,
        cache_card=cache_card,
        value_card=value_card,
        facts=facts,
        summary=summary,
        shifts=shifts[:3],
        simulations=simulations,
        reuse=reuse,
        worth=worth,
        highlights=simulations+shifts[:2]+reuse[:1],
    )


def delta(prev, cur, key):
    try:
        return float(cur[key])-float(prev[key])
    except (TypeError, KeyError, ValueError):
        return None

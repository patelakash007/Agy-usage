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
             f'<strong>{seven:,} calls in 7 days</strong> (busiest day: {busy:,} calls).</p>')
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


def weekly_summary(calls, now, agg):
    """Structured week-over-week metrics for clean visual comparison."""
    recent = [c for c in calls if now - WEEK < c["ts"] <= now]
    prior = [c for c in calls if now - 2 * WEEK < c["ts"] <= now - WEEK]
    complete = bool(calls and calls[0]["ts"] <= now - 2 * WEEK)
    pools = []
    if complete:
        for pool, label in (("gemini", "Gemini"), ("3p", "Claude & GPT")):
            a = agg([c for c in prior if c["pool"] == pool])
            b = agg([c for c in recent if c["pool"] == pool])
            if a["calls"] or b["calls"]:
                pools.append(dict(pool=pool, label=label, prior=a, recent=b))
    return dict(complete=complete, pools=pools)


def chat_fit_stats(calls, caps):
    """Estimate how many typical, heavy, and marathon Gemini chats fit in 5h & weekly caps."""
    by_cid = {}
    for c in calls:
        if c.get("is_sub"):
            continue
        cid = c["cid"]
        cur = by_cid.get(cid)
        if cur is None:
            cur = {"calls": 0, "gem_cost": 0.0}
            by_cid[cid] = cur
        cur["calls"] += 1
        if c.get("pool") == "gemini":
            cur["gem_cost"] += c["cost"]
    costs = sorted(v["gem_cost"] for v in by_cid.values() if v["calls"] >= 2 and v["gem_cost"] > 0)
    if not costs:
        return None
    median_c = statistics.median(costs)
    p90_idx = min(len(costs) - 1, int(len(costs) * 0.9))
    heavy_c = costs[p90_idx]
    marathon_c = costs[-1]
    g5, gw = caps["gemini_5h"], caps["gemini_weekly"]
    tiers = [
        dict(label="Typical chat", sub="median", cost=median_c,
             fit_5h=g5 / median_c, fit_wk=gw / median_c),
        dict(label="Heavy chat", sub="top 10%", cost=heavy_c,
             fit_5h=g5 / heavy_c, fit_wk=gw / heavy_c),
        dict(label="Marathon chat", sub="longest ever", cost=marathon_c,
             fit_5h=g5 / marathon_c, fit_wk=gw / marathon_c),
    ]
    return dict(chat_count=len(costs), g5=g5, gw=gw, tiers=tiers)


def cache_upside_data(calls, stats, caps):
    """Realistic cache upside ladder (current avg vs 96%/98%/99%) + fresh-input miss causes."""
    cur_hit = stats["cache_hit_pct"]
    cur_cost = stats["cost"]
    if not calls or cur_cost <= 0:
        return None
    fresh_c = sum(c["cost_uncached"] - c["cost_visible"] - c["cost_thinking"] for c in calls)
    cached_c = sum((c["cache_read"] + c["fresh_in"]) * c["rates"][1] / 1e6 for c in calls)
    out_c = sum(c["cost_visible"] + c["cost_thinking"] for c in calls)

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

    g5, gw = caps["gemini_5h"], caps["gemini_weekly"]
    rows = [
        dict(label=f"Your average ({cur_hit:.1f}%)", pct=cur_hit, cost=cur_cost,
             stretch=1.0, eff_5h=g5, eff_wk=gw, current=True)
    ]
    for target, desc in ((96.0, "Great chats (96%)"), (98.0, "Best long chats (98%)"), (99.0, "Future cache (99%)")):
        est = out_c + fresh_c * (1.0 - target / 100.0) + cached_c * (target / 100.0)
        stretch = cur_cost / est if est > 0 else 1.0
        rows.append(dict(
            label=desc, pct=target, cost=est, stretch=stretch,
            eff_5h=g5 * stretch, eff_wk=gw * stretch, current=False,
        ))

    # Breakdown of where uncached (fresh_in) tokens come from
    last = {}
    causes = {"new_turn": 0, "cold_break": 0, "first_turn": 0, "model_switch": 0}
    for c in calls:
        prev = last.get(c["cid"])
        last[c["cid"]] = c
        fi = c["fresh_in"]
        if not prev:
            causes["first_turn"] += fi
        elif (c["model"], c["slug"]) != (prev["model"], prev["slug"]):
            causes["model_switch"] += fi
        elif (c.get("timed") and prev.get("timed") and (c["ts"] - prev["ts"]) >= 300) or c["cache_read"] == 0:
            causes["cold_break"] += fi
        else:
            causes["new_turn"] += fi
    tot_fi = sum(causes.values())
    miss_parts = []
    if tot_fi > 0:
        for key, lbl in (
            ("new_turn", "New messages & files"),
            ("cold_break", "Breaks & cache resets"),
            ("first_turn", "New chats (turn 1)"),
            ("model_switch", "Model switches"),
        ):
            v = causes[key]
            if v > 0:
                miss_parts.append(dict(key=key, label=lbl, tokens=v, pct=v / tot_fi * 100.0))

    return dict(
        cur_hit=cur_hit,
        cur_cost=cur_cost,
        cost_uncached=stats["cost_uncached"],
        cache_saved=stats["cache_saved"],
        best_chat_hit=best_chat_hit,
        rows=rows,
        miss_parts=miss_parts,
    )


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
    fresh_c = sum(c["cost_uncached"] - c["cost_visible"] - c["cost_thinking"] for c in calls)
    cached_c = sum((c["cache_read"] + c["fresh_in"]) * c["rates"][1] / 1e6 for c in calls)
    out_c = sum(c["cost_visible"] + c["cost_thinking"] for c in calls)
    realistic = [(p, out_c + fresh_c * (1 - p / 100) + cached_c * (p / 100)) for p in (90, 95, 96, 98, 99, 100)]
    cur_cost = stats["cost"]
    options = [[f"{p}%", f"${cost:,.2f}", f"{cost-cur_cost:+,.2f}",
                f"{cur_cost/cost:.2f}×" if (cost and cur_cost) else "—"] for p, cost in realistic]
    uncached_note = (f' (For reference, 0% uncached would have been ${scenarios[0][1]:,.2f}.)'
                     if scenarios and scenarios[0][1] > 0 else '')
    detail = fold("What if my cache hit rate changed?", table(
        ["Hit rate", "Estimated cost", "USD vs now", "Quota stretch vs now"], options)
        + f'<p class="kpi-sub">Holds your prompts, model mix, and output fixed. 100% is a theoretical ceiling.{uncached_note}</p>', False)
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
        folds.append(fold("Totals by "+kind.lower(), table(head, rows), False))
    text = "".join(folds)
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
    week_viz = weekly_summary(calls, now, agg)
    chat_fit = chat_fit_stats(calls, caps)
    cache_upside = cache_upside_data(calls, stats, caps)
    score, simulations = workload(calls, days, caps, by_model, recent, now)
    shift_fold, history_folds, shifts = model_tables(calls, now, agg, prior, recent, complete, by_model)
    cache, reuse = cache_panel(calls, stats, agg)
    value, worth = value_panel(days, stats, pace, caps, paid, fx)
    facts = summary + worth + reuse + simulations + shifts[:3]

    # Per-model last-7d cost map so the single "All models used" table can show both lifetime and 7d.
    recent_by_model = defaultdict(float)
    for c in recent:
        recent_by_model[c["model"]] += c["cost"]

    def bullets(lines):
        if not lines:
            return ""
        return '<ul class="tips">'+''.join(f"<li>{escape(t)}</li>" for t in lines)+'</ul>'

    changes_card = (bullets(summary + shifts[:3])
                    + fold("See the exact dollar breakdown", breakdown)
                    + shift_fold)
    cache_card = bullets(reuse) + cache
    value_card = bullets(worth) + value

    # Preserve legacy keys for compatibility with tests while exposing clean v0.2.0 structured data.
    return dict(
        top=changes_card,
        score=score,
        panels=cache_card + value_card,
        changes_card=changes_card,
        shift_fold=shift_fold,
        week_viz=week_viz,
        chat_fit=chat_fit,
        cache_upside=cache_upside,
        cache_details=cache,
        cache_reuse_lines=reuse,
        value_details=value,
        recent_by_model=dict(recent_by_model),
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

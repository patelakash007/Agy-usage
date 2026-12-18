"""Self-contained, offline HTML for the usage report."""
import math
import statistics
from datetime import date
from html import escape
from pathlib import Path

import insights
import records

HERE = Path(__file__).resolve().parent
PRODUCT = 'Antigravity'
POOLS = {"gemini": "Gemini", "3p": "Claude & GPT"}
NAV_LABELS = ("Overview", "Usage", "Models", "Performance", "Limits")
ICONS = {
    "Overview": "M3 18a10 10 0 1 1 18 0H3ZM12 14l5-6M12 14h.01",
    "Usage": "M2 12h5l3-9 4 18 3-9h5",
    "Models": "M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5",
    "Performance": "M13 2 3 14h7l-1 8 10-12h-7l1-8Z",
    "Limits": "M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v6l4 2",
}


def _hatch_pattern(pid, bg, stripe="var(--border-ink)", op=".18", rot="45"):
    return (
        f'<pattern id="{pid}" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate({rot})">'
        f'<rect width="8" height="8" fill="{bg}"/>'
        f'<line x1="0" y1="0" x2="0" y2="8" stroke="{stripe}" stroke-opacity="{op}" stroke-width="2"/>'
        '</pattern>'
    )


CHART_DEFS = (
    '<svg class="svg-defs" aria-hidden="true"><defs>'
    + _hatch_pattern("hatch-blue", "var(--blue)", "var(--border-ink)", ".18", "45")
    + _hatch_pattern("hatch-coral", "var(--primary)", "var(--border-ink)", ".20", "-45")
    + '</defs></svg>'
)


def report(now, plan, version, **views):
    radios = ''.join(
        f'<input type="radio" name="view" id="t-{key}" class="sr-only"'
        + (' checked' if key == 'overview' else '') + '>' for key in views
    )
    tabs = ''.join(
        f'<label for="t-{name.lower()}"><svg viewBox="0 0 24 24" aria-hidden="true">'
        f'<path d="{ICONS[name]}"/></svg>{name}</label>' for name in NAV_LABELS
    )
    sections = ''.join(f'<section id="{key}" aria-label="{key.title()}">{body}</section>'
                       for key, body in views.items())
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{PRODUCT} Usage</title>
<style>{(HERE / "style.css").read_text()}</style></head>
<body><input class="sr-only" type="checkbox" id="theme-flip" aria-label="Switch theme">
<main>{CHART_DEFS}{radios}
<header>
  <div class="art">{(HERE / "mascot.svg").read_text()}</div>
  <h1>{PRODUCT} Usage</h1><span class="sticker">{escape(plan)}</span>
  <div class="actions">
    <label for="t-advanced">Advanced</label>
    <label for="theme-flip" title="Switch theme">◐</label>
  </div>
  <div class="stamp">Updated {escape(now.strftime('%d %b %Y · %H:%M %Z'))} · CLI {escape(version)}</div>
</header>
<nav aria-label="Report sections"><div class="tabs-rail">{tabs}</div></nav>
{sections}
</main></body></html>"""


def money(value):
    return '&lt;$0.01' if 0 < value < .01 else f'${value:,.2f}'


def percent(value):
    if 0 < value < .001:
        return '&lt;0.1%'
    if .999 < value < 1:
        return '&gt;99.9%'
    if 1 < value < 1.001:
        return '&gt;100%'
    return f'{value:.1%}' if value not in (0, 1) else f'{value:.0%}'


def duration(seconds):
    minutes = int(seconds / 60)
    if not minutes:
        return 'under a minute'
    if minutes < 60:
        return f'{minutes}m'
    if minutes < 1440:
        return f'{minutes//60}h {minutes%60}m'
    return f'{minutes//1440}d {minutes%1440//60}h'


def budget(meters, cap, short_cap=None):
    """Even target per 24h, capped at the balance for a partial final day."""
    week = meters.get("weekly")
    if not cap or not week or not 0 < (week["seconds"] or 0) <= insights.WEEK:
        return ''
    if not week["left"]:
        return ''
    days = week["seconds"] / insights.DAY
    amount = week["left"] * cap / max(1, days)
    label = 'Daily target' if days > 1 else 'Until weekly reset'
    short = meters.get("5h")
    if short and short_cap and week["seconds"] <= (short.get("seconds") or 0) <= 18000:
        # This short window cannot replenish before the weekly reset.
        amount = min(amount, short_cap * short["left"])
    value = money(math.floor(amount * 100 + 1e-9) / 100) if amount >= .01 else money(amount)
    return f'<div class="target"><span>{label}</span><b>≈ {value}{" / day" if days > 1 else ""}</b></div>'


def pool_card(pool, target):
    rows = []
    for window, m in pool["meters"].items():
        left = m["left"]
        label = "5 hours" if window == "5h" else "Weekly"
        tone = "low" if left < .2 else "watch" if left < .5 else ""
        reset = escape(m["reset"])
        if m["seconds"] is not None and m["seconds"] <= 0:
            reset = "Reset due · refresh"
        elif reset == '—':
            reset = "Reset unknown"
        elif reset != 'Full · idle':
            at, _, countdown = reset.partition(' · ')
            reset = f'Resets {at}' + (f'<span>{countdown}</span>' if countdown else '')
        rows.append(f'<div class="meter {tone}"><b>{label}</b><strong>{percent(left)}</strong>'
                    f'<div class="track"><i style="width:{left:.4%}"></i></div><small>{reset}</small></div>')
    if not rows:
        return ''
    return (f'<article class="card pool"><h3>{escape(pool["name"])}</h3>'
            f'<div class="meters">{"".join(rows)}</div>{target}</article>')


def forecast(pools, quota):
    if not quota.get("ok"):
        if quota.get("reason") == "schema":
            return 'alert', 'Live quota format changed', 'Check agy usage and update the tracker.'
        return 'alert', 'Live quota unavailable', 'Run agy-watch refresh when the CLI is back online.'
    empty, risks, low, covered = [], [], [], []
    for pool in pools:
        for window, meter in pool["meters"].items():
            name = f'{escape(pool["name"])} {"5h" if window == "5h" else "weekly"}'
            if not meter["left"]:
                empty.append(name)
            elif meter["eta"] is not None:
                if meter["eta"] < meter["seconds"]:
                    risks.append((meter["eta"], name))
                else:
                    covered.append(name)
            if 0 < meter["left"] < .2:
                low.append(name)
    if empty:
        return 'alert', ' · '.join(empty) + ' exhausted', 'Wait for the affected meters to reset.'
    if risks:
        eta, name = min(risks)
        return ('alert', f'{name} may run out in {duration(eta)}',
                'At this pace, save larger tasks for after reset.')
    if low:
        return 'watch', ' · '.join(low) + ' below 20%', 'Check the reset before starting a large task.'
    if covered:
        return 'good', 'Likely to last until reset', 'At the current pace · ' + ' and '.join(covered) + '.'
    return '', '', ''


def week_story(week, reliable):
    current = week.get('totals')
    if not current or not current['calls']:
        return 'No recorded calls in the last 7 days.'
    if week.get('excluded'):
        return 'Some call times or prices are estimates. Weekly comparisons are paused.'
    before = week.get('before') if reliable else None
    intro = f'{current["calls"]:,} {"call" if current["calls"] == 1 else "calls"}'
    if not before:
        return intro + ' on this device.'
    if not before["cost"]:
        return intro + ' after a week with no recorded spend.'
    change = current["cost"] / before["cost"] - 1
    if abs(change) < .001:
        return intro + '. Estimated cost changed by less than 0.1% from the previous week.'
    trend = 'rose' if change > 0 else 'fell'
    text = f'Estimated cost {trend} {abs(change):.1%} from the previous week.'
    impact = week.get('impact')
    if impact:
        delta = impact['after'] - impact['before']
        share = delta / (current["cost"] - before["cost"])
        if .5 < share <= 1:
            return text + f' One chat accounted for {percent(share)} of the {"increase" if delta > 0 else "decrease"}.'
        return (text + f' One chat cost {money(abs(delta))} {"more" if delta > 0 else "less"}. '
                f'Other usage went from {money(impact["rest_before"])} to {money(impact["rest_after"])}.')
    if before["calls"]:
        avg = insights.per(current, "cost") / insights.per(before, "cost") - 1
        text += f' Calls went from {before["calls"]:,} to {current["calls"]:,}.'
        if abs(avg) >= .001:
            text += f' Average cost per call {"rose" if avg > 0 else "fell"} {abs(avg):.1%}.'
    return text


def overview(pools, caps, quota, week, reliable, status, changes, shifts, scan_ok, unknown):
    tone, headline, hint = forecast(pools, quota)
    notice = (f'<aside class="banner {tone}"><h2><span>{headline}</span></h2><p>{hint}</p></aside>'
              if headline else '')
    notes = []
    if not scan_ok:
        notes.append('Local records are incomplete. Check conversation retention and refresh.')
    if unknown:
        notes.append('Some prices are unknown. Totals include fallback estimates.')
    if shifts and scan_ok and quota.get('ok'):
        names = ', '.join(escape(POOLS[key]) for key in shifts)
        notes.append(f'Repeated limit shift for {names}. Target paused. Check Limits.')
    elif status[0] == 'info' and not unknown and any('cache hit rate dropped' in line.lower() for line in changes):
        notes.append('Cache reuse dropped. Check Performance for switching patterns.')
    alerts = ''.join(f'<p class="note">{line}</p>' for line in notes)
    targets = [budget(p["meters"], caps[p["key"] + "_weekly"], caps[p["key"] + "_5h"])
               if p["key"] and p["key"] not in shifts and p["key"] not in unknown else '' for p in pools]
    cards = ''.join(pool_card(pool, target) for pool, target in zip(pools, targets))
    meters = ''
    if cards:
        foot = ''
        if any(targets):
            foot = ('<small>Targets use weekly quota at estimated API rates. '
                    'The 5h limit still applies.</small>')
        active = any(m["left"] < 1 for p in pools for m in p["meters"].values())
        if not headline and scan_ok and not unknown and active:
            foot += '<small>Check again after use for a pace estimate.</small>'
        meters = f'<h2>Live quota left</h2><div class="grid-2">{cards}</div>{foot}'
    current = week.get("totals", {})
    label = 'Last 7 days' if week.get('full_week') else 'History so far'
    amount = (f'<strong>{money(current["cost"])}</strong>' if current.get("calls") else '')
    summary = (f'<article class="card summary"><div><small>{label} · local API value</small>{amount}</div>'
               f'<p>{week_story(week, reliable)}</p></article>')
    return notice + alerts + meters + summary


def daily_chart(days, spike):
    if not days:
        return ''
    high = max(s['cost'] for _, s in days)
    if not high:
        return '<p>No recorded spend in this period.</p>'
    step = 350 / len(days)
    bars = []
    for i, (day, stats) in enumerate(days):
        x, value = (i + .5) * step, stats["cost"]
        height = 108 * value / high
        color = 'coral' if spike and day == spike[0] else 'blue'
        day_label = date.fromisoformat(day).strftime('%b %d')
        label = money(value) if value < 100 else (f'${value:.0f}' if value < 1000 else f'${value/1000:.1f}k')
        bars.append(f'<g><title>{day} · {money(value)} · {stats["calls"]:,} calls</title>'
                    f'<rect x="{x-14:.1f}" y="{132-height:.2f}" width="28" height="{height:.2f}" '
                    f'rx="4" fill="url(#hatch-{color})" stroke="var(--ink)" stroke-width="1.5"/>'
                    f'<text x="{x:.1f}" y="{124-height:.1f}">{label}</text>'
                    f'<text x="{x:.1f}" y="151">{day_label}</text></g>')
    return ('<svg class="daily" viewBox="0 0 350 160" role="img" aria-label="Daily local API value in USD">'
            '<path d="M0 60H350M0 96H350" stroke="var(--line)" stroke-dasharray="4 4"/>'
            '<path d="M0 132H350" stroke="var(--ink)"/>' + ''.join(bars) + '</svg>')


def usage(week, days, today, spike, reliable, accurate_days):
    items = sorted((k, v) for k, v in days.items() if k <= today)[-7:]
    if not items:
        return '<p class="card">No daily records yet.</p>'
    chart = daily_chart(items, spike)
    note = ''
    if spike:
        key, typical = spike
        when = 'Today so far' if key == today else date.fromisoformat(key).strftime('%b %d')
        day = days[key]
        note = (f'<p class="note"><b>Unusual spend · {when}</b><br>{money(day["cost"])} across '
                f'{day["calls"]:,} calls, versus a daily median of {money(typical)} the preceding week.</p>')
    if not accurate_days:
        note = '<p class="note">Some records, times or prices are uncertain. Spike checks paused.</p>'
    old = week.get('before') if reliable else None
    new = week.get('totals')
    if not reliable:
        comparison = 'Weekly comparison paused until both periods have complete records, times and prices.'
    elif not old:
        comparison = 'A comparison needs two full weeks of timed, priced calls.'
    else:
        comparison = (f'<h3>{money(old["cost"])} → {money(new["cost"])}</h3>'
                      '<small>Previous 7 days → last 7 days, ending at refresh</small>')
        if old["calls"] and new["calls"]:
            comparison += (f'<p>Calls went from {old["calls"]:,} to {new["calls"]:,}. Average API cost '
                           f'went from ${insights.per(old, "cost"):.4f} to ${insights.per(new, "cost"):.4f} per call.</p>')
            if week.get("impact"):
                impact = week["impact"]
                rest = impact["rest_after"] - impact["rest_before"]
                delta = impact["after"] - impact["before"]
                comparison += (f'<p>One chat cost {money(abs(delta))} {"more" if delta > 0 else "less"}. '
                               f'All other usage {"rose" if rest >= 0 else "fell"} by {money(abs(rest))}.</p>'
                               if abs(rest) >= .01 else '<p>Other usage changed by less than a cent outside one chat.</p>')
            elif "cost_fresh" in old and "cost_fresh" in new:
                driver, delta = insights.drivers(old, new)[0]
                if abs(delta) >= .01:
                    reason = ('The change in call count' if driver == 'call volume'
                              else 'The change in the cost of ' + driver)
                    comparison += (f'<p>{reason} had the largest effect, '
                                   f'{"adding" if delta > 0 else "removing"} {money(abs(delta))} '
                                   'before other changes.</p>')
        else:
            comparison += '<p>No calls recorded in ' + ('the prior week.' if not old["calls"] else 'the last week.') + '</p>'
    return (f'<h2>Daily usage</h2><div class="grid-2"><div class="card">'
            f'<h3>Local API value</h3><small>Calendar days · today is partial</small>{chart}{note}</div>'
            f'<div class="card"><h3>What changed this week?</h3>{comparison}</div></div>')


def models(analysis, by_model, caps, reliable):
    rows, alternative = analysis.get("models", ([], None))
    week = analysis.get("overview", {})
    recent = week.get("totals", {}).get("calls", 0)
    burst = analysis.get("burst")
    body = []
    if reliable and alternative:
        a = alternative
        body.append(f'<aside class="banner good"><h3>Potential savings · {money(a["saving"])}</h3>'
                    f'<p>Pricing the same tokens from {a["calls"]:,} main-chat calls on '
                    f'{escape(a["target"])} instead of {escape(a["source"])} could save about '
                    f'{percent(a["share"])} of that pool’s weekly reference.</p>'
                    '<small>For a new task, test quality first. Switching mid-chat can lose cache reuse. '
                    'Output length and call count can change.</small></aside>')
    title = 'Last 7 days' if week.get("full_week") else 'History so far'
    body.append('<div class="grid-2">')
    body.append(f'<article class="card"><h3>{title} by model</h3>')
    cards = []
    for name, s in rows:
        rates, pool = s["rates"], s["pool"]
        fit = 'Limited data for workload fit'
        if not rates:
            fit = 'Price unverified · cost estimated'
        elif reliable and week.get("full_week") and (s["calls"] or 0) >= 10:
            avg = insights.per(s, "cost")
            short = avg * (burst or 0) / caps[pool + "_5h"]
            weekly = avg * recent / caps[pool + "_weekly"]
            verdict = ('Would exceed weekly limit' if weekly > 1 else 'Would exceed 5h limit' if short > 1
                       else 'Little room' if max(short, weekly) >= .85 else 'Fits this pace')
            tone = "over" if max(short, weekly) > 1 else "near" if max(short, weekly) >= .85 else "fits"
            fit = f'<b class="{tone}">{verdict}</b> · {percent(weekly)} weekly'
            if burst:
                fit += f' · {percent(short)} at peak 5h'
        per_call = f' · {s["calls"]:,} calls · ${insights.per(s, "cost"):.4f} per call' if s["calls"] else ''
        cards.append(f'<div class="model"><div class="row-between"><b>{escape(name)}</b>'
                     f'<strong>{money(s["cost"])}</strong></div>'
                     f'<small>{escape(POOLS[pool])} pool{per_call}</small><p>{fit}</p></div>')
    if cards:
        hint = ''
        if reliable and week.get('full_week'):
            peak = f' and the busiest 5h ({burst:,} calls)' if burst else ''
            hint = (f'<small>Estimated fit if one model handled all {recent:,} calls this week{peak} '
                    'at its average cost per call. Tasks may differ.</small>')
        body.append(hint + '<div class="model-list">' + ''.join(cards) + '</div>')
    else:
        body.append('<p>No recent calls to compare.</p>')
    body.append('</article>')
    if by_model:
        prices = []
        for name, s in by_model:
            rates = s.get("rates") if s.get("known_price") else None
            price = (' · '.join(f'{label} ${value:g}' for label, value in zip(('Fresh', 'Cached', 'Output'), rates))
                     if rates else 'Price unverified')
            cost = money(s["cost"]) if rates else "Est. " + money(s["cost"])
            prices.append(f'<div class="model"><div class="row-between"><b>{escape(name)}</b>'
                          f'<span>{s["calls"]:,} calls · {cost}</span></div><small>{price}</small></div>')
        body.append('<article class="card"><h3>List prices &amp; retained usage</h3>'
                    '<small>USD per million tokens. Output includes thinking.</small>'
                    '<div class="model-list">' + ''.join(prices) + '</div></article>')
    return ''.join(body) + '</div>'


def performance(analysis, stats):
    speed, tools = analysis.get('speed'), analysis.get('tools')
    metrics = []
    if speed:
        metrics.append(('Wait for first token', f'{speed["med_ttft"]:.2f}s',
                        f'Median of {speed["n_calls"]:,} calls'))
        if speed["n_speed"]:
            metrics.append(('Generation speed', f'{speed["med_tps"]:.1f} tok/s',
                            f'Median of {speed["n_speed"]:,} measured calls, including thinking'))
    if tools:
        if tools["user_prompts"]:
            metrics.append(('Agent effort', f'{tools["turns_per_prompt"]:.1f} turns',
                            f'and {tools["tools_per_prompt"]:.1f} tool calls per message on average'))
        metrics.append(('Steps without errors', percent(tools['success_pct']/100),
                        f'{tools["error_steps"]:,} errors in {tools["total_steps"]:,} recorded steps'))
    body = ''.join(f'<article class="card metric"><h3>{label}</h3><strong>{value}</strong>'
                   f'<small>{note}</small></article>' for label, value, note in metrics)
    if not body:
        body = '<p class="card">No timing or agent step measurements yet.</p>'
    cache = ''
    if stats.get('total_in'):
        cache = f'<h3>{percent(stats["cache_hit_pct"]/100)} of input came from cache</h3>'
        if analysis.get('switching'):
            (n, same), (m, switched) = analysis['switching']
            cache += (f'<p>In the same chat, input reuse was {percent(same/100)} on {n:,} follow-ups '
                      f'without a switch and {percent(switched/100)} on {m:,} after a model or effort switch.</p>'
                      '<small>Task size and time between calls may also affect reuse.</small>')
            if same - switched >= 5:
                cache += '<p><b>For related work, consider keeping the same model and effort.</b></p>'
        else:
            cache += '<p>Too few timed follow-ups to compare switching with staying on the same model.</p>'
        cache = f'<article class="card">{cache}</article>'
    return f'<h2>Performance · retained history</h2>{cache}<div class="grid-2">{body}</div>'


def stability(samples, caps, shift):
    """Qualitative confidence in reference stability, not a probability."""
    if shift:
        direction, streak, _ = shift
        period = '5h' if direction.endswith('_5h') else 'weekly' if direction.endswith('_wk') else '5h and weekly'
        side = 'lower' if direction.startswith('lower') else 'higher'
        return (f'Review · {streak} consecutive {side} {period} estimates. '
                'Recheck after local work. Cloud Agents or meter lag can also cause differences.')
    if len(samples) < 3:
        return 'Low confidence · fewer than 3 comparable checks. Refresh before and after local use.'
    matches = [records._point_direction(sample, caps) == "normal" for sample in samples]
    if not matches[-1]:
        verdict = 'Low confidence · latest differs, no consistent shift'
    elif len(samples) >= 5 and sum(matches) >= .8 * len(matches) and all(matches[-3:]):
        verdict = 'Stable · high confidence'
    elif all(matches[-2:]) and sum(matches) >= .6 * len(matches):
        verdict = 'Looks stable · moderate confidence'
    else:
        verdict = 'Mixed readings · low confidence'
    return f'{verdict}. {sum(matches)} of {len(matches)} checks matched.'


def limits(pools, caps, points, rate, shifts, unknown, pace, plan, paid, fx):
    blocks = []
    for pool in pools:
        key = pool['key']
        if not key or not caps[key + "_weekly"] or not caps[key + "_5h"]:
            continue
        samples = [p for p in points if p["pool"] == key and p["rate_id"] == rate][-30:]
        state = stability(samples, caps, shifts.get(key))
        if key in unknown:
            state = 'Checks paused for unpriced models.'
            samples = []
        if samples:
            state += f' <small>Last comparable check · {escape(samples[-1]["end"][:16])}</small>'
        rows = []
        for window, label in (('5h', '5 hours'), ('weekly', 'Weekly')):
            cap = caps[key + '_' + window]
            meter = pool['meters'].get(window)
            left = money(cap * meter['left']) + ' left' if meter else 'No live reading'
            median = money(statistics.median(p['cap_' + window] for p in samples)) if len(samples) >= 2 else '—'
            rows.append(f'<div class="model"><div class="row-between"><b>{label}</b><strong>{left}</strong>'
                        f'</div><small>Reference ${cap:g} · Observed median {median}</small></div>')
        blocks.append(f'<article class="card"><h3>{escape(pool["name"])}</h3>{"".join(rows)}<p>{state}</p></article>')
    bill = f'₹{paid:g}/month at ₹{fx:g}/USD' if paid else f'${plan:g}/month reference plan'
    value = f'Plan cost · {bill}. A 30-day estimate needs a full week of reliable local history.'
    if pace is not None:
        factor = pace * fx / paid if paid else pace / plan
        value = (f'Estimated 30-day API value at your local pace is <b>{money(pace)}</b> '
                 f'({factor:.1f}× the {bill}).')
    return ('<h2>Allowance &amp; headroom</h2><small>Estimated API value. Left uses live percentages '
            'and reference limits. Medians use up to 30 comparable checks at current prices.</small>'
            f'<div class="grid-2">{"".join(blocks)}</div>'
            f'<article class="card"><h3>Subscription value</h3><p>{value}</p></article>')


def advanced(changes, notices, trends, analysis):
    notes = ''.join(f'<li>{escape(line)}</li>' for line in changes if 'cache check · if only' not in line)
    checks = f'<article class="card"><h3>Latest check</h3><ul>{notes}</ul></article>' if notes else ''
    speed = analysis.get("speed")
    timing = ''
    if speed and speed['models']:
        rows = ''.join(f'<div class="model row-between"><b>{escape(s["model"])}</b>'
                       f'<span>{s["calls"]:,} calls · {s["med_ttft"]:.2f}s wait · {s["med_tps"]:.1f} tok/s</span></div>'
                       for s in speed['models'])
        timing = f'<article class="card"><h3>Median timings by model</h3><div class="model-list">{rows}</div></article>'
    method = (
        '<article class="card"><h3>How estimates work</h3>'
        '<p>Live meters include other devices. Forecasts extend the average drop since the earliest '
        'uninterrupted reading in this window. They need two drops totaling at least one percentage point over at least '
        '15 minutes (5h) or a day (weekly). Refresh after a change of pace.</p>'
        '<p>Daily targets use the remaining weekly balance divided by the time left. '
        'In the final day, use the remaining balance, limited by the 5h meter if it resets later.</p>'
        '<p>High confidence needs at least 5 checks, 80% matching and the latest 3 matching. '
        'Moderate needs 3 checks, 60% matching and the latest 2 matching. These labels describe saved evidence.</p>'
        '<p>API values use list prices for local calls. A spike must reach twice the prior week’s daily median '
        'and clear it by at least three median absolute deviations and one cent.</p></article>')
    return f'<h2>Advanced diagnostics</h2>{checks}{notices}{trends}{timing}{method}'

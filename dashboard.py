"""Self-contained, offline HTML for the usage report."""
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ICONS = {
    "Quota": "M3 18a10 10 0 1 1 18 0H3ZM12 14l5-6M12 14h.01",
    "Changes": "M2 12h5l3-9 4 18 3-9h5",
    "Models": "M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5",
    "Value": "M12 2v20M17 6H9a3 3 0 0 0 0 6h6a3 3 0 0 1 0 6H6",
    "History": "M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v6l4 2",
    "5 hours": "M12 2a10 10 0 1 1 0 20 10 10 0 1 1 0-20ZM12 6v6l4 2",
    "Weekly": "M3 5h18v16H3ZM7 3v4M17 3v4M3 10h18M8 15h2M14 15h2"
}


def icon(name):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


def header(plan, updated, metadata):
    art = (HERE / "mascot.svg").read_text()
    nav = ''.join(f'<a href="#{anchor}">{icon(name)}{name}</a>'
                  for anchor, name in zip(ANCHORS, ICONS))
    return f"""<style>{(HERE / 'style.css').read_text()}</style></head><body><main>
<header><div><div class="brand"><span class="eyebrow">&gt;_ Usage report</span>
<span class="plan">{escape(plan)}</span></div>
<h1>{PRODUCT}</h1><div class="meta"><span class="stamp">Updated {escape(updated)}</span>
{escape(metadata)}</div></div>{art}</header>
<nav aria-label="Report sections">{nav}</nav>"""


def heading(anchor, title):
    number = ANCHORS.index(anchor) + 1
    return f'<section id="{anchor}"><h2><span class="index">{number:02d}</span>{escape(title)}</h2>'


def track(width):
    return f'<div class="track" aria-hidden="true"><i style="width:{width}"></i></div>'


PRODUCT = 'Antigravity'
ANCHORS = ('quota', 'changes', 'models', 'value', 'limits')


def pool(name, ratio, readings):
    meters = []
    for label, pct, width, amount, reset in readings:
        bar = track(width) if pct != 'N/A' else ''
        meters.append(f'<div><div class="meter-top">{icon(label)}<span class="period">{label}</span></div>'
                      f'<strong class="readout">{escape(pct)}</strong>{bar}'
                      f'<div class="amount">{escape(amount)}</div><div class="reset">{escape(reset)}</div></div>')
    return (f'<article class="meter"><div class="meter-head">{escape(name)}'
            f'<span class="badge">{escape(ratio)} ratio</span></div><div class="meters">{"".join(meters)}</div></article>')


def overview(pools, banner_cls, title, subtitle, notes):
    mark = {'banner-ok':'✓', 'banner-warn':'!'}.get(banner_cls, 'i')
    details = f'<details class="insight"><summary>Check details</summary><ul>{notes}</ul></details>' if notes else ''
    return (heading('quota', 'Quota left') + f'<div class="pools">{pools}</div>'
            f'<div class="banner {banner_cls}"><span class="signal" aria-hidden="true">{mark}</span><div>'
            f'<div class="banner-title">{escape(title)}</div><div class="kpi-sub">{escape(subtitle)}</div>{details}</div></div>')


SWATCHES = ('var(--primary)', 'var(--blue)', 'var(--lav)', 'var(--sun)', 'var(--pink)')


def hourly_rhythm(hours_counts, unit='calls'):
    """24-hour local activity bar chart + day vs late-night split."""
    total = sum(hours_counts)
    if total <= 0:
        return ''
    peak_h = max(range(24), key=lambda h: hours_counts[h])
    peak_v = hours_counts[peak_h]
    peak_pct = peak_v / total * 100.0
    day_v = sum(hours_counts[6:22])
    night_v = total - day_v
    day_pct = day_v / total * 100.0
    night_pct = 100.0 - day_pct
    bars = []
    for h in range(24):
        v = hours_counts[h]
        pct = 0.0 if v == 0 else max(7.0, v / max(1, peak_v) * 100.0)
        cls = 'hbar-fill hbar-peak' if h == peak_h else ('hbar-fill' if v > 0 else 'hbar-fill hbar-zero')
        lbl = f'{h:02d}' if h % 3 == 0 else ''
        bars.append(
            f'<div class="hbar-col" title="{h:02d}:00–{(h+1)%24:02d}:00 · {v:,} {escape(unit)} ({v/total*100:.1f}%)">'
            f'<div class="hbar-track"><div class="{cls}" style="height:{pct:.1f}%"></div></div>'
            f'<div class="hbar-lbl">{lbl}</div></div>'
        )
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>When you use it (24-hour rhythm)</strong>'
        f'<span class="pill pill-primary">Peak {peak_h:02d}:00 ({peak_pct:.0f}%)</span></div>'
        f'<div class="kpi-sub">Local clock · {total:,} timed {escape(unit)} · '
        f'Daytime (06–21): <strong>{day_pct:.0f}%</strong> · Late night (22–05): <strong>{night_pct:.0f}%</strong></div>'
        f'<div class="hbar-chart" role="img" aria-label="Hourly activity across 24 hours">{"".join(bars)}</div>'
        '<div class="split-row">'
        f'<div class="split-bar"><div class="split-day" style="width:{day_pct:.1f}%"></div>'
        f'<div class="split-night" style="width:{night_pct:.1f}%"></div></div>'
        f'<div class="legend"><span><span class="dot" style="background:var(--sun)"></span>Daytime {day_pct:.0f}% ({day_v:,})</span>'
        f'<span><span class="dot" style="background:var(--lav)"></span>Late night {night_pct:.0f}% ({night_v:,})</span></div>'
        '</div></div>'
    )


def model_mix_visual(items, total_cost, total_calls):
    """Model-neutral spend share bar + thinking vs visible output ratio bars."""
    priced = sorted((x for x in items if x[1] > 0), key=lambda x: (-x[1], -x[2]))
    if not priced or total_cost <= 0:
        return ''
    top = list(priced[:4])
    rest_cost = sum(x[1] for x in priced[4:])
    rest_calls = sum(x[2] for x in priced[4:])
    slices = [(n, c, k) for n, c, k, _, _ in top]
    if rest_cost > 0:
        slices.append((f'Other ({len(priced)-4})', rest_cost, rest_calls))
    segs = []
    leg = []
    for idx, (name, cost, calls) in enumerate(slices):
        pct = cost / max(1e-9, total_cost) * 100.0
        col = SWATCHES[idx % len(SWATCHES)]
        segs.append(f'<div style="width:{pct:.2f}%;background:{col}" title="{escape(name)}: ${cost:.2f} ({pct:.1f}%)"></div>')
        leg.append(
            f'<span><span class="dot" style="background:{col}"></span>'
            f'<strong>{escape(name)}</strong> · {pct:.1f}% (${cost:.2f} · {calls:,})</span>'
        )

    think_rows = []
    for name, _, _, th, vis in top:
        tot_out = th + vis
        if tot_out <= 0:
            continue
        th_pct = th / tot_out * 100.0
        vis_pct = 100.0 - th_pct
        think_rows.append(
            f'<div class="tbar-item"><div class="row-between kpi-sub">'
            f'<strong>{escape(name)}</strong>'
            f'<span>{th_pct:.0f}% thinking · {vis_pct:.0f}% visible</span></div>'
            f'<div class="stack-bar stack-sm">'
            f'<div style="width:{th_pct:.1f}%;background:var(--purple)"></div>'
            f'<div style="width:{vis_pct:.1f}%;background:var(--amber)"></div>'
            f'</div></div>'
        )
    think_block = ''
    if think_rows:
        think_block = (
            '<div class="viz-sub">'
            '<div class="row-between"><strong>Thinking vs. visible output (top models)</strong>'
            '<span class="kpi-sub">Hidden reasoning vs reply tokens</span></div>'
            f'{"".join(think_rows)}'
            '<div class="legend"><span><span class="dot" style="background:var(--purple)"></span>Hidden thinking</span>'
            '<span><span class="dot" style="background:var(--amber)"></span>Visible reply</span></div></div>'
        )
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Model spend share</strong>'
        f'<span class="pill pill-lav">{len(items)} models · {total_calls:,} calls</span></div>'
        f'<div class="stack-bar stack-lg">{"".join(segs)}</div>'
        f'<div class="legend">{"".join(leg)}</div>'
        f'{think_block}</div>'
    )


def cache_gauge(hit_pct, cost_paid, cost_uncached, saved):
    """Neobrutalist SVG cache hit donut + uncached vs paid cost comparison bars."""
    if cost_uncached <= 0 and hit_pct <= 0:
        return ''
    pct = max(0.0, min(100.0, hit_pct))
    r = 41
    circ = 2 * 3.14159265 * r
    dash = circ * pct / 100.0
    saved_pct = (saved / cost_uncached * 100.0) if cost_uncached > 0 else 0.0
    stretch = (cost_uncached / cost_paid) if cost_paid > 0 else 1.0
    paid_w = max(3.0, min(100.0, (cost_paid / cost_uncached * 100.0))) if cost_uncached > 0 else 100.0
    return (
        '<div class="cache-hero">'
        '<div class="donut-wrap" role="img" aria-label="Cache hit rate gauge">'
        '<svg viewBox="0 0 112 112" width="112" height="112">'
        '<circle cx="56" cy="56" r="41" fill="none" stroke="var(--wash)" stroke-width="14"/>'
        f'<circle cx="56" cy="56" r="41" fill="none" stroke="var(--mint)" stroke-width="14" '
        f'stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 56 56)"/>'
        '<circle cx="56" cy="56" r="48" fill="none" stroke="var(--line)" stroke-width="2.5"/>'
        '<circle cx="56" cy="56" r="34" fill="none" stroke="var(--line)" stroke-width="2.5"/>'
        f'<text x="56" y="54" text-anchor="middle" font-size="15.5" font-weight="900" fill="var(--ink)">{pct:.1f}%</text>'
        '<text x="56" y="67" text-anchor="middle" font-size="8" font-weight="800" fill="var(--muted)">CACHE HIT</text>'
        '</svg></div>'
        '<div class="cache-bars">'
        f'<div class="row-between"><strong>Cache savings impact</strong>'
        f'<span class="pill pill-sun">Saved {saved_pct:.0f}% · {stretch:.1f}× stretch</span></div>'
        f'<div class="row-between kpi-sub" style="margin-top:8px"><span>Without cache (100%)</span><strong>${cost_uncached:,.2f}</strong></div>'
        '<div class="stack-bar stack-sm"><div style="width:100%;background:var(--pink)"></div></div>'
        f'<div class="row-between kpi-sub"><span>Actual API value ({paid_w:.0f}%)</span><strong>${cost_paid:,.2f}</strong></div>'
        f'<div class="stack-bar stack-sm"><div style="width:{paid_w:.1f}%;background:var(--mint)"></div></div>'
        f'<div class="kpi-sub">Prompt caching avoided <strong>${saved:,.2f}</strong> in list API cost.</div>'
        '</div></div>'
    )


def cumulative_value_chart(day_costs, plan_cost=20.0):
    """Neobrutalist SVG cumulative API value curve vs subscription break-even line."""
    if len(day_costs) < 2:
        return ''
    cum = []
    running = 0.0
    break_day = None
    for day, cost in day_costs:
        running += max(0.0, float(cost))
        cum.append((day, running))
        if break_day is None and running >= plan_cost:
            break_day = day[5:]
    max_v = max(running * 1.12, plan_cost * 1.25, 1.0)
    w, h = 360, 165
    pl, pr, pt, pb = 46, 22, 16, 26
    pw, ph = w - pl - pr, h - pt - pb
    pts = []
    for i, (day, val) in enumerate(cum):
        x = pl + pw * i / max(1, len(cum) - 1)
        y = pt + ph * (1.0 - val / max_v)
        pts.append((x, y, day, val))
    poly_pts = ' '.join(f'{x:.1f},{y:.1f}' for x, y, _, _ in pts)
    area_pts = f'{pl:.1f},{pt+ph:.1f} ' + poly_pts + f' {pts[-1][0]:.1f},{pt+ph:.1f}'
    plan_y = pt + ph * (1.0 - plan_cost / max_v)
    y_ticks = [0.0, max_v / 2.0, max_v]
    grid_svg = []
    for tv in y_ticks:
        ty = pt + ph * (1.0 - tv / max_v)
        grid_svg.append(
            f'<line x1="{pl}" y1="{ty:.1f}" x2="{w-pr}" y2="{ty:.1f}" stroke="var(--muted)" stroke-opacity=".35" stroke-dasharray="3 3"/>'
            f'<text x="{pl-6}" y="{ty+3:.1f}" text-anchor="end" font-size="9.5" font-weight="700" fill="var(--muted)">${tv:.0f}</text>'
        )
    x_idxs = sorted({0, len(pts) // 2, len(pts) - 1})
    x_svg = [
        f'<text x="{pts[i][0]:.1f}" y="{h-7}" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--muted)">{escape(pts[i][2][5:])}</text>'
        for i in x_idxs
    ]
    dots_svg = [
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="var(--paper)" stroke="var(--ink)" stroke-width="2">'
        f'<title>{escape(day)}: ${val:.2f} cumulative</title></circle>'
        for x, y, day, val in pts
    ]
    mult = running / plan_cost
    badge = f'{mult:.1f}× ${plan_cost:g} plan' + (f' · broke even {break_day}' if break_day else f' · {mult*100:.0f}% of plan')
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Cumulative API value vs. $20/mo plan</strong>'
        f'<span class="pill pill-mint">{escape(badge)}</span></div>'
        f'<div class="kpi-sub">Total climbed to <strong>${running:,.2f}</strong> across {len(cum)} days on this phone.</div>'
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Cumulative API value over time">'
        f'{"".join(grid_svg)}'
        f'<polygon points="{area_pts}" fill="var(--primary)" fill-opacity=".32"/>'
        f'<line x1="{pl}" y1="{plan_y:.1f}" x2="{w-pr}" y2="{plan_y:.1f}" stroke="var(--ink)" stroke-width="1.8" stroke-dasharray="5 4"/>'
        f'<rect x="{pl+5}" y="{max(pt+2, plan_y-14):.1f}" width="60" height="14" rx="2" fill="var(--sun)" stroke="#141412" stroke-width="1.4"/>'
        f'<text x="{pl+35}" y="{max(pt+12, plan_y-4):.1f}" text-anchor="middle" font-size="8.5" font-weight="900" fill="#141412">${plan_cost:g} PLAN</text>'
        f'<polyline points="{poly_pts}" fill="none" stroke="var(--ink)" stroke-width="2.6" stroke-linejoin="round"/>'
        f'{"".join(dots_svg)}{"".join(x_svg)}</svg></div>'
    )

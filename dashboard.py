"""Self-contained, offline HTML for the usage report."""
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCT = 'Antigravity'
ANCHORS = ('quota', 'changes', 'models', 'value', 'limits')
TAB_IDS = ('t-overview', 't-week', 't-models', 't-value', 't-limits')
ICONS = {
    "Overview": "M3 18a10 10 0 1 1 18 0H3ZM12 14l5-6M12 14h.01",
    "Week": "M2 12h5l3-9 4 18 3-9h5",
    "Models": "M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5",
    "Cache": "M12 2v20M17 6H9a3 3 0 0 0 0 6h6a3 3 0 0 1 0 6H6",
    "Limits": "M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v6l4 2",
}
NAV_LABELS = ("Overview", "Week", "Models", "Cache", "Limits")


def icon(name):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


def header(plan, updated, metadata):
    art = (HERE / "mascot.svg").read_text()
    radios = ''.join(
        f'<input type="radio" name="tab" id="{tid}" class="sr-only"{" checked" if i == 0 else ""}>'
        for i, tid in enumerate(TAB_IDS + ('t-all',))
    )
    nav = ''.join(
        f'<label for="{tid}">{icon(name)}<span>{name}</span></label>'
        for tid, name in zip(TAB_IDS, NAV_LABELS)
    )
    return f"""<style>{(HERE / 'style.css').read_text()}</style></head><body><main>
{radios}
<header class="hero"><div><div class="brand"><span class="eyebrow">&gt;_ Usage</span>
<span class="plan">{escape(plan)}</span>
<label for="t-all" class="all-btn" title="Show all 5 sections on one page">⊞ All</label></div>
<h1>{PRODUCT}</h1><div class="meta"><span class="stamp">Updated {escape(updated)}</span> · {escape(metadata)}</div></div>
<div class="hero-art">{art}</div></header>
<nav class="tabs" aria-label="Report sections">{nav}</nav>"""


def heading(anchor, title):
    number = ANCHORS.index(anchor) + 1
    return f'<section id="{anchor}"><h2><span class="index">{number:02d}</span>{escape(title)}</h2>'


def overview(banner_cls, title, subtitle, notes, heading_title='Overview'):
    mark = {'banner-ok':'✓', 'banner-warn':'!'}.get(banner_cls, 'i')
    details = f'<details class="insight"><summary>Check details</summary><ul>{notes}</ul></details>' if notes else ''
    return (heading('quota', heading_title) +
            f'<div class="banner {banner_cls}"><span class="signal" aria-hidden="true">{mark}</span><div>'
            f'<div class="banner-title">{escape(title)}</div><div class="kpi-sub">{escape(subtitle)}</div>{details}</div></div>')


def _fmt_usd(v):
    if v < 0.01:
        return '<$0.01'
    return f'${v:.2f}'


def _fmt_fit(n):
    if n >= 10:
        return f'~{round(n):,}'
    if n >= 1:
        return f'~{n:.1f}'
    return f'{n:.2f}'


def _fmt_tok(n):
    if n >= 1e9:
        return f'{n/1e9:.2f}B'
    if n >= 1e6:
        return f'{n/1e6:.2f}M'
    if n >= 1e3:
        return f'{n/1e3:.1f}K'
    return f'{int(n)}'


def weekly_visual(week_viz):
    """Clean visual side-by-side comparison of this week vs. prior week."""
    if not week_viz or not week_viz.get("complete"):
        return '<p class="kpi-sub">Two full weeks of local history are needed to compare week-over-week changes.</p>'
    pools = week_viz.get("pools") or []
    if not pools:
        return '<p class="kpi-sub">No calls recorded in the last two weeks.</p>'
    cards = []
    takeaways = []
    for item in pools:
        label = item["label"]
        a, b = item["prior"], item["recent"]
        old_c, new_c = a["cost"], b["cost"]
        mx = max(old_c, new_c, 0.01)
        w_old = max(4.0, old_c / mx * 100.0) if old_c > 0 else 0.0
        w_new = max(4.0, new_c / mx * 100.0) if new_c > 0 else 0.0
        if old_c > 0:
            pct = (new_c / old_c - 1.0) * 100.0
            if abs(pct) < 3:
                pill_cls, pill_txt = 'pill-sun', 'Steady'
            elif pct > 0:
                pill_cls, pill_txt = 'pill-primary', f'+{pct:.0f}%'
            else:
                pill_cls, pill_txt = 'pill-mint', f'{pct:.0f}%'
        else:
            pill_cls, pill_txt = 'pill-lav', 'New'
        bar_col = 'var(--primary)' if item["pool"] == "gemini" else 'var(--lav)'
        avg_old = old_c / a["calls"] if a["calls"] else None
        avg_new = new_c / b["calls"] if b["calls"] else None
        avg_old_s = f'${avg_old:.3f}' if avg_old is not None else '—'
        avg_new_s = f'${avg_new:.3f}' if avg_new is not None else '—'
        c_old_s = f'{a["cache_hit_pct"]:.1f}%' if a["calls"] else '—'
        c_new_s = f'{b["cache_hit_pct"]:.1f}%' if b["calls"] else '—'
        cards.append(
            '<div class="wk-card">'
            f'<div class="row-between"><strong>{escape(label)}</strong>'
            f'<span class="pill {pill_cls}">{escape(pill_txt)}</span></div>'
            '<div class="wk-bars">'
            f'<div class="wk-row"><span>Prior 7d</span><div class="stack-bar stack-sm"><div style="width:{w_old:.1f}%;background:var(--blue)"></div></div><strong>${old_c:.2f}</strong></div>'
            f'<div class="wk-row"><span>Last 7d</span><div class="stack-bar stack-sm"><div style="width:{w_new:.1f}%;background:{bar_col}"></div></div><strong>${new_c:.2f}</strong></div>'
            '</div>'
            '<div class="wk-meta">'
            f'<span>Calls: <strong>{a["calls"]:,} → {b["calls"]:,}</strong></span>'
            f'<span>Avg/call: <strong>{avg_old_s} → {avg_new_s}</strong></span>'
            f'<span>Cache: <strong>{c_old_s} → {c_new_s}</strong></span>'
            '</div></div>'
        )
        if a["calls"] and b["calls"]:
            call_p = (b["calls"] / a["calls"] - 1.0) * 100.0
            avg_p = (avg_new / avg_old - 1.0) * 100.0 if avg_old else 0.0
            bits = []
            if abs(call_p) >= 5:
                bits.append(f'{"more" if call_p > 0 else "fewer"} calls ({call_p:+.0f}%)')
            if abs(avg_p) >= 5:
                bits.append(f'{"heavier" if avg_p > 0 else "lighter"} calls ({avg_p:+.0f}% avg cost)')
            cd = b["cache_hit_pct"] - a["cache_hit_pct"]
            if cd >= 1.5:
                bits.append(f'better caching ({b["cache_hit_pct"]:.1f}%)')
            elif cd <= -1.5:
                bits.append(f'lower caching ({b["cache_hit_pct"]:.1f}%)')
            if bits:
                takeaways.append(f'<strong>{escape(label)}:</strong> ' + ', '.join(bits))
    note = ('<p class="kpi-sub wk-note">' + ' · '.join(takeaways) + '.</p>') if takeaways else ''
    grid_cls = 'wk-grid wk-grid-one' if len(cards) == 1 else 'wk-grid'
    return f'<div class="{grid_cls}">{"".join(cards)}</div>{note}'


def chat_fit_visual(chat_fit):
    """Visual showing how many typical, heavy, and biggest chats fit in 5h & weekly limits."""
    if not chat_fit or not chat_fit.get("tiers"):
        return ''
    accents = ('var(--mint)', 'var(--sun)', 'var(--lav)')
    tiles = []
    for idx, t in enumerate(chat_fit["tiers"]):
        tiles.append(
            f'<div class="fit-tile" style="border-top:6px solid {accents[idx % len(accents)]}">'
            f'<div class="row-between"><span class="kpi-lbl">{escape(t["label"])}</span>'
            f'<span class="kpi-sub">{_fmt_usd(t["cost"])}</span></div>'
            f'<div class="fit-nums"><div><strong>{_fmt_fit(t["fit_5h"])}</strong><span>per 5h</span></div>'
            f'<div><strong>{_fmt_fit(t["fit_wk"])}</strong><span>per week</span></div></div>'
            f'<div class="kpi-sub">Your {escape(t["sub"])} Gemini chat</div></div>'
        )
    g5, gw = chat_fit["g5"], chat_fit["gw"]
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>How many chats fit in one limit?</strong>'
        f'<span class="pill pill-mint">{chat_fit["chat_count"]:,} Gemini chats</span></div>'
        f'<div class="kpi-sub">Based on your real multi-turn Gemini chats against your ${g5:g} 5h and ${gw:g} weekly limits.</div>'
        f'<div class="fit-grid">{"".join(tiles)}</div></div>'
    )


def cache_upside_visual(upside, switch_note=''):
    """Cache hit donut + realistic upside ladder + uncached input breakdown."""
    if not upside or not upside.get("rows"):
        return ''
    pct = max(0.0, min(100.0, upside["cur_hit"]))
    r = 41
    circ = 2 * 3.14159265 * r
    dash = circ * pct / 100.0
    rows = upside["rows"]
    max_cost = max(x["cost"] for x in rows) or 1.0
    best_target = upside.get("best_target")
    best_stretch = upside.get("best_stretch", 1.0)
    pill_txt = f'Up to {best_stretch:.2f}× at {best_target:.0f}%' if best_target else 'Already near ceiling'
    bar_colors = ('var(--primary)', 'var(--sun)', 'var(--blue)', 'var(--mint)')
    ladder = []
    for idx, row in enumerate(rows):
        w = max(8.0, min(100.0, row["cost"] / max_cost * 100.0))
        col = bar_colors[idx % len(bar_colors)]
        if row["current"]:
            tag = '<strong>1.00×</strong> (now)'
        else:
            tag = f'<strong>{row["stretch"]:.2f}×</strong> · feels like ${row["eff_5h"]:.0f}/5h · ${row["eff_wk"]:.0f}/wk'
        ladder.append(
            f'<div class="up-row{" up-now" if row["current"] else ""}">'
            f'<div class="row-between kpi-sub"><strong>{escape(row["label"])}</strong>'
            f'<span>${row["cost"]:,.2f} · {tag}</span></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{w:.1f}%;background:{col}"></div></div></div>'
        )

    best_note = ''
    if upside.get("best_chat_hit"):
        best_note = f' Your best long chats already hit <strong>{upside["best_chat_hit"]:.1f}%</strong>.'

    miss_block = ''
    parts = upside.get("miss_parts") or []
    if parts:
        miss_cols = {
            "new_turn": "var(--blue)",
            "cold_break": "var(--sun)",
            "first_turn": "var(--lav)",
            "model_switch": "var(--pink)",
        }
        segs = ''.join(
            f'<div style="width:{p["pct"]:.2f}%;background:{miss_cols.get(p["key"], "var(--wash)")}" '
            f'title="{escape(p["label"])}: {p["pct"]:.1f}% ({_fmt_tok(p["tokens"])})"></div>'
            for p in parts
        )
        leg = ''.join(
            f'<span><span class="dot" style="background:{miss_cols.get(p["key"], "var(--wash)")}"></span>'
            f'{escape(p["label"])}: <strong>{p["pct"]:.0f}%</strong> ({_fmt_tok(p["tokens"])})</span>'
            for p in parts
        )
        rem_pct = max(0.0, 100.0 - pct)
        extra = f'<div class="kpi-sub" style="margin-top:6px">{escape(switch_note)}</div>' if switch_note else ''
        miss_block = (
            '<div class="viz-sub">'
            f'<div class="row-between"><strong>Where your remaining {rem_pct:.1f}% uncached input comes from</strong></div>'
            f'<div class="stack-bar">{segs}</div>'
            f'<div class="legend">{leg}</div>{extra}</div>'
        )

    return (
        '<div class="cache-hero">'
        '<div class="donut-wrap" role="img" aria-label="Input cache hit rate gauge">'
        '<svg viewBox="0 0 112 112" width="112" height="112">'
        '<circle cx="56" cy="56" r="41" fill="none" stroke="var(--wash)" stroke-width="14"/>'
        f'<circle cx="56" cy="56" r="41" fill="none" stroke="var(--mint)" stroke-width="14" '
        f'stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 56 56)"/>'
        '<circle cx="56" cy="56" r="48" fill="none" stroke="var(--line)" stroke-width="2.5"/>'
        '<circle cx="56" cy="56" r="34" fill="none" stroke="var(--line)" stroke-width="2.5"/>'
        f'<text x="56" y="54" text-anchor="middle" font-size="15.5" font-weight="900" fill="var(--ink)">{pct:.1f}%</text>'
        '<text x="56" y="67" text-anchor="middle" font-size="7.5" font-weight="800" fill="var(--muted)">INPUT CACHE</text>'
        '</svg></div>'
        '<div class="cache-bars">'
        '<div class="row-between"><strong>How far better caching stretches your quota</strong>'
        f'<span class="pill pill-mint">{escape(pill_txt)}</span></div>'
        f'<div class="kpi-sub" style="margin-bottom:8px">Same chats &amp; replies — higher caching shrinks cost and makes your 5h/weekly cap go further.{best_note}</div>'
        f'{"".join(ladder)}'
        '</div></div>'
        f'{miss_block}'
    )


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
        f'<div class="kpi-sub">Local clock · {total:,} timed {escape(unit)}</div>'
        f'<div class="hbar-chart" role="img" aria-label="Hourly activity across 24 hours">{"".join(bars)}</div>'
        '<div class="split-row">'
        f'<div class="split-bar"><div class="split-day" style="width:{day_pct:.1f}%"></div>'
        f'<div class="split-night" style="width:{night_pct:.1f}%"></div></div>'
        f'<div class="legend"><span><span class="dot" style="background:var(--sun)"></span>Daytime (06–21) {day_pct:.0f}% ({day_v:,})</span>'
        f'<span><span class="dot" style="background:var(--lav)"></span>Late night (22–05) {night_pct:.0f}% ({night_v:,})</span></div>'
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

"""Self-contained, offline Color Sketchbook × Neobrutalism HTML for the usage report."""
import math
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCT = 'Antigravity'
ANCHORS = ('quota', 'changes', 'models', 'value', 'speed', 'tools', 'limits')
TAB_IDS = ('t-overview', 't-week', 't-models', 't-value', 't-speed', 't-tools', 't-limits')
ICONS = {
    "Overview": "M3 18a10 10 0 1 1 18 0H3ZM12 14l5-6M12 14h.01",
    "Week": "M2 12h5l3-9 4 18 3-9h5",
    "Models": "M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5",
    "Cache": "M4 6c0 1.7 3.6 3 8 3s8-1.3 8-3-3.6-3-8-3-8 1.3-8 3ZM4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
    "Speed": "M13 2 3 14h7l-1 8 10-12h-7l1-8Z",
    "Tools": "M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76Z",
    "Limits": "M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v6l4 2",
    "Pace": "M4 19h16M7 15v-4M12 15V7M17 15v-6",
    "Clock": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 6v6l4 2",
    "Chat": "M4 5h16v11H8l-4 4V5Z",
    "Check": "M20 6 9 17l-5-5",
    "Shield": "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z",
    "Book": "M4 19.5A2.5 2.5 0 0 1 6.5 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z",
}
NAV_LABELS = ("Overview", "Week", "Models", "Cache", "Speed", "Tools", "Limits")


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
    + _hatch_pattern("hatch-mint", "var(--mint)", "var(--border-ink)", ".18", "45")
    + _hatch_pattern("hatch-amber", "var(--amber)", "var(--border-ink)", ".20", "-45")
    + _hatch_pattern("hatch-lav", "var(--lav)", "var(--border-ink)", ".18", "45")
    + _hatch_pattern("hatch-coral", "var(--primary)", "var(--border-ink)", ".20", "-45")
    + _hatch_pattern("hatch-prior", "var(--bar-prior)", "var(--border-ink)", ".22", "-45")
    + _hatch_pattern("hatch-empty", "var(--wash)", "var(--border-ink)", ".14", "45")
    + _hatch_pattern("area-blue", "var(--tint-blue)", "var(--blue)", ".38", "45")
    + _hatch_pattern("area-amber", "var(--tint-sun)", "var(--amber)", ".42", "-45")
    + '</defs></svg>'
)


def icon(name):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


def _mini_star(cx, cy, r=4.6, fill="var(--sun)"):
    pts = []
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.44
        pts.append(f'{cx + rad * math.cos(ang):.1f},{cy + rad * math.sin(ang):.1f}')
    return f'<polygon points="{" ".join(pts)}" fill="{fill}" stroke="var(--border-ink)" stroke-width="1.2" stroke-linejoin="round"/>'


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
    return f"""<style>{(HERE / 'style.css').read_text()}</style></head><body>
<input type="checkbox" id="theme-flip" class="sr-only">
<div class="page"><main>
{CHART_DEFS}{radios}
<header class="hero">
  <div class="hero-left">
    <div class="hero-art">{art}</div>
    <div class="hero-copy">
      <div class="brand">
        <span class="eyebrow">{PRODUCT}</span>
        <h1>{PRODUCT} Usage</h1>
        <span class="plan">{escape(plan)}</span>
      </div>
      <div class="meta"><span class="stamp">Updated {escape(updated)}</span> · {escape(metadata)}</div>
    </div>
  </div>
  <div class="hero-actions">
    <label for="t-all" class="all-btn" title="Show all 7 sections on one page">⊞ All</label>
    <label for="theme-flip" class="theme-btn" title="Switch between light and dark theme" aria-label="Switch theme">◐ Theme</label>
  </div>
</header>
<nav class="tabs" aria-label="Report sections"><div class="tabs-rail">{nav}</div></nav>"""


def heading(anchor, title):
    number = ANCHORS.index(anchor) + 1
    return f'<section id="{anchor}"><h2><span class="index">{number:02d}</span>{escape(title)}</h2>'


def overview(banner_cls, title, subtitle, notes, heading_title='Overview'):
    """Open status banner — headline, explanation, and notes visible with zero collapsibles."""
    mark = {'banner-ok': '✓', 'banner-warn': '!'}.get(banner_cls, 'i')
    detail = f'<p class="banner-sub">{escape(subtitle)}</p>' if subtitle else ''
    notes_html = f'<ul class="banner-notes">{notes}</ul>' if notes else ''
    signal = f'<span class="signal" aria-hidden="true">{mark}</span>'
    return (heading('quota', heading_title) +
            f'<div class="banner {banner_cls}">'
            f'<div class="banner-head">{signal}<span>{escape(title)}</span></div>'
            f'{detail}{notes_html}</div>')


def _week_bars(days):
    """Hand-sketched SVG grouped bar chart pairing last 7 rolling 24h windows with prior week."""
    if not days:
        return ''
    high = max(max(a, b or 0) for _, a, b in days)
    if not high:
        return ''
    paired = days[0][2] is not None
    w, h = 420, 152
    pl, pr, pt, pb = 14, 14, 24, 24
    pw, ph = w - pl - pr, h - pt - pb
    step = pw / len(days)
    bar_w = min(19.0, step * (0.34 if paired else 0.56))
    grid = []
    for frac in (0.33, 0.66, 1.0):
        gy = pt + ph * (1.0 - frac)
        grid.append(f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="var(--line)" stroke-width="1.2" stroke-dasharray="4 4"/>')

    peak_idx = max(range(len(days)), key=lambda i: days[i][1])
    shapes = []
    for i, (label, current, prior) in enumerate(days):
        cx = pl + step * (i + 0.5)
        desc = [label]
        if paired:
            desc.append(f'prior ${prior:.2f}')
            desc.append(f'current ${current:.2f}')
            px = cx - bar_w - 1.5
            qx = cx + 1.5
            if prior > 0:
                ph_p = max(4.0, (prior / high) * ph)
                py_p = pt + ph - ph_p
                shapes.append(
                    f'<rect x="{px:.1f}" y="{py_p:.1f}" width="{bar_w:.1f}" height="{ph_p:.1f}" rx="3.5" '
                    f'fill="url(#hatch-prior)" stroke="var(--border-ink)" stroke-width="1.5">'
                    f'<title>{escape(label)} prior: ${prior:.2f}</title></rect>'
                )
        else:
            desc.append(f'current ${current:.2f}')
            qx = cx - bar_w / 2.0

        fill_cur = "url(#hatch-coral)" if (i == peak_idx and current > 0) else "url(#hatch-blue)"
        if current > 0:
            bh = max(4.0, (current / high) * ph)
            by = pt + ph - bh
            # Hard offset comic shadow behind the active bar
            shapes.append(f'<rect x="{qx+1.6:.1f}" y="{by+1.6:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3.5" fill="var(--shadow-ink)" opacity=".18"/>')
            shapes.append(
                f'<rect x="{qx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3.5" '
                f'fill="{fill_cur}" stroke="var(--border-ink)" stroke-width="1.7">'
                f'<title>{escape(", ".join(desc))}</title></rect>'
            )
            lbl_y = max(12.0, by - 5.0)
        else:
            lbl_y = pt + ph - 5.0
        amt = f'${current:.0f}' if current >= 1 else ('&lt;$1' if current else '$0')
        shapes.append(
            f'<text x="{cx:.1f}" y="{lbl_y:.1f}" text-anchor="middle" font-size="9" font-weight="850" fill="var(--ink)">{amt}</text>'
            f'<text x="{cx:.1f}" y="{h-7}" text-anchor="middle" font-size="9.5" font-weight="800" fill="var(--muted)">{escape(label)}</text>'
        )

    base = f'<path d="M{pl-2} {pt+ph:.1f} H{w-pr+2}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
    total = sum(a for _, a, _ in days)
    share = sum(sorted((a for _, a, _ in days), reverse=True)[:2]) / total if total else 0
    if sum(a > 0 for _, a, _ in days) == 1:
        right_note = 'All usage in 1 day'
    elif total:
        right_note = f'Top 2 days = <strong>{share:.0%}</strong>'
    else:
        right_note = 'No calls in 7 days'
    prior_key = '<span><i class="prior"></i>Prior 7d</span>' if paired else ''
    return (
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Last 7 days rolling 24h API value bars">'
        f'{"".join(grid)}{"".join(shapes)}{base}</svg>'
        f'<div class="pulse-key">{prior_key}<span><i class="current"></i>Last 7d</span>'
        f'<span class="leg-right">{right_note}</span></div>'
        '<div class="kpi-sub">Rolling 24h windows ending at refresh time (peak day highlighted in coral).</div>'
    )


def week_pattern(week):
    current, prior = week["totals"], week["before"]
    label = "Last 7 days" if week["full_week"] else "History so far"
    delta = ''
    story = ''
    if prior and prior["cost"] > 0:
        change = current["cost"]/prior["cost"] - 1
        delta_cls = "pill-primary" if change > 0 else "pill-mint"
        delta = f'<span class="pill {delta_cls}">{change:+.1%} vs prior 7d</span>'
        impact = week["impact"]
        if impact:
            other = impact["rest_after"] - impact["rest_before"]
            verb = "rose" if change > 0 else "fell"
            headline = f'One chat drove the {"rise" if change > 0 else "drop"}' if change*other < 0 else 'One chat stood out'
            chat = (f'It added ${impact["after"]:.2f} this week.' if not impact["before"] else
                    f'Its API value {verb} from ${impact["before"]:.2f} to ${impact["after"]:.2f}.')
            story = (f'<strong>{headline}</strong><p>{chat} All other usage went from ${impact["rest_before"]:.2f} '
                     f'to ${impact["rest_after"]:.2f}.</p>')
        elif prior["calls"] and current["calls"]:
            calls = current["calls"]/prior["calls"]
            avg = (1 + change)/calls - 1
            story = (f'<strong>What changed?</strong><p>Calls {calls-1:+.0%} · API value per call {avg:+.0%}. '
                     f'Input cache hits went from {prior["cache_hit_pct"]:.1f}% to {current["cache_hit_pct"]:.1f}%.</p>')
    if not story and current["calls"]:
        story = (f'<strong>{current["cache_hit_pct"]:.1f}% of input came from cache</strong>'
                 f'<p>That reduced estimated API value by ${current["cache_saved"]:,.2f} versus fresh input.</p>')
    if not current["calls"]:
        story = 'No recorded calls during this period.'
    elif week["excluded"]:
        story += '<p>Some prices or times are estimates. Comparisons are limited.</p>'
    return (f'<div class="card pulse"><div class="row-between"><span class="kpi-lbl">{label} · API value</span>{delta}</div>'
            f'<div class="pulse-total">${current["cost"]:,.2f}</div>'
            f'<div class="pulse-volume">{_fmt_tok(current["total"])} tokens · {current["calls"]:,} calls</div>'
            f'<div class="pulse-story">{story}</div>{_week_bars(week["days"])}</div>')


def week_limits(week):
    if not week["pools"]:
        return ''
    groups = []
    for pool in week["pools"]:
        rows = []
        for label, value, ref, color in (
            ("Busiest 5h", pool["burst"], pool["short"], "blue"),
            ("7 days" if week["full_week"] else "So far", pool["cost"], pool["weekly"], "lav"),
        ):
            pct = value/ref
            rows.append(f'<div class="pace-line"><strong>{label}</strong><span>${value:.2f} / ${ref:g}</span>'
                        f'<b>{pct:.1%}</b></div><div class="stack-bar stack-sm">'
                        f'<div style="width:{min(1, pct):.2%};background:var(--{color})"></div></div>')
        groups.append(f'<div class="pace-pool"><strong>{escape(pool["name"])}</strong>{"".join(rows)}</div>')
    top = week["pools"][0]
    short = top["burst"]/top["short"] >= top["cost"]/top["weekly"]
    amount, limit = (top["burst"], top["short"]) if short else (top["cost"], top["weekly"])
    gap = limit - amount
    if gap < -0.005:
        headline = (f'{escape(top["name"])} rolling {"5‑hour" if short else "7-day"} total was '
                    f'${abs(gap):.2f} above the reference (crossed a reset).'
                    if week["full_week"] and not week["excluded"] else 'Based on the available timed, priced calls.')
    else:
        distance = f'${gap:.2f} below' if gap >= 0.005 else 'right at'
        headline = (f'{escape(top["name"])} was {distance} the {"5‑hour" if short else "weekly"} reference.'
                    if week["full_week"] and not week["excluded"] else 'Based on the available timed, priced calls.')
    caveat = f' Excluded {week["excluded"]:,} calls missing times or prices.' if week["excluded"] else ''
    return ('<div class="card pace"><div class="kpi-lbl">Recent pace · up to 7 days</div>'
            f'<h3>{headline}</h3>{"".join(groups)}'
            f'<p class="kpi-sub">Local API value vs. reference limits. Rolling windows can cross resets.{caveat}</p></div>')


def model_snapshot(week, changes):
    name = week["top"]
    if not name:
        return ''
    share = week["count"]/week["totals"]["calls"]
    data = next(((a, b) for model, a, b in changes if model == name), None)
    rows = []
    insight = ''
    if data and week["before"]:
        a, b = data
        if a["wait"] and b["wait"] and a["total"]:
            size = (b["total"]/b["calls"]) / (a["total"]/a["calls"]) - 1
            wait = b["wait"] - a["wait"]
            if abs(size) >= .10 and abs(wait) >= .1:
                insight = (f'<p>Calls averaged <strong>{abs(size):.0%} {"more" if size > 0 else "fewer"} tokens</strong>. '
                           f'The median wait {"rose" if wait > 0 else "fell"} by <strong>{abs(wait):.2f}s</strong>.</p>')
        for key, label, unit, digits in (("wait", "Start wait", "s", 2), ("speed", "Tokens/sec", "", 0),
                                         ("tools", "Tools/turn", "", 2), ("cache_hit_pct", "Input cached", "%", 1)):
            x, y = a[key], b[key]
            if x is None or y is None:
                continue
            rows.append(f'<div><span>{label}</span><b>{x:.{digits}f}{unit} → {y:.{digits}f}{unit}</b></div>')
    comparisons = ('<p class="kpi-sub">Prior week → last 7 days · tasks and chat sizes vary.</p>'
                   f'<div class="quick-stats">{"".join(rows)}</div>') if rows else ''
    return ('<div class="card focus-model"><div class="kpi-lbl">Most used · last 7 days</div>'
            f'<h3>{escape(name)}</h3><strong>{week["count"]:,} calls · {share:.0%} of all calls</strong>'
            f'{insight}{comparisons}</div>')


def _quota_dial_svg(frac, color_var, hatch_id):
    """Crisp Neobrutalist semi-circle SVG gauge with hatched empty track and bold ink strokes."""
    r = 40.0
    cx, cy = 54.0, 52.0
    arc_len = math.pi * r
    dash = arc_len * max(0.0, min(1.0, frac))
    d = f'M {cx - r:.1f} {cy:.1f} A {r:.1f} {r:.1f} 0 0 1 {cx + r:.1f} {cy:.1f}'
    pct = frac * 100.0
    return (
        '<svg class="dial-svg" viewBox="0 0 108 66" role="img" aria-hidden="true">'
        f'<path d="{d}" fill="none" stroke="var(--border-ink)" stroke-width="15" stroke-linecap="round"/>'
        f'<path d="{d}" fill="none" stroke="url(#{hatch_id})" stroke-width="11" stroke-linecap="round"/>'
        f'<path d="{d}" fill="none" stroke="var(--{color_var})" stroke-width="11" stroke-linecap="round" '
        f'stroke-dasharray="{dash:.2f} {arc_len:.2f}"/>'
        f'<text x="{cx:.0f}" y="{cy - 4:.0f}" text-anchor="middle" font-size="16" font-weight="900" fill="var(--ink)">{pct:.1f}%</text>'
        f'<text x="{cx:.0f}" y="{cy + 9:.0f}" text-anchor="middle" font-size="7.5" font-weight="800" fill="var(--muted)">LEFT</text>'
        '</svg>'
    )


def live_quota_card(live_quota):
    """Live remaining 5h & weekly quota shown as bold hand-sketched SVG radial dials."""
    if not live_quota:
        return ''
    if not live_quota.get("ok"):
        if live_quota.get("reason") == "schema":
            return (
                '<div class="card live-quota">'
                '<div class="row-between"><span class="kpi-lbl">Live quota left</span>'
                '<span class="pill pill-primary">Format changed</span></div>'
                '<h3>Live quota bucket names changed</h3>'
                '<p class="kpi-sub"><code>agy usage --json</code> succeeded with a new format — update <code>check_usage.py</code>.</p></div>'
            )
        return (
            '<div class="card live-quota">'
            '<div class="row-between"><span class="kpi-lbl">Live quota left</span>'
            '<span class="pill pill-sun">Unavailable</span></div>'
            '<h3>Live quota couldn’t be read</h3>'
            '<p class="kpi-sub">Run <code>agy usage</code> when online to check live % remaining and reset timers.</p></div>'
        )
    pools = live_quota.get("pools") or ()
    if not pools:
        return ''
    groups = []
    lowest = None
    for pool in pools:
        dials = []
        for label, short_lbl, rem, reset in (
            ("5-hour", "5h", pool.get("rem_5h"), pool.get("reset_5h") or "—"),
            ("Weekly", "weekly", pool.get("rem_weekly"), pool.get("reset_weekly") or "—"),
        ):
            if rem is None:
                continue
            frac = max(0.0, min(1.0, float(rem)))
            if lowest is None or frac < lowest[0]:
                lowest = (frac, pool["name"], short_lbl, reset)
            color = "mint" if frac >= 0.50 else ("amber" if frac >= 0.20 else "primary")
            dials.append(
                f'<div class="dial-box" role="img" aria-label="{escape(pool["name"])} {label}: {frac*100:.1f}% left, {escape(reset)}">'
                f'{_quota_dial_svg(frac, color, "hatch-empty")}'
                f'<div class="dial-lbl">{label}</div>'
                f'<div class="dial-reset">{escape(reset)}</div></div>'
            )
        if dials:
            groups.append(
                f'<div class="pace-pool"><div class="pool-head"><strong>{escape(pool["name"])}</strong>'
                f'<span class="tag">{len(dials)} {"meter" if len(dials) == 1 else "meters"}</span></div>'
                f'<div class="dial-grid">{"".join(dials)}</div></div>'
            )
    if not groups:
        return ''
    if lowest and lowest[0] >= 0.80:
        headline = 'Plenty of live quota left across pools.'
        pill_cls, pill_txt, tone_cls = 'pill-mint', 'Plenty left', 'tone-mint'
    elif lowest:
        low_pct = lowest[0] * 100.0
        headline = f'{escape(lowest[1])} is lowest: {low_pct:.1f}% left ({lowest[2]}).'
        pill_cls = 'pill-mint' if low_pct >= 50 else ('pill-sun' if low_pct >= 20 else 'pill-primary')
        tone_cls = 'tone-mint' if low_pct >= 50 else ('tone-amber' if low_pct >= 20 else 'tone-primary')
        pill_txt = f'{low_pct:.1f}% lowest'
    else:
        headline = 'Live quota snapshot.'
        pill_cls, pill_txt, tone_cls = 'pill-blue', 'Live', 'tone-blue'
    return (
        f'<div class="card live-quota {tone_cls}">'
        f'<div class="row-between"><span class="kpi-lbl">Live quota left · now</span>'
        f'<span class="pill {pill_cls}">{pill_txt}</span></div>'
        f'<h3>{headline}</h3>{"".join(groups)}'
        '<p class="kpi-sub">Dials show live % remaining at last refresh (with reset times).</p></div>'
    )


def tokens_card(stats, week=None):
    """Overview card highlighting raw token volume and token-type mix."""
    if not stats or not stats.get("calls") or not stats.get("total"):
        return ''
    total = max(1, int(stats["total"]))
    cache_read = int(stats.get("cache_read", 0))
    fresh_in = int(stats.get("fresh_in", 0))
    thinking = int(stats.get("thinking", 0))
    visible = int(stats.get("visible", 0))
    avg_tok = total / stats["calls"]
    w_tok = week.get("totals", {}).get("total", 0) if week else 0
    pill = f'{_fmt_tok(w_tok)} in 7d' if w_tok else f'{stats["calls"]:,} calls'
    segs = ''.join(
        f'<div class="{cls}" style="width:{cnt/total*100:.2f}%" title="{lbl}: {_fmt_tok(cnt)} ({cnt/total*100:.1f}%)"></div>'
        for cls, lbl, cnt in (
            ("seg-cache", "Cached input", cache_read),
            ("seg-fresh", "New input", fresh_in),
            ("seg-think", "Hidden thinking", thinking),
            ("seg-vis", "Visible reply", visible),
        ) if cnt > 0
    )
    tiles = ''.join(
        f'<div><span><i class="dot" style="background:{col}"></i>{lbl}</span>'
        f'<b>{_fmt_tok(cnt)} <small>{cnt/total*100:.1f}%</small></b></div>'
        for lbl, cnt, col in (
            ("Cached input", cache_read, "var(--mint)"),
            ("New input", fresh_in, "var(--blue)"),
            ("Thinking", thinking, "var(--purple)"),
            ("Visible reply", visible, "var(--amber)"),
        )
    )
    tot_out = thinking + visible
    out_note = (f' · <strong>{thinking/tot_out:.0%}</strong> of output was thinking.'
                if tot_out > 0 else '.')
    return (
        '<div class="card token-mix">'
        '<div class="kpi-lbl">Tokens processed · all time</div>'
        f'<div class="row-between"><strong class="plan-amount">{_fmt_tok(total)} <span class="unit-sm">tokens</span></strong>'
        f'<span class="pill pill-sun">{escape(pill)}</span></div>'
        f'<p class="kpi-sub"><strong>{stats["calls"]:,} calls</strong> · avg <strong>{_fmt_tok(avg_tok)}</strong> tokens/call</p>'
        f'<div class="stack-bar">{segs}</div>'
        f'<div class="quick-stats">{tiles}</div>'
        f'<p class="kpi-sub"><strong>{stats["cache_hit_pct"]:.1f}%</strong> of input came from cache{out_note}</p></div>'
    )


def _kpi_tile(tone, label, icon_name, value, sub):
    return (
        f'<div class="kpi-tile {tone}">'
        f'<div class="kpi-tile-head"><span class="kpi-tile-lbl">{label}</span>'
        f'<span class="kpi-glyph">{icon(icon_name)}</span></div>'
        f'<div class="kpi-tile-val">{value}</div>'
        f'<div class="kpi-tile-sub">{escape(sub)}</div></div>'
    )


def _kpi_strip(week, stats, pace, live_quota, plan_cost=20.0):
    """Above-the-fold 4-tile colorful sticker strip answering the top questions in 2 seconds."""
    tiles = []
    if live_quota:
        if live_quota.get("ok"):
            lowest = None
            for pool in (live_quota.get("pools") or ()):
                for short_lbl, rem in (("5h", pool.get("rem_5h")), ("weekly", pool.get("rem_weekly"))):
                    if rem is None:
                        continue
                    frac = max(0.0, min(1.0, float(rem)))
                    if lowest is None or frac < lowest[0]:
                        lowest = (frac, pool["name"], short_lbl)
            if lowest is not None:
                pct = lowest[0] * 100.0
                tone = "tone-mint" if pct >= 50 else ("tone-amber" if pct >= 20 else "tone-primary")
                tiles.append(_kpi_tile(tone, "Lowest quota", "Overview", f'{pct:.1f}%', f'{lowest[1]} · {lowest[2]} left'))
        else:
            tiles.append(_kpi_tile("tone-amber", "Live quota", "Overview", "—", "Offline / unavailable"))

    if week and week.get("totals", {}).get("calls"):
        cur = week["totals"]
        prior = week.get("before")
        if prior and prior.get("cost", 0) > 0:
            chg = cur["cost"] / prior["cost"] - 1
            sub = f'{chg:+.1%} vs prior 7d'
        else:
            sub = f'{_fmt_tok(cur["total"])} · {cur["calls"]:,} calls'
        lbl = "Last 7 days" if week.get("full_week") else "History so far"
        tiles.append(_kpi_tile("tone-blue", lbl, "Pace", f'${cur["cost"]:,.2f}', sub))

    if stats and stats.get("calls"):
        if pace and pace > 0 and plan_cost > 0:
            tiles.append(_kpi_tile(
                "tone-lav", "30-day pace", "Speed",
                f'${pace:,.0f}<span class="unit-sm">/mo</span>',
                f'{pace/plan_cost:.1f}× the ${plan_cost:g} plan',
            ))
        cost = stats.get("cost", 0)
        stretch = stats.get("cost_uncached", 0) / cost if cost else 0
        stretch_part = f' · {stretch:.1f}× stretch' if stretch > 0 else ''
        tiles.append(_kpi_tile(
            "tone-mint", "Input cached", "Cache",
            f'{stats["cache_hit_pct"]:.1f}%',
            f'${stats["cache_saved"]:,.0f} saved{stretch_part}',
        ))

    if not tiles:
        return ''
    return f'<div class="kpi-strip">{"".join(tiles)}</div>'


def overview_cards(analysis, stats, pace, paid, fx, chart, live_quota=None, plan_cost=20.0):
    week = analysis.get("overview")
    strip = _kpi_strip(week, stats, pace, live_quota, plan_cost=plan_cost)
    cards = []
    # Prioritize Live Quota FIRST so mobile users immediately see remaining % dials and reset timers.
    lq = live_quota_card(live_quota)
    if lq:
        cards.append(lq)
    if week:
        cards.append(week_pattern(week))
    plan = f'{pace/plan_cost:.1f}× the ${plan_cost:g} plan'
    if paid:
        plan += f' · {pace*fx/paid:.1f}× your ₹{paid:g} bill at ₹{fx:g}/USD'
    cost = stats["cost"]
    stretch = stats["cost_uncached"]/cost if cost else 0
    value = (f'<div class="card plan-value"><div class="kpi-lbl">30-day pace · API value</div>'
             f'<div class="row-between"><strong class="plan-amount">${pace:,.0f}<span class="unit-sm">/mo</span></strong><span class="pill pill-mint">{plan}</span></div>'
             f'<p class="kpi-sub"><strong>${cost:,.2f}</strong> API-equivalent value across retained chats.</p>'
             f'<div class="quick-stats"><div><span>Saved by cache</span><b>${stats["cache_saved"]:,.0f}</b></div>'
             f'<div><span>Budget stretch</span><b>{stretch:.1f}×</b></div></div>'
             f'<p class="kpi-sub">Prompt caching stretched your quota by <strong>{stretch:.1f}×</strong> vs. paying all-fresh rates.</p></div>')
    if not stats["calls"]:
        value = '<div class="card">Your 30-day pace and cache savings will appear after your first recorded calls.</div>'
    cards.append(value)
    tk = tokens_card(stats, week)
    if tk:
        cards.append(tk)
    if week:
        wl = week_limits(week)
        if wl:
            cards.append(wl)
        model = model_snapshot(week, analysis.get("model_changes", []))
        if model:
            cards.append(model)
    peaks = peak_visual(analysis.get("peaks"))
    extras = ''
    if peaks:
        extras += f'<div class="card">{peaks}</div>'
    if chart:
        extras += f'<div class="card">{chart}</div>'
    return strip + f'<div class="summary-grid">{"".join(cards)}</div>' + extras


def _fmt_usd(v):
    if v < 0.01:
        return '&lt;$0.01'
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


def peak_visual(peaks):
    if not peaks:
        return ''
    tiles = []
    for p in peaks:
        ratio = p["cost"] / p["cap"]
        color = "blue" if p["period"] == "5 hours" else "lav"
        pill_cls = "pill-primary" if ratio >= 1.0 else ("pill-sun" if ratio >= 0.8 else "pill-mint")
        tiles.append(
            f'<div class="peak"><div class="row-between"><strong>{escape(p["name"])} · {p["period"]}</strong>'
            f'<span class="pill {pill_cls}">{ratio:.1%}</span></div>'
            f'<div class="row-between"><span>${p["cost"]:.2f} / ${p["cap"]:g}</span></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{min(1,ratio):.2%};background:var(--{color})"></div></div>'
            f'<div class="kpi-sub">Ended {escape(p["end"])}</div></div>')
    return ('<div class="peak-box"><div class="row-between"><strong>All-time peaks by pool</strong>'
            '<span class="pill pill-sun">Peak rolling window</span></div>'
            '<p class="kpi-sub">Highest API value in any rolling 5 hours or 7 days, compared with each reference limit. '
            'Only timed, priced calls on this device count. A peak can cross a reset, so the live meter may differ.</p>'
            f'<div class="peak-grid">{"".join(tiles)}</div></div>')


def model_changes_visual(changes):
    """All model week-over-week comparisons rendered openly as compact cards (zero collapsibles)."""
    if not changes:
        return ''
    cards = []
    for name, a, b in changes:
        cells = []
        for key, label, fmt in (("wait", "Wait to start", "{:.2f}s"), ("speed", "Tokens/sec", "{:.0f}"),
                                ("tools", "Tools/turn", "{:.2f}"), ("cost", "API $/call", "${:.4f}"),
                                ("cache_hit_pct", "Cache hit", "{:.1f}%"), ("total", "Tokens/call", None),
                                ("thinking", "Thinking/call", None)):
            if a[key] is None or b[key] is None:
                continue
            values = []
            for s in (a, b):
                v = s[key]/s["calls"] if key in ("total", "thinking", "cost") else s[key]
                values.append(fmt.format(v) if fmt else _fmt_tok(v))
            cells.append(f'<div><span>{label}</span><strong>{values[0]} → {values[1]}</strong></div>')
        cards.append(
            f'<div class="shift"><div class="row-between"><strong>{escape(name)}</strong>'
            f'<span class="pill pill-lav">{a["calls"]:,} → {b["calls"]:,}</span></div>'
            f'<div class="shift-metrics">{"".join(cells)}</div></div>')
    return ('<div class="card"><div class="row-between"><strong>Same model, different week</strong>'
            f'<span class="pill pill-blue">{len(cards)} {"model" if len(cards) == 1 else "models"}</span></div>'
            '<p class="kpi-sub">Prior 7 days → last 7 days. Median wait, median speed and tools per turn need '
            '10 samples per week. Different tasks and chat lengths can change the results.</p>'
            f'<div class="shift-grid">{"".join(cards)}</div></div>')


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
        bar_col = 'blue' if item["pool"] == "gemini" else 'lav'
        avg_old = old_c / a["calls"] if a["calls"] else None
        avg_new = new_c / b["calls"] if b["calls"] else None
        avg_old_s = f'${avg_old:.3f}' if avg_old is not None else '—'
        avg_new_s = f'${avg_new:.3f}' if avg_new is not None else '—'
        c_old_s = f'{a["cache_hit_pct"]:.1f}%' if a["calls"] else '—'
        c_new_s = f'{b["cache_hit_pct"]:.1f}%' if b["calls"] else '—'
        impact = item.get("impact")

        def week_bar(period, total, color, chat):
            rest = max(0, total - chat)
            segments = ''.join(f'<div style="width:{v/mx:.2%};background:var(--{fill})"></div>'
                               for v, fill in ((rest, color), (chat, "amber")) if v > 0)
            return (f'<div class="wk-row"><span>{period}</span><div class="stack-bar stack-sm">'
                    f'{segments}</div><strong>${total:.2f}</strong></div>')

        note = ''
        if impact:
            flipped = (impact["rest_after"] - impact["rest_before"]) * (new_c - old_c) < 0
            title = 'One chat stood out'
            if flipped:
                title = 'Without one chat, usage fell' if new_c > old_c else 'Without one chat, usage rose'
            note = (f'<div class="impact"><strong>{title}</strong>'
                    f'<div><span class="dot" style="background:var(--amber)"></span>That chat · ${impact["before"]:.2f} → ${impact["after"]:.2f}</div>'
                    f'<div>The rest · ${impact["rest_before"]:.2f} → ${impact["rest_after"]:.2f}</div></div>')
        cards.append(
            '<div class="wk-card">'
            f'<div class="row-between"><strong>{escape(label)}</strong>'
            f'<span class="pill {pill_cls}">{escape(pill_txt)}</span></div>'
            '<div class="wk-bars">'
            f'{week_bar("Prior 7d", old_c, "bar-prior", impact["before"] if impact else 0)}'
            f'{week_bar("Last 7d", new_c, bar_col, impact["after"] if impact else 0)}'
            '</div>'
            '<div class="wk-meta">'
            f'<span>Calls: <strong>{a["calls"]:,} → {b["calls"]:,}</strong></span>'
            f'<span>Avg/call: <strong>{avg_old_s} → {avg_new_s}</strong></span>'
            f'<span>Cache: <strong>{c_old_s} → {c_new_s}</strong></span>'
            f'</div>{note}</div>'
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


def _render_chat_fit_grid(entry):
    accents = (('var(--mint)', 'var(--tint-mint)'), ('var(--amber)', 'var(--tint-sun)'), ('var(--lav)', 'var(--tint-lav)'))
    label = entry.get("pool_label", "Gemini")
    tiles = []
    for idx, t in enumerate(entry["tiers"]):
        top_c, bg_c = accents[idx % len(accents)]
        tiles.append(
            f'<div class="fit-tile" style="--tile-top:{top_c};--tile-bg:{bg_c}">'
            f'<div class="row-between"><span class="fit-head"><span class="fit-icon">{icon("Chat")}</span>'
            f'<span class="kpi-lbl">{escape(t["label"])}</span></span>'
            f'<span class="tag">{_fmt_usd(t["cost"])}</span></div>'
            f'<div class="fit-nums"><div><strong>{_fmt_fit(t["fit_5h"])}</strong><span>per 5h</span></div>'
            f'<div><strong>{_fmt_fit(t["fit_wk"])}</strong><span>per week</span></div></div>'
            f'<div class="kpi-sub">Your {escape(t["sub"])} {escape(label)} chat</div></div>'
        )
    return f'<div class="fit-grid">{"".join(tiles)}</div>'


def chat_fit_visual(chat_fit):
    """Open visual showing how many typical, heavy, and biggest chats fit in 5h & weekly limits."""
    if not chat_fit or not chat_fit.get("tiers"):
        return ''
    label = chat_fit.get("pool_label", "Gemini")
    c5 = chat_fit.get("cap_5h", chat_fit.get("g5", 0))
    cw = chat_fit.get("cap_weekly", chat_fit.get("gw", 0))
    c_word = "chat" if chat_fit["chat_count"] == 1 else "chats"
    extras = []
    for other in chat_fit.get("other_pools") or ():
        o_label = other.get("pool_label", "")
        o_c5 = other.get("cap_5h", 0)
        o_cw = other.get("cap_weekly", 0)
        o_word = "chat" if other["chat_count"] == 1 else "chats"
        extras.append(
            '<div class="also-compare">'
            f'<div class="row-between"><strong>Also compare {escape(o_label)}</strong>'
            f'<span class="pill pill-lav">{other["chat_count"]:,} {o_word}</span></div>'
            f'<div class="kpi-sub">Based on your real multi-turn {escape(o_label)} chats against '
            f'your ${o_c5:g} 5h and ${o_cw:g} weekly limits.</div>'
            f'{_render_chat_fit_grid(other)}</div>'
        )
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>How many chats fit in one limit?</strong>'
        f'<span class="pill pill-mint">{chat_fit["chat_count"]:,} {escape(label)} {c_word}</span></div>'
        f'<div class="kpi-sub">Based on your most-used pool’s real multi-turn {escape(label)} chats against your ${c5:g} 5h and ${cw:g} weekly limits.</div>'
        f'{_render_chat_fit_grid(chat_fit)}{"".join(extras)}</div>'
    )


def top_chats_visual(top_chats):
    """Anonymous leaderboard of heaviest main chats (zero titles or IDs)."""
    if not top_chats or not top_chats.get("rows"):
        return ''
    rows = top_chats["rows"]
    max_c = max(r["cost"] for r in rows) or 1.0
    cols = ('var(--blue)', 'var(--lav)', 'var(--mint)', 'var(--amber)', 'var(--pink)')
    items = []
    for idx, r in enumerate(rows):
        bw = max(6.0, r["cost"] / max_c * 100.0)
        col = cols[idx % len(cols)]
        c_word = 'call' if r["calls"] == 1 else 'calls'
        pool_lbl = r.get("pool_label", "")
        span = r["span"]
        elapsed = ''
        if span is not None:
            minutes = int(span // 60)
            elapsed = f' · {minutes//60}h {minutes%60}m' if minutes >= 60 else (f' · {minutes}m' if minutes else ' · &lt;1m')
        cap_note = (f'Peak 5h · ${r["peak"]:.2f} · {r["pct_5h"]:.0f}% of {escape(pool_lbl)} 5h reference'
                    if r["peak"] is not None else 'Peak unavailable without call times')
        items.append(
            '<div class="chat-row">'
            '<div class="row-between kpi-sub">'
            f'<span><span class="rank-badge" style="background:{col}">#{idx+1}</span>'
            f'<strong>{escape(r["day"])}</strong>{elapsed} · {r["calls"]:,} {c_word}</span>'
            f'<strong>${r["cost"]:.2f}</strong></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{bw:.1f}%;background:{col}"></div></div>'
            f'<div class="kpi-sub">{cap_note} · {_fmt_tok(r["peak_ctx"])} peak ctx · {r["cache_hit_pct"]:.0f}% cache</div>'
            '</div>'
        )
    tot = top_chats["total_chats"]
    pill = f'Top {len(rows)} of {tot:,} chats' if tot > len(rows) else f'{tot:,} {"chat" if tot == 1 else "chats"}'
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Your biggest chats (anonymous)</strong>'
        f'<span class="pill pill-sun">{escape(pill)}</span></div>'
        '<div class="kpi-sub">Total API value per chat. Span runs first to last call; peak 5h shows the pool closest to its 5h limit.</div>'
        f'<div class="chat-list">{"".join(items)}</div></div>'
    )


def subagent_split_visual(split):
    """Colorful split bar + side-by-side cards for main chats vs helper subagents."""
    if not split or (split["main_calls"] + split["sub_calls"]) <= 0:
        return ''
    mp, sp = split["main_pct"], split["sub_pct"]
    pill = f'Subagents: {sp:.1f}%' if split["sub_calls"] > 0 else 'Main chats only'
    m_bar = f'<div style="width:{mp:.1f}%;background:var(--blue)"></div>' if mp > 0 else ''
    s_bar = f'<div style="width:{sp:.1f}%;background:var(--lav)"></div>' if sp > 0 else ''
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Main chats vs. subagents</strong>'
        f'<span class="pill pill-lav">{escape(pill)}</span></div>'
        '<div class="kpi-sub">All-time API-value share: your direct chats vs. helper subagents.</div>'
        f'<div class="split-bar" style="margin-top:10px">{m_bar}{s_bar}</div>'
        '<div class="reuse-pair">'
        '<div class="reuse-card" style="background:var(--tint-blue)">'
        '<span class="kpi-lbl">Main chats</span>'
        f'<div class="rc-big">{mp:.1f}%</div>'
        f'<div class="rc-meta">${split["main_cost"]:.2f} · {split["main_calls"]:,} calls · {split["main_chats"]:,} chats</div></div>'
        '<div class="reuse-card" style="background:var(--tint-lav)">'
        '<span class="kpi-lbl">Subagents</span>'
        f'<div class="rc-big">{sp:.1f}%</div>'
        f'<div class="rc-meta">${split["sub_cost"]:.2f} · {split["sub_calls"]:,} calls · {split["sub_runs"]:,} runs</div></div>'
        '</div></div>'
    )


def context_depth_visual(depth):
    """4-tier breakdown of how deep chats grow (input context size per call)."""
    if not depth or not depth.get("tiers"):
        return ''
    tiers = depth["tiers"]
    max_pct = max((t["call_pct"] for t in tiers), default=1.0) or 1.0
    cols = {'quick': 'var(--blue)', 'medium': 'var(--amber)', 'deep': 'var(--lav)', 'marathon': 'var(--primary)'}
    rows = []
    for t in tiers:
        bw = 0.0 if t["calls"] == 0 else max(4.0, t["call_pct"] / max_pct * 100.0)
        col = cols.get(t["key"], 'var(--wash)')
        bar = f'<div style="width:{bw:.1f}%;background:{col}"></div>' if t["calls"] > 0 else ''
        meta = f'<strong>{t["cache_hit_pct"]:.0f}% cache</strong> · {t["cost_pct"]:.0f}% of $' if t["calls"] > 0 else '—'
        rows.append(
            '<div class="mrank-row">'
            f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
            f'<strong>{escape(t["label"])}</strong> ({t["call_pct"]:.0f}% · {t["calls"]:,})</span>'
            f'<span>{meta}</span></div>'
            f'<div class="stack-bar stack-sm">{bar}</div></div>'
        )
    avg_part = f' · Avg {depth["avg_turns"]:.0f} calls/chat' if depth.get("avg_turns", 0) >= 1 else ''
    pill = f'Peak {_fmt_tok(depth["peak_ctx"])}{avg_part}'
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>How deep your chats get (context size)</strong>'
        f'<span class="pill pill-sun">{escape(pill)}</span></div>'
        '<div class="kpi-sub">Input context size per call — deeper chats carry more history and cache more.</div>'
        f'<div class="depth-list">{"".join(rows)}</div></div>'
    )


def cache_upside_visual(upside, switch_note=''):
    """Chunky ink-outlined cache donut + open upside ladder + uncached input breakdown."""
    if not upside or not upside.get("rows"):
        return ''
    pct = max(0.0, min(100.0, upside["cur_hit"]))
    r = 41
    circ = 2 * 3.14159265 * r
    dash = circ * pct / 100.0
    rows = upside["rows"]
    max_cost = max(x["cost"] for x in rows) or 1.0
    best_target = upside.get("best_target")
    pill_txt = 'What if?' if best_target else 'Already near ceiling'
    bar_colors = ('var(--blue)', 'var(--amber)', 'var(--lav)', 'var(--mint)')
    ladder = []
    for idx, row in enumerate(rows):
        w = max(8.0, min(100.0, row["cost"] / max_cost * 100.0))
        col = bar_colors[idx % len(bar_colors)]
        tag = '<strong>1.00×</strong> (now)' if row["current"] else f'<strong>{row["stretch"]:.2f}×</strong> usage/$'
        ladder.append(
            f'<div class="up-row{" up-now" if row["current"] else ""}">'
            f'<div class="row-between kpi-sub"><strong>{escape(row["label"])}</strong>'
            f'<span>${row["cost"]:,.2f} · {tag}</span></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{w:.1f}%;background:{col}"></div></div></div>'
        )
    scenarios = f'<div class="up-ladder">{"".join(ladder)}</div>' if ladder else ''
    best_note = ''
    if upside.get("best_chat_hit"):
        best_note = f' Your best long chats already hit <strong>{upside["best_chat_hit"]:.1f}%</strong>.'

    miss_block = ''
    parts = upside.get("miss_parts") or []
    if parts:
        miss_cols = {
            "new_turn": "var(--blue)",
            "cold_break": "var(--amber)",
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
        if upside["overlap"]:
            extra += (
                '<div class="impact"><strong>Could more input be reused?</strong>'
                f'<div>After a model switch or cold start, up to {_fmt_tok(upside["overlap"])} fresh tokens '
                'could have matched your earlier chat history.</div>'
                f'<p>Reusing all of them would raise cache hits to <strong>{upside["overlap_hit"]:.1f}%</strong> and '
                f'save up to <strong>${upside["overlap_value"]:.2f}</strong> at API rates (actual reuse depends on how much text stayed the same).</p></div>')
        miss_block = (
            '<div class="viz-sub">'
            f'<div class="row-between"><strong>When the {rem_pct:.1f}% fresh input appeared</strong></div>'
            f'<div class="stack-bar">{segs}</div>'
            f'<div class="legend">{leg}</div>{extra}</div>'
        )

    return (
        '<div class="cache-hero">'
        '<div class="donut-wrap" role="img" aria-label="Input cache hit rate gauge">'
        '<svg viewBox="0 0 112 112" width="112" height="112">'
        '<circle cx="56" cy="56" r="41" fill="var(--surface)" stroke="var(--border-ink)" stroke-width="15"/>'
        '<circle cx="56" cy="56" r="41" fill="none" stroke="url(#hatch-empty)" stroke-width="11"/>'
        f'<circle cx="56" cy="56" r="41" fill="none" stroke="var(--mint)" stroke-width="11" '
        f'stroke-linecap="round" stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 56 56)"/>'
        '<circle cx="56" cy="56" r="32" fill="none" stroke="var(--border-ink)" stroke-width="1.2" stroke-dasharray="3 3" opacity=".45"/>'
        f'<text x="56" y="54" text-anchor="middle" font-size="16" font-weight="900" fill="var(--ink)">{pct:.1f}%</text>'
        '<text x="56" y="67" text-anchor="middle" font-size="7.5" font-weight="800" fill="var(--muted)">INPUT CACHE</text>'
        '</svg></div>'
        '<div class="cache-bars">'
        '<div class="row-between"><strong>How far better caching stretches your quota</strong>'
        f'<span class="pill pill-mint">{escape(pill_txt)}</span></div>'
        f'<div class="kpi-sub">Same calls and replies at higher cache rates (limits unchanged).{best_note}</div>'
        f'{scenarios}'
        '</div></div>'
        f'{miss_block}'
    )


SWATCHES = ('var(--blue)', 'var(--lav)', 'var(--mint)', 'var(--amber)', 'var(--pink)')


def hourly_rhythm(hours_counts, unit='calls'):
    """Hand-sketched SVG 24-hour bar chart color-coded by Daytime vs Late night + starred peak."""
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

    w, h = 420, 146
    pl, pr, pt, pb = 14, 14, 20, 24
    pw, ph = w - pl - pr, h - pt - pb
    step = pw / 24.0
    bar_w = max(7.0, step * 0.72)
    grid = [
        f'<line x1="{pl}" y1="{pt + ph * (1 - f):.1f}" x2="{w-pr}" y2="{pt + ph * (1 - f):.1f}" '
        'stroke="var(--line)" stroke-width="1.1" stroke-dasharray="3 4"/>'
        for f in (0.5, 1.0)
    ]
    bars = []
    for hr in range(24):
        v = hours_counts[hr]
        cx = pl + step * (hr + 0.5)
        if v > 0:
            bh = max(4.0, (v / max(1, peak_v)) * ph)
            by = pt + ph - bh
            if hr == peak_h:
                fill = "url(#hatch-coral)"
            elif 6 <= hr < 22:
                fill = "url(#hatch-blue)"
            else:
                fill = "url(#hatch-lav)"
            bars.append(
                f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="2.5" '
                f'fill="{fill}" stroke="var(--border-ink)" stroke-width="1.25">'
                f'<title>{hr:02d}:00–{(hr+1)%24:02d}:00 · {v:,} {escape(unit)} ({v/total*100:.1f}%)</title></rect>'
            )
            if hr == peak_h:
                bars.append(_mini_star(cx, max(8.0, by - 7.5), 4.6))
        if hr % 3 == 0:
            bars.append(f'<text x="{cx:.1f}" y="{h-7}" text-anchor="middle" font-size="8.8" font-weight="800" fill="var(--muted)">{hr:02d}</text>')
    base = f'<path d="M{pl-2} {pt+ph:.1f} H{w-pr+2}" stroke="var(--border-ink)" stroke-width="2" stroke-linecap="round"/>'
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>When you use it (24-hour rhythm)</strong>'
        f'<span class="pill pill-primary">Peak {peak_h:02d}:00 ({peak_pct:.0f}%)</span></div>'
        f'<div class="kpi-sub">All time · local clock · {total:,} {escape(unit)}</div>'
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Hourly activity across 24 hours">'
        f'{"".join(grid)}{"".join(bars)}{base}</svg>'
        '<div class="split-row" style="margin-top:9px">'
        '<div class="split-bar">'
        f'{f"<div class=\"split-day\" style=\"width:{day_pct:.1f}%\"></div>" if day_v > 0 else ""}'
        f'{f"<div class=\"split-night\" style=\"width:{night_pct:.1f}%\"></div>" if night_v > 0 else ""}'
        '</div>'
        f'<div class="legend"><span><span class="dot" style="background:var(--blue)"></span>Daytime (06:00–22:00) {day_pct:.0f}% ({day_v:,})</span>'
        f'<span><span class="dot" style="background:var(--lav)"></span>Late night (22:00–06:00) {night_pct:.0f}% ({night_v:,})</span>'
        f'<span><span class="dot" style="background:var(--primary)"></span>Peak hour ({peak_h:02d}:00)</span></div>'
        '</div></div>'
    )


def weekday_rhythm(wd_costs, wd_calls, wd_days=None):
    """Hand-sketched SVG Mon–Sun bar chart with hatched fills, value labels, and starred busiest day."""
    tot_cost = sum(wd_costs)
    tot_calls = sum(wd_calls)
    if tot_cost <= 0 or tot_calls <= 0:
        return ''
    names = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
    use_avg = wd_days is not None and any(d > 1 for d in wd_days)
    vals = [
        (wd_costs[i] / wd_days[i] if (wd_days and wd_days[i] > 0) else wd_costs[i])
        for i in range(7)
    ]
    tot_vals = sum(vals) or 1.0
    peak_i = max(range(7), key=lambda i: vals[i])
    peak_v = vals[peak_i] or 1.0
    wknd_pct = (vals[5] + vals[6]) / tot_vals * 100.0

    w, h = 420, 152
    pl, pr, pt, pb = 16, 16, 26, 24
    pw, ph = w - pl - pr, h - pt - pb
    step = pw / 7.0
    bar_w = min(32.0, step * 0.62)
    grid = [
        f'<line x1="{pl}" y1="{pt + ph * (1 - f):.1f}" x2="{w-pr}" y2="{pt + ph * (1 - f):.1f}" '
        'stroke="var(--line)" stroke-width="1.2" stroke-dasharray="4 4"/>'
        for f in (0.5, 1.0)
    ]
    bars = []
    for i, nm in enumerate(names):
        c = vals[i]
        raw_c = wd_costs[i]
        k = wd_calls[i]
        n_days = wd_days[i] if wd_days else 1
        cx = pl + step * (i + 0.5)
        val_lbl = '$0' if c <= 0 else ('<$1' if c < 1.0 else f'${c:.0f}')
        tip = (
            f'{nm}: ${c:.2f}/day avg · ${raw_c:.2f} total across {n_days} {"day" if n_days == 1 else "days"} · {k:,} calls'
            if use_avg else
            f'{nm}: ${raw_c:.2f} · {k:,} calls ({raw_c/tot_cost*100:.1f}%)'
        )
        if c > 0:
            bh = max(5.0, (c / peak_v) * ph)
            by = pt + ph - bh
            fill = "url(#hatch-coral)" if i == peak_i else ("url(#hatch-lav)" if i >= 5 else "url(#hatch-blue)")
            bars.append(f'<rect x="{cx - bar_w/2 + 2:.1f}" y="{by + 2:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" fill="var(--shadow-ink)" opacity=".18"/>')
            bars.append(
                f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" '
                f'fill="{fill}" stroke="var(--border-ink)" stroke-width="1.7"><title>{escape(tip)}</title></rect>'
            )
            lbl_y = max(12.0, by - 5.0)
            if i == peak_i:
                bars.append(_mini_star(cx + bar_w * 0.42, max(9.0, by - 2.0), 4.6))
        else:
            lbl_y = pt + ph - 5.0
        bars.append(
            f'<text x="{cx:.1f}" y="{lbl_y:.1f}" text-anchor="middle" font-size="9.5" font-weight="850" fill="var(--ink)">{escape(val_lbl)}</text>'
            f'<text x="{cx:.1f}" y="{h-7}" text-anchor="middle" font-size="9.5" font-weight="800" fill="var(--ink)">{nm}</text>'
        )
    base = f'<path d="M{pl-2} {pt+ph:.1f} H{w-pr+2}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
    sub = (
        f'All time · average API value per day of week (adjusted for uneven weeks · {tot_calls:,} calls).'
        if use_avg else
        f'All time · total API value by weekday across your history ({tot_calls:,} calls).'
    )
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Day-of-week rhythm (Mon–Sun)</strong>'
        f'<span class="pill pill-sun">Busiest: {names[peak_i]} · {wknd_pct:.0f}% weekend</span></div>'
        f'<div class="kpi-sub">{sub}</div>'
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Usage by day of week">'
        f'{"".join(grid)}{"".join(bars)}{base}</svg>'
        '<div class="legend" style="margin-top:8px">'
        '<span><span class="dot" style="background:var(--blue)"></span>Weekdays (Mon–Fri)</span>'
        '<span><span class="dot" style="background:var(--lav)"></span>Weekend (Sat–Sun)</span>'
        f'<span><span class="dot" style="background:var(--primary)"></span>Busiest ({names[peak_i]})</span>'
        '</div></div>'
    )


def model_mix_visual(items, total_cost, total_calls):
    """Chunky Neobrutalist ink-outlined SVG donut + ranked bars + thinking split."""
    priced = sorted((x for x in items if x[1] > 0), key=lambda x: (-x[1], -x[2]))
    if not priced or total_cost <= 0:
        return ''
    if len(priced) <= 5:
        top = list(priced)
        rest_cost = 0.0
        rest_calls = 0
    else:
        top = list(priced[:4])
        rest_cost = sum(x[1] for x in priced[4:])
        rest_calls = sum(x[2] for x in priced[4:])
    slices = [(n, c, k) for n, c, k, _, _ in top]
    if rest_cost > 0:
        slices.append((f'Other ({len(priced)-4})', rest_cost, rest_calls))

    r = 43
    circ = 2 * 3.14159265 * r
    offset = 0.0
    arcs = []
    dividers = []
    rank_rows = []
    max_slice = max(c for _, c, _ in slices) or 1.0
    for idx, (name, cost, calls) in enumerate(slices):
        pct = cost / max(1e-9, total_cost) * 100.0
        col = SWATCHES[idx % len(SWATCHES)]
        seg_len = circ * pct / 100.0
        arcs.append(
            f'<circle cx="60" cy="60" r="{r}" fill="none" stroke="{col}" stroke-width="14" '
            f'stroke-dasharray="{seg_len:.2f} {circ:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 60 60)"><title>{escape(name)}: ${cost:.2f} ({pct:.1f}%)</title></circle>'
        )
        if len(slices) > 1:
            ang = math.radians(-90 + offset / circ * 360.0)
            dividers.append(
                f'<line x1="{60 + (r-8)*math.cos(ang):.1f}" y1="{60 + (r-8)*math.sin(ang):.1f}" '
                f'x2="{60 + (r+8)*math.cos(ang):.1f}" y2="{60 + (r+8)*math.sin(ang):.1f}" '
                'stroke="var(--border-ink)" stroke-width="2"/>'
            )
        offset += seg_len
        bw = max(5.0, cost / max_slice * 100.0)
        rank_rows.append(
            f'<div class="mrank-row">'
            f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
            f'<strong>{escape(name)}</strong></span>'
            f'<span><strong>{pct:.1f}%</strong> · ${cost:.2f} ({calls:,})</span></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{bw:.1f}%;background:{col}"></div></div></div>'
        )
    top_pct = slices[0][1] / max(1e-9, total_cost) * 100.0

    think_rows = []
    for name, _, _, th, vis in top:
        tot_out = th + vis
        if tot_out <= 0:
            continue
        th_pct = th / tot_out * 100.0
        vis_pct = 100.0 - th_pct
        th_bar = f'<div style="width:{th_pct:.1f}%;background:var(--purple)"></div>' if th > 0 else ''
        vis_bar = f'<div style="width:{vis_pct:.1f}%;background:var(--amber)"></div>' if vis > 0 else ''
        think_rows.append(
            f'<div class="tbar-item"><div class="row-between kpi-sub">'
            f'<strong>{escape(name)}</strong>'
            f'<span>{th_pct:.0f}% thinking · {vis_pct:.0f}% visible</span></div>'
            f'<div class="stack-bar stack-sm">{th_bar}{vis_bar}</div></div>'
        )
    think_block = ''
    if think_rows:
        think_block = (
            '<div class="viz-sub">'
            '<div class="row-between"><strong>Thinking vs. visible output (top models by spend)</strong>'
            '<span class="kpi-sub">Hidden reasoning vs reply tokens</span></div>'
            f'{"".join(think_rows)}'
            '<div class="legend"><span><span class="dot" style="background:var(--purple)"></span>Hidden thinking</span>'
            '<span><span class="dot" style="background:var(--amber)"></span>Visible reply</span></div></div>'
        )
    m_word = 'model' if len(items) == 1 else 'models'
    c_word = 'call' if total_calls == 1 else 'calls'
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Model spend share</strong>'
        f'<span class="pill pill-lav">{len(items)} {m_word} · {total_calls:,} {c_word}</span></div>'
        '<div class="mix-hero">'
        '<div class="donut-wrap" role="img" aria-label="Model spend share donut">'
        '<svg viewBox="0 0 120 120" width="120" height="120">'
        '<circle cx="60" cy="60" r="43" fill="var(--surface)" stroke="var(--border-ink)" stroke-width="18"/>'
        f'{"".join(arcs)}{"".join(dividers)}'
        '<circle cx="60" cy="60" r="34" fill="var(--surface)" stroke="var(--border-ink)" stroke-width="2"/>'
        f'<text x="60" y="58" text-anchor="middle" font-size="16.5" font-weight="900" fill="var(--ink)">{top_pct:.0f}%</text>'
        '<text x="60" y="71" text-anchor="middle" font-size="7.5" font-weight="800" fill="var(--muted)">TOP MODEL</text>'
        '</svg></div>'
        f'<div class="mix-ranks">{"".join(rank_rows)}</div></div>'
        f'{think_block}</div>'
    )


def daily_spend_cache_chart(day_items, daily_budget=17.14, budget_label="Daily budget"):
    """Hand-sketched SVG: hatched spend bars + daily cap line + overlaid Cache % trend."""
    if not day_items:
        return ''
    n = len(day_items)
    w, h = 420, 204
    pl, pr, pt, pb = 38, 38, 26, 28
    pw, ph = w - pl - pr, h - pt - pb
    max_cost = max(max((d["cost"] for _, d in day_items), default=0.0), daily_budget * 1.15, 1.0) * 1.1
    active_hits = [d["cache_hit_pct"] for _, d in day_items if d["calls"] > 0]
    min_c = max(0.0, min(active_hits, default=80.0) - 6.0)
    min_c = (int(min_c) // 5) * 5
    max_c = 100.0
    c_span = max(5.0, max_c - min_c)

    grid = []
    for frac in (0.0, 0.5, 1.0):
        gy = pt + ph * (1.0 - frac)
        val_usd = max_cost * frac
        val_hit = min_c + c_span * frac
        grid.append(
            f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="var(--line)" stroke-dasharray="4 4"/>'
            f'<text x="{pl-5}" y="{gy+3:.1f}" text-anchor="end" font-size="9" font-weight="800" fill="var(--muted)">${val_usd:.0f}</text>'
            f'<text x="{w-pr+5}" y="{gy+3:.1f}" text-anchor="start" font-size="9" font-weight="800" fill="var(--txt-mint)">{val_hit:.0f}%</text>'
        )

    step = pw / max(1, n)
    bar_w = max(8.0, min(20.0, step * 0.62))
    bars = []
    cache_pts = []
    x_labels = []
    label_every = 1 if n <= 7 else (2 if n <= 12 else 3)
    for i, (day, d) in enumerate(day_items):
        cx = pl + step * (i + 0.5)
        bh = 0.0 if d["cost"] <= 0 else max(4.0, (d["cost"] / max_cost) * ph)
        by = pt + ph - bh
        if bh > 0:
            bars.append(f'<rect x="{cx - bar_w/2 + 1.5:.1f}" y="{by + 1.5:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" fill="var(--shadow-ink)" opacity=".16"/>')
            bars.append(
                f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" '
                f'fill="url(#hatch-blue)" stroke="var(--border-ink)" stroke-width="1.5">'
                f'<title>{escape(day)}: ${d["cost"]:.2f} · {_fmt_tok(d["total"])} tok · {d["calls"]} calls · {d["cache_hit_pct"]:.1f}% cache</title></rect>'
            )
        if d["calls"] > 0:
            hy = pt + ph * (1.0 - (max(min_c, min(max_c, d["cache_hit_pct"])) - min_c) / c_span)
            cache_pts.append((cx, hy, day, d["cache_hit_pct"], d["cost"]))
        if label_every == 1 or (i % label_every == 0 and (n - 1 - i) >= 2) or i == n - 1:
            x_labels.append(
                f'<text x="{cx:.1f}" y="{h-9}" text-anchor="middle" font-size="8.5" font-weight="800" fill="var(--muted)">{escape(day[5:])}</text>'
            )

    base_axis = f'<path d="M{pl} {pt+ph:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
    axis_hdr = (
        f'<text x="{pl}" y="14.5" text-anchor="start" font-size="8" font-weight="850" fill="var(--muted)">SPEND ($)</text>'
        f'<text x="{w-pr+5}" y="14.5" text-anchor="start" font-size="8" font-weight="850" fill="var(--txt-mint)">CACHE</text>'
    )
    bud_y = pt + ph * (1.0 - daily_budget / max_cost)
    bud_line_svg = (
        f'<line x1="{pl}" y1="{bud_y:.1f}" x2="{w-pr}" y2="{bud_y:.1f}" stroke="var(--border-ink)" stroke-width="2" stroke-dasharray="6 4" opacity=".75"/>'
    )
    pill_w, pill_h = 72, 13
    pill_x, pill_y = w - pr - pill_w, 5.0
    bud_pill_svg = (
        f'<line x1="{pill_x-14:.1f}" y1="{pill_y + pill_h/2:.1f}" x2="{pill_x-3:.1f}" y2="{pill_y + pill_h/2:.1f}" stroke="var(--border-ink)" stroke-width="1.6" stroke-dasharray="3 2"/>'
        f'<rect x="{pill_x:.1f}" y="{pill_y:.1f}" width="{pill_w}" height="{pill_h}" rx="4" fill="var(--sun)" stroke="var(--border-ink)" stroke-width="1.4"/>'
        f'<text x="{pill_x + pill_w/2:.1f}" y="{pill_y + 9.5:.1f}" text-anchor="middle" font-size="8" font-weight="900" fill="#141412">${daily_budget:.0f}/D CAP</text>'
    )

    line_svg = ''
    dots_svg = []
    if len(cache_pts) >= 2:
        pts_str = ' '.join(f'{x:.1f},{y:.1f}' for x, y, _, _, _ in cache_pts)
        line_svg = (
            '<g>'
            f'<polyline points="{pts_str}" fill="none" stroke="var(--border-ink)" stroke-width="4.4" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<polyline points="{pts_str}" fill="none" stroke="var(--mint)" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>'
            '</g>'
        )
    for x, y, day, hit, cost in cache_pts:
        dots_svg.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="var(--mint)" stroke="var(--border-ink)" stroke-width="1.6">'
            f'<title>{escape(day)}: {hit:.1f}% cache · ${cost:.2f}</title></circle>'
        )

    hit_range = f'{min(active_hits):.0f}%–{max(active_hits):.0f}%' if active_hits else '—'
    return (
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Daily spend and cache hit trend">'
        f'{"".join(grid)}{"".join(bars)}{base_axis}{bud_line_svg}{line_svg}{"".join(dots_svg)}{axis_hdr}{bud_pill_svg}{"".join(x_labels)}</svg>'
        '<div class="legend" style="margin-top:8px">'
        '<span><span class="dot" style="background:var(--blue)"></span>Daily API spend ($)</span>'
        f'<span><span class="dot" style="background:var(--mint)"></span>Cache % trend ({hit_range})</span>'
        f'<span><span class="dot" style="background:var(--amber)"></span>{escape(budget_label)} (${daily_budget:.2f}/d)</span>'
        '</div>'
    )


def cost_efficiency_chart(day_items):
    """Hand-sketched SVG trend chart showing effective API cost per 1M tokens over time."""
    active = [(day, d) for day, d in day_items if d["total"] >= 500_000 and d["cost"] > 0]
    if len(active) < 2:
        active = [(day, d) for day, d in day_items if d["total"] > 0 and d["cost"] > 0]
    if len(active) < 2:
        return ''
    series = [(day, d["cost"] / (d["total"] / 1e6), d["cache_hit_pct"], d["total"]) for day, d in active]
    tot_c = sum(d["cost"] for _, d in active)
    tot_t = sum(d["total"] for _, d in active)
    avg_rate = tot_c / (tot_t / 1e6) if tot_t > 0 else 0.0
    best = min(series, key=lambda x: x[1])
    max_v = max(x[1] for x in series) * 1.18
    min_v = 0.0

    w, h = 420, 160
    pl, pr, pt, pb = 46, 20, 26, 26
    pw, ph = w - pl - pr, h - pt - pb
    pts = []
    for i, (day, rate, hit, tok) in enumerate(series):
        x = pl + pw * i / max(1, len(series) - 1)
        y = pt + ph * (1.0 - (rate - min_v) / max(0.01, max_v - min_v))
        pts.append((x, y, day, rate, hit, tok))
    poly = ' '.join(f'{x:.1f},{y:.1f}' for x, y, *_ in pts)
    area = f'{pl:.1f},{pt+ph:.1f} ' + poly + f' {pts[-1][0]:.1f},{pt+ph:.1f}'
    avg_y = pt + ph * (1.0 - avg_rate / max(0.01, max_v))

    grid = []
    for tv in (0.0, max_v / 2.0, max_v):
        gy = pt + ph * (1.0 - tv / max(0.01, max_v))
        grid.append(
            f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="var(--line)" stroke-dasharray="4 4"/>'
            f'<text x="{pl-6}" y="{gy+3:.1f}" text-anchor="end" font-size="9" font-weight="800" fill="var(--muted)">${tv:.2f}</text>'
        )
    x_idxs = sorted({0, len(pts) // 2, len(pts) - 1})
    x_lbls = [
        f'<text x="{pts[i][0]:.1f}" y="{h-7}" text-anchor="middle" font-size="9" font-weight="800" fill="var(--muted)">{escape(pts[i][2][5:])}</text>'
        for i in x_idxs
    ]
    dots = []
    for x, y, day, rate, hit, tok in pts:
        is_best = (day == best[0])
        fill = 'var(--mint)' if is_best else 'var(--blue)'
        rad = '4.8' if is_best else '3.4'
        dots.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad}" fill="{fill}" stroke="var(--border-ink)" stroke-width="1.6">'
            f'<title>{escape(day)}: ${rate:.2f} / 1M tok ({hit:.1f}% cache · {_fmt_tok(tok)})</title></circle>'
        )
    avg_pw, avg_ph = 66, 13
    avg_px, avg_py = w - pr - avg_pw, 5.0
    avg_pill = (
        f'<line x1="{avg_px-14:.1f}" y1="{avg_py + avg_ph/2:.1f}" x2="{avg_px-3:.1f}" y2="{avg_py + avg_ph/2:.1f}" stroke="var(--border-ink)" stroke-width="1.5" stroke-dasharray="3 2"/>'
        f'<rect x="{avg_px:.1f}" y="{avg_py:.1f}" width="{avg_pw}" height="{avg_ph}" rx="4" fill="var(--sun)" stroke="var(--border-ink)" stroke-width="1.4"/>'
        f'<text x="{avg_px + avg_pw/2:.1f}" y="{avg_py + 9.5:.1f}" text-anchor="middle" font-size="8" font-weight="900" fill="#141412">AVG ${avg_rate:.2f}</text>'
    )
    base_axis = f'<path d="M{pl} {pt+ph:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Cost per 1M tokens over time</strong>'
        f'<span class="pill pill-mint">Avg ${avg_rate:.2f}/1M · Best ${best[1]:.2f} ({escape(best[0][5:])})</span></div>'
        '<div class="kpi-sub">Lower is better — higher caching and lighter models cut cost per 1M tokens (days &lt;500K excluded).</div>'
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Effective API cost per million tokens over time">'
        f'{"".join(grid)}'
        f'<polygon points="{area}" fill="url(#area-blue)"/>'
        f'{base_axis}'
        f'<line x1="{pl}" y1="{avg_y:.1f}" x2="{w-pr}" y2="{avg_y:.1f}" stroke="var(--border-ink)" stroke-width="1.5" stroke-dasharray="5 4" opacity=".7"/>'
        f'<polyline points="{poly}" fill="none" stroke="var(--border-ink)" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>'
        f'{"".join(dots)}{avg_pill}{"".join(x_lbls)}</svg></div>'
    )


def cumulative_value_chart(day_costs, plan_cost=20.0):
    """Hand-sketched SVG cumulative API value curve vs subscription break-even line."""
    if len(day_costs) < 2:
        return ''
    cum = []
    running = 0.0
    break_idx = None
    break_day = None
    for idx, (day, cost) in enumerate(day_costs):
        running += max(0.0, float(cost))
        cum.append((day, running))
        if break_day is None and running >= plan_cost:
            break_day = day[5:]
            break_idx = idx
    max_v = max(running * 1.15, plan_cost * 1.25, 1.0)
    w, h = 420, 174
    pl, pr, pt, pb = 46, 26, 22, 26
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
            f'<line x1="{pl}" y1="{ty:.1f}" x2="{w-pr}" y2="{ty:.1f}" stroke="var(--line)" stroke-dasharray="4 4"/>'
            f'<text x="{pl-6}" y="{ty+3:.1f}" text-anchor="end" font-size="9.5" font-weight="800" fill="var(--muted)">${tv:.0f}</text>'
        )
    x_idxs = sorted({0, len(pts) // 2, len(pts) - 1})
    x_svg = [
        f'<text x="{pts[i][0]:.1f}" y="{h-7}" text-anchor="middle" font-size="9.5" font-weight="800" fill="var(--muted)">{escape(pts[i][2][5:])}</text>'
        for i in x_idxs
    ]
    dots_svg = []
    for i, (x, y, day, val) in enumerate(pts):
        is_break = (i == break_idx)
        is_end = (i == len(pts) - 1)
        fill = 'var(--mint)' if is_break else ('var(--primary)' if is_end else 'var(--surface)')
        rad = '4.8' if (is_break or is_end) else '3.0'
        dots_svg.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad}" fill="{fill}" stroke="var(--border-ink)" stroke-width="1.7">'
            f'<title>{escape(day)}: ${val:.2f} cumulative</title></circle>'
        )
    end_x, end_y = pts[-1][0], pts[-1][1]
    end_pill = (
        f'<rect x="{max(pl+4, end_x-50):.1f}" y="{max(pt-16, end_y-22):.1f}" width="52" height="16" rx="4" fill="var(--primary)" stroke="var(--border-ink)" stroke-width="1.5"/>'
        f'<text x="{max(pl+30, end_x-24):.1f}" y="{max(pt-5, end_y-11):.1f}" text-anchor="middle" font-size="9" font-weight="900" fill="#141412">${running:.0f}</text>'
    )
    plan_pw, plan_ph = 60, 14
    plan_px = (w - pr - plan_pw - 4) if running >= plan_cost * 1.35 else (pl + 5)
    plan_py = max(pt + 2, min(pt + ph - plan_ph - 1, plan_y - plan_ph - 2))
    plan_pill = (
        f'<rect x="{plan_px:.1f}" y="{plan_py:.1f}" width="{plan_pw}" height="{plan_ph}" rx="4" fill="var(--sun)" stroke="var(--border-ink)" stroke-width="1.4"/>'
        f'<text x="{plan_px + plan_pw/2:.1f}" y="{plan_py + 10:.1f}" text-anchor="middle" font-size="8.5" font-weight="900" fill="#141412">${plan_cost:g} PLAN</text>'
    )
    base_axis = f'<path d="M{pl} {pt+ph:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
    mult = running / plan_cost
    badge = f'{mult:.1f}× ${plan_cost:g} plan' + (f' · broke even {break_day}' if break_day else f' · {mult*100:.0f}% of plan')
    return (
        '<div class="viz-box">'
        f'<div class="row-between"><strong>Cumulative API value vs. ${plan_cost:g}/mo plan</strong>'
        f'<span class="pill pill-mint">{escape(badge)}</span></div>'
        f'<div class="kpi-sub">Total climbed to <strong>${running:,.2f}</strong> across {len(cum)} days on this phone.</div>'
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Cumulative API value over time">'
        f'{"".join(grid_svg)}'
        f'<polygon points="{area_pts}" fill="url(#area-blue)"/>'
        f'{base_axis}'
        f'<line x1="{pl}" y1="{plan_y:.1f}" x2="{w-pr}" y2="{plan_y:.1f}" stroke="var(--border-ink)" stroke-width="1.7" stroke-dasharray="6 4" opacity=".75"/>'
        f'<polyline points="{poly_pts}" fill="none" stroke="var(--border-ink)" stroke-width="2.7" stroke-linejoin="round" stroke-linecap="round"/>'
        f'{"".join(dots_svg)}{plan_pill}{end_pill}{"".join(x_svg)}</svg></div>'
    )


def speed_section_visual(speed):
    """Speed & Latency section: pastel KPI sticker tiles, model race, dual-axis SVG, context scaling."""
    if not speed or speed.get("n_calls", 0) <= 0:
        return '<div class="card"><p class="kpi-sub">No timing data recorded yet. Run a few chats in Antigravity CLI to see TTFT and tokens/sec.</p></div>'

    ceil_note = f' · {_fmt_tok(max(speed["ctx_ceilings"]))} max window' if speed.get("ctx_ceilings") else ''
    tps = f'{speed["med_tps"]:.0f}' if speed["n_speed"] else "—"
    duration = f'{speed["med_turn"]:.1f}s' if speed["n_speed"] else "—"
    tiles = (
        '<div class="fit-grid">'
        '<div class="fit-tile" style="--tile-top:var(--blue);--tile-bg:var(--tint-blue)">'
        f'<div class="fit-head"><span class="fit-icon">{icon("Clock")}</span><span class="kpi-lbl">Wait to start (TTFT)</span></div>'
        f'<div class="kpi-val">{speed["med_ttft"]:.2f}s</div>'
        f'<div class="kpi-sub">Median of {speed["n_calls"]:,} calls · 9 in 10 under {speed["p90_ttft"]:.1f}s</div></div>'
        '<div class="fit-tile" style="--tile-top:var(--mint);--tile-bg:var(--tint-mint)">'
        f'<div class="fit-head"><span class="fit-icon">{icon("Speed")}</span><span class="kpi-lbl">Output speed</span></div>'
        f'<div class="kpi-val">{tps} <span class="unit-sm">tok/s</span></div>'
        '<div class="kpi-sub">Median output speed incl. thinking</div></div>'
        '<div class="fit-tile" style="--tile-top:var(--pink);--tile-bg:var(--tint-pink)">'
        f'<div class="fit-head"><span class="fit-icon">{icon("Limits")}</span><span class="kpi-lbl">Full AI turn</span></div>'
        f'<div class="kpi-val">{duration}</div>'
        f'<div class="kpi-sub">{speed["n_speed"]:,} measured calls</div></div>'
        '</div>'
    )

    m_rows = []
    models = speed.get("models") or []
    max_tps = max((m["med_tps"] for m in models), default=1.0) or 1.0
    for idx, m in enumerate(models):
        bw = max(6.0, m["med_tps"] / max_tps * 100.0)
        col = SWATCHES[idx % len(SWATCHES)]
        m_rows.append(
            '<div class="mrank-row">'
            f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
            f'<strong>{escape(m["model"])}</strong> ({m["calls"]:,})</span>'
            f'<span><strong>{m["med_tps"]:.0f} tok/s</strong> · {m["med_ttft"]:.2f}s TTFT · {m["med_turn"]:.1f}s turn</span></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{bw:.1f}%;background:{col}"></div></div></div>'
        )
    race_block = (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Model speed race (streaming speed &amp; start wait)</strong>'
        f'<span class="pill pill-mint">{len(models)} {"model" if len(models) == 1 else "models"}</span></div>'
        '<div class="kpi-sub">Bar length shows median streaming speed (tok/s). TTFT is how long each model takes before its first token.</div>'
        f'<div class="depth-list">{"".join(m_rows)}</div></div>'
    ) if m_rows else ''

    trend_card = ''
    tdays = speed.get("trend_days") or []
    if len(tdays) >= 2:
        n = len(tdays)
        w, h = 420, 204
        pl, pr, pt, pb = 38, 42, 26, 28
        pw, ph = w - pl - pr, h - pt - pb
        max_ttft = max(max(x[1] for x in tdays) * 1.25, 2.0)
        max_sp = max(max(x[2] for x in tdays) * 1.2, 50.0)
        grid = []
        for frac in (0.0, 0.5, 1.0):
            gy = pt + ph * (1.0 - frac)
            grid.append(
                f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="var(--line)" stroke-dasharray="4 4"/>'
                f'<text x="{pl-5}" y="{gy+3:.1f}" text-anchor="end" font-size="9" font-weight="800" fill="var(--txt-blue)">{max_ttft*frac:.1f}s</text>'
                f'<text x="{w-pr+5}" y="{gy+3:.1f}" text-anchor="start" font-size="9" font-weight="800" fill="var(--txt-mint)">{max_sp*frac:.0f}</text>'
            )
        step = pw / max(1, n)
        bar_w = max(8.0, min(18.0, step * 0.56))
        bars, ttft_pts, x_lbls = [], [], []
        label_every = 1 if n <= 7 else (2 if n <= 12 else 3)
        for i, (day, ttft, tps_v, cnt) in enumerate(tdays):
            cx = pl + step * (i + 0.5)
            bh = max(4.0, (tps_v / max_sp) * ph)
            by = pt + ph - bh
            bars.append(f'<rect x="{cx - bar_w/2 + 1.4:.1f}" y="{by + 1.4:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" fill="var(--shadow-ink)" opacity=".16"/>')
            bars.append(
                f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" '
                f'fill="url(#hatch-mint)" stroke="var(--border-ink)" stroke-width="1.5">'
                f'<title>{escape(day)}: {tps_v:.0f} tok/s · {ttft:.2f}s TTFT ({cnt} calls)</title></rect>'
            )
            ty = pt + ph * (1.0 - min(max_ttft, ttft) / max_ttft)
            ttft_pts.append((cx, ty, day, ttft, tps_v, cnt))
            if label_every == 1 or (i % label_every == 0 and (n - 1 - i) >= 2) or i == n - 1:
                x_lbls.append(
                    f'<text x="{cx:.1f}" y="{h-9}" text-anchor="middle" font-size="8.5" font-weight="800" fill="var(--muted)">{escape(day[5:])}</text>'
                )
        base_axis = f'<path d="M{pl} {pt+ph:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
        pts_str = ' '.join(f'{x:.1f},{y:.1f}' for x, y, *_ in ttft_pts)
        line_svg = (
            '<g>'
            f'<polyline points="{pts_str}" fill="none" stroke="var(--border-ink)" stroke-width="4.4" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<polyline points="{pts_str}" fill="none" stroke="var(--blue)" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>'
            '</g>'
        )
        dots = ''.join(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="var(--blue)" stroke="var(--border-ink)" stroke-width="1.6">'
            f'<title>{escape(day)}: {ttft:.2f}s TTFT · {tps_v:.0f} tok/s ({cnt} calls)</title></circle>'
            for x, y, day, ttft, tps_v, cnt in ttft_pts
        )
        hdr_badges = (
            f'<rect x="{pl}" y="5.0" width="76" height="13" rx="4" fill="var(--blue)" stroke="var(--border-ink)" stroke-width="1.4"/>'
            f'<text x="{pl+38}" y="14.5" text-anchor="middle" font-size="8" font-weight="900" fill="#141412">TTFT (SEC)</text>'
            f'<rect x="{w-pr-76}" y="5.0" width="76" height="13" rx="4" fill="var(--mint)" stroke="var(--border-ink)" stroke-width="1.4"/>'
            f'<text x="{w-pr-38}" y="14.5" text-anchor="middle" font-size="8" font-weight="900" fill="#141412">SPEED (TOK/S)</text>'
        )
        if len(tdays) >= 6:
            mid_lo_tps = sorted(x[2] for x in tdays[:3])[1]
            mid_hi_tps = sorted(x[2] for x in tdays[-3:])[1]
            mid_lo_tt = sorted(x[1] for x in tdays[:3])[1]
            mid_hi_tt = sorted(x[1] for x in tdays[-3:])[1]
            pill = f'3d med: {mid_lo_tps:.0f} → {mid_hi_tps:.0f} tok/s · {mid_lo_tt:.1f}s → {mid_hi_tt:.1f}s TTFT'
        else:
            first_d, last_d = tdays[0], tdays[-1]
            pill = f'{first_d[2]:.0f} → {last_d[2]:.0f} tok/s · {first_d[1]:.1f}s → {last_d[1]:.1f}s TTFT'
        trend_card = (
            '<div class="card">'
            '<div class="row-between"><strong>Speed &amp; wait time over time</strong>'
            f'<span class="pill pill-sun">{escape(pill)}</span></div>'
            f'<div class="kpi-sub">Daily medians for <strong>{escape(speed["trend_model"])}</strong>. Task size and network conditions can also affect speed.</div>'
            f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Daily median speed and TTFT over time">'
            f'{"".join(grid)}{"".join(bars)}{base_axis}{line_svg}{dots}{hdr_badges}{"".join(x_lbls)}</svg>'
            '<div class="legend" style="margin-top:8px">'
            '<span><span class="dot" style="background:var(--mint)"></span>Median output speed (tok/s, higher is faster)</span>'
            '<span><span class="dot" style="background:var(--blue)"></span>Median wait to start (TTFT in seconds, lower is snappier)</span>'
            '</div></div>'
        )

    ctx_card = ''
    by_ctx = speed.get("by_context") or []
    if by_ctx:
        max_ct = max((t["med_ttft"] for t in by_ctx), default=1.0) or 1.0
        cols = {'quick': 'var(--blue)', 'medium': 'var(--amber)', 'deep': 'var(--lav)', 'marathon': 'var(--primary)'}
        c_rows = []
        for t in by_ctx:
            bw = max(6.0, t["med_ttft"] / max_ct * 100.0)
            col = cols.get(t["key"], 'var(--wash)')
            tps_part = f' · {t["med_tps"]:.0f} tok/s' if t["med_tps"] > 0 else ''
            c_rows.append(
                '<div class="mrank-row">'
                f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
                f'<strong>{escape(t["label"])}</strong> ({t["calls"]:,} calls)</span>'
                f'<span><strong>{t["med_ttft"]:.2f}s TTFT</strong>{tps_part}</span></div>'
                f'<div class="stack-bar stack-sm"><div style="width:{bw:.1f}%;background:{col}"></div></div></div>'
            )
        cache_note = ''
        ct = speed.get("cache_ttft")
        if ct:
            cache_note = (
                f'<div class="impact"><strong>Cached vs. fresh start wait (≥50K context)</strong>'
                f'<p>Warm cached turns (≥80% hit) started in <strong>{ct["warm"]:.2f}s</strong> ({ct["warm_n"]:,} calls) vs. '
                f'<strong>{ct["cold"]:.2f}s</strong> with under 20% cached ({ct["cold_n"]:,} calls). '
                'Chat sizes and tasks can still differ between groups.</p></div>'
            )
        ctx_card = (
            '<div class="card">'
            '<div class="row-between"><strong>Does bigger chat context slow down start time?</strong>'
            f'<span class="pill pill-lav">{escape(speed["ctx_model"])}{ceil_note}</span></div>'
            '<div class="kpi-sub">Compares median wait before first token across small vs. huge chats on the same model.</div>'
            f'<div class="depth-list">{"".join(c_rows)}</div>{cache_note}</div>'
        )

    return f'<div class="card">{tiles}{race_block}</div>{trend_card}{ctx_card}'


def tools_section_visual(tools):
    """Tools & Agentic Efficiency section: colorful KPI tiles, step mix, model bars, hatched SVG trend."""
    if not tools or tools.get("total_steps", 0) <= 0:
        return '<div class="card"><p class="kpi-sub">No step or tool history recorded yet.</p></div>'

    tiles = (
        '<div class="fit-grid">'
        '<div class="fit-tile" style="--tile-top:var(--amber);--tile-bg:var(--tint-sun)">'
        f'<div class="fit-head"><span class="fit-icon">{icon("Tools")}</span><span class="kpi-lbl">Tools per AI turn</span></div>'
        f'<div class="kpi-val">{tools["tools_per_turn"]:.2f}</div>'
        f'<div class="kpi-sub">{tools["tool_calls"]:,} tools across {tools["ai_turns"]:,} AI turns</div></div>'
        '<div class="fit-tile" style="--tile-top:var(--lav);--tile-bg:var(--tint-lav)">'
        f'<div class="fit-head"><span class="fit-icon">{icon("Chat")}</span><span class="kpi-lbl">Work per message</span></div>'
        f'<div class="kpi-val">{tools["turns_per_prompt"]:.1f}× <span class="unit-sm">turns</span></div>'
        f'<div class="kpi-sub">{tools["tools_per_prompt"]:.1f} tools/msg ({tools["user_prompts"]:,} messages)</div></div>'
        '<div class="fit-tile" style="--tile-top:var(--mint);--tile-bg:var(--tint-mint)">'
        f'<div class="fit-head"><span class="fit-icon">{icon("Shield")}</span><span class="kpi-lbl">Step reliability</span></div>'
        f'<div class="kpi-val">{tools["success_pct"]:.1f}%</div>'
        f'<div class="kpi-sub">{tools["error_steps"]:,} errors / {tools["total_steps"]:,} steps · med {tools["med_tool_s"]:.2f}s</div></div>'
        '</div>'
    )

    tot = max(1, tools["total_steps"])
    other_steps = max(0, tot - tools["user_prompts"] - tools["ai_turns"] - tools["tool_calls"])
    parts = [
        ("Your messages", tools["user_prompts"], "var(--blue)"),
        ("AI turns", tools["ai_turns"], "var(--primary)"),
        ("Tool actions", tools["tool_calls"], "var(--amber)"),
        ("System &amp; compactions", other_steps, "var(--lav)"),
    ]
    segs = ''.join(
        f'<div style="width:{cnt/tot*100:.2f}%;background:{col}" title="{lbl}: {cnt:,} ({cnt/tot*100:.1f}%)"></div>'
        for lbl, cnt, col in parts if cnt > 0
    )
    leg = ''.join(
        f'<span><span class="dot" style="background:{col}"></span>{lbl}: <strong>{cnt:,}</strong> ({cnt/tot*100:.0f}%)</span>'
        for lbl, cnt, col in parts if cnt > 0
    )
    comp_pill = f'{tools["compactions"]:,} compactions · 9 in 10 tools under {tools["p90_tool_s"]:.1f}s'
    mix_block = (
        '<div class="viz-box">'
        '<div class="row-between"><strong>How every chat breaks down into steps</strong>'
        f'<span class="pill pill-sun">{escape(comp_pill)}</span></div>'
        '<div class="kpi-sub">Shows the agentic multiplier — one prompt from you fans out into multiple AI turns and tool actions.</div>'
        f'<div class="stack-bar" style="margin-top:10px">{segs}</div>'
        f'<div class="legend">{leg}</div></div>'
    )

    m_card = ''
    models = tools.get("models") or []
    if models:
        max_r = max((m["tools_per_turn"] for m in models), default=1.0) or 1.0
        rows = []
        for idx, m in enumerate(models):
            bw = 0.0 if m["tools_per_turn"] <= 0 else max(6.0, m["tools_per_turn"] / max_r * 100.0)
            col = SWATCHES[idx % len(SWATCHES)]
            bar = f'<div style="width:{bw:.1f}%;background:{col}"></div>' if bw > 0 else ''
            dur_part = f' · med {m["med_tool_s"]:.2f}s' if m["med_tool_s"] > 0 else ''
            rows.append(
                '<div class="mrank-row">'
                f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
                f'<strong>{escape(m["model"])}</strong> ({m["turns"]:,} turns)</span>'
                f'<span><strong>{m["tools_per_turn"]:.2f} tools/turn</strong> · {m["tools"]:,} tools{dur_part}</span></div>'
                f'<div class="stack-bar stack-sm">{bar}</div></div>'
            )
        m_card = (
            '<div class="card">'
            '<div class="row-between"><strong>Tool calls per AI turn by model</strong>'
            f'<span class="pill pill-lav">{len(models)} {"model" if len(models) == 1 else "models"}</span></div>'
            '<div class="kpi-sub">This counts actions. More tools can reflect a harder task. Fewer tools alone can’t tell you whether a model did a better job.</div>'
            f'<div class="depth-list">{"".join(rows)}</div></div>'
        )

    trend_card = ''
    daily = tools.get("daily") or []
    if len(daily) >= 2:
        w, h = 420, 164
        pl, pr, pt, pb = 40, 20, 26, 26
        pw, ph = w - pl - pr, h - pt - pb
        max_v = max(max(x[1] for x in daily) * 1.22, 1.0)
        avg_r = tools["tools_per_turn"]
        pts = []
        for i, (day, ratio, t_cnt, tn_cnt, pr_cnt) in enumerate(daily):
            x = pl + pw * i / max(1, len(daily) - 1)
            y = pt + ph * (1.0 - ratio / max_v)
            pts.append((x, y, day, ratio, t_cnt, tn_cnt, pr_cnt))
        poly = ' '.join(f'{x:.1f},{y:.1f}' for x, y, *_ in pts)
        area = f'{pl:.1f},{pt+ph:.1f} ' + poly + f' {pts[-1][0]:.1f},{pt+ph:.1f}'
        avg_y = pt + ph * (1.0 - min(max_v, avg_r) / max_v)
        grid = []
        for tv in (0.0, max_v / 2.0, max_v):
            gy = pt + ph * (1.0 - tv / max_v)
            grid.append(
                f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="var(--line)" stroke-dasharray="4 4"/>'
                f'<text x="{pl-6}" y="{gy+3:.1f}" text-anchor="end" font-size="9" font-weight="800" fill="var(--muted)">{tv:.1f}</text>'
            )
        x_idxs = sorted({0, len(pts) // 2, len(pts) - 1})
        x_lbls = [
            f'<text x="{pts[i][0]:.1f}" y="{h-7}" text-anchor="middle" font-size="9" font-weight="800" fill="var(--muted)">{escape(pts[i][2][5:])}</text>'
            for i in x_idxs
        ]
        dots = ''.join(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="var(--sun)" stroke="var(--border-ink)" stroke-width="1.6">'
            f'<title>{escape(day)}: {ratio:.2f} tools/turn ({t_cnt:,} tools · {tn_cnt:,} turns · {pr_cnt:,} prompts)</title></circle>'
            for x, y, day, ratio, t_cnt, tn_cnt, pr_cnt in pts
        )
        avg_pw, avg_ph = 76, 13
        avg_px = w - pr - avg_pw
        avg_pill = (
            f'<line x1="{avg_px-14:.1f}" y1="11.5" x2="{avg_px-3:.1f}" y2="11.5" stroke="var(--border-ink)" stroke-width="1.5" stroke-dasharray="3 2"/>'
            f'<rect x="{avg_px:.1f}" y="5.0" width="{avg_pw}" height="{avg_ph}" rx="4" fill="var(--sun)" stroke="var(--border-ink)" stroke-width="1.4"/>'
            f'<text x="{avg_px+avg_pw/2:.1f}" y="14.5" text-anchor="middle" font-size="8" font-weight="900" fill="#141412">AVG {avg_r:.2f}/TURN</text>'
        )
        base_axis = f'<path d="M{pl} {pt+ph:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
        trend_card = (
            '<div class="card">'
            '<div class="row-between"><strong>Tool intensity over time (tools per AI turn)</strong>'
            f'<span class="pill pill-sun">{len(daily)} active days</span></div>'
            '<div class="kpi-sub">Daily average across models. Open Week for same-model comparisons.</div>'
            f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Daily tool calls per AI turn">'
            f'{"".join(grid)}'
            f'<polygon points="{area}" fill="url(#area-amber)"/>'
            f'{base_axis}'
            f'<line x1="{pl}" y1="{avg_y:.1f}" x2="{w-pr}" y2="{avg_y:.1f}" stroke="var(--border-ink)" stroke-width="1.5" stroke-dasharray="5 4" opacity=".7"/>'
            f'<polyline points="{poly}" fill="none" stroke="var(--border-ink)" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>'
            f'{dots}{avg_pill}{"".join(x_lbls)}</svg></div>'
        )

    return f'<div class="card">{tiles}{mix_block}</div>{m_card}{trend_card}'


def plan_value_visual(caps, monthly_pace_usd, monthly_pace_pools=None, paid_inr=None, fx=85, plan_cost=20.0):
    """Plan allowance (5h / weekly / monthly API-equivalent) + subsidisation & headroom cards."""
    if not caps:
        return ''
    g5, gw = float(caps["gemini_5h"]), float(caps["gemini_weekly"])
    p5, pw = float(caps["3p_5h"]), float(caps["3p_weekly"])
    g_mo = gw * 30.0 / 7.0
    p_mo = pw * 30.0 / 7.0
    tot_5h = g5 + p5
    tot_wk = gw + pw
    tot_mo = g_mo + p_mo
    g_ratio = gw / g5 if g5 > 0 else 0.0
    p_ratio = pw / p5 if p5 > 0 else 0.0

    max_mult = tot_mo / plan_cost if plan_cost > 0 else 0.0
    allow_card = (
        '<div class="card">'
        '<div class="row-between"><strong>What your plan gives (API-equivalent allowance)</strong>'
        f'<span class="pill pill-mint">~${tot_mo:,.0f}/mo · {max_mult:.1f}× ${plan_cost:g} plan</span></div>'
        '<div class="kpi-sub">Observed reference limits at public API list prices (monthly = weekly × 30/7).</div>'
        '<div class="fit-grid">'
        '<div class="fit-tile" style="--tile-top:var(--blue);--tile-bg:var(--tint-blue)">'
        '<div class="kpi-lbl">5-hour window</div>'
        f'<div class="kpi-val">~${tot_5h:.2f}</div>'
        f'<div class="kpi-sub">Gemini ${g5:g} · Claude &amp; GPT ~${p5:.2f}</div></div>'
        '<div class="fit-tile" style="--tile-top:var(--lav);--tile-bg:var(--tint-lav)">'
        '<div class="kpi-lbl">Weekly (7 days)</div>'
        f'<div class="kpi-val">~${tot_wk:.2f}</div>'
        f'<div class="kpi-sub">Gemini ${gw:g} ({g_ratio:g}:1) · Claude &amp; GPT ~${pw:.2f} ({p_ratio:.0f}:1)</div></div>'
        '<div class="fit-tile" style="--tile-top:var(--mint);--tile-bg:var(--tint-mint)">'
        '<div class="kpi-lbl">30-day month</div>'
        f'<div class="kpi-val">~${tot_mo:,.0f}</div>'
        f'<div class="kpi-sub">Gemini ~${g_mo:,.0f} · Claude &amp; GPT ~${p_mo:,.0f}</div></div>'
        '</div></div>'
    )

    pace = max(0.0, float(monthly_pace_usd or 0.0))
    pace_mult = pace / plan_cost if plan_cost > 0 else 0.0
    if pace > plan_cost:
        sub_usd = pace - plan_cost
        sub_pct = sub_usd / pace * 100.0
        pace_tag = f'<strong>${pace:,.0f}/mo</strong> · {pace_mult:.1f}× (${sub_usd:,.0f}/mo subsidised · {sub_pct:.0f}% covered)'
        hdr_pill = f'{pace_mult:.1f}× plan · {sub_pct:.0f}% subsidised'
    elif pace > 0:
        pace_tag = f'<strong>${pace:,.0f}/mo</strong> · {pace_mult:.1f}× plan (below ${plan_cost:g}/mo list price)'
        hdr_pill = f'{pace_mult:.1f}× ${plan_cost:g} plan'
    else:
        pace_tag = '<strong>$0/mo</strong> · waiting for local usage'
        hdr_pill = f'Up to {max_mult:.1f}× ${plan_cost:g} plan'

    max_sub_usd = max(0.0, tot_mo - plan_cost)
    max_sub_pct = (max_sub_usd / tot_mo * 100.0) if tot_mo > 0 else 0.0
    scale_max = max(tot_mo, pace, plan_cost, 1.0)
    w_pay = max(4.0, plan_cost / scale_max * 100.0)
    w_pace = 0.0 if pace <= 0 else max(4.0, pace / scale_max * 100.0)
    w_cap = max(4.0, tot_mo / scale_max * 100.0)

    inr_note = ''
    if paid_inr and paid_inr > 0 and fx and fx > 0:
        paid_usd = paid_inr / fx
        inr_pace_x = pace / paid_usd if paid_usd > 0 else 0.0
        inr_cap_x = tot_mo / paid_usd if paid_usd > 0 else 0.0
        inr_cov = (1.0 - paid_usd / pace) * 100.0 if pace > paid_usd else 0.0
        inr_note = (
            f'<div class="impact"><strong>Against your ₹{paid_inr:g}/mo bill (~${paid_usd:.2f}/mo at ₹{fx:g}/USD)</strong>'
            f'<div>Your pace is <strong>{inr_pace_x:.1f}×</strong> what you pay ({inr_cov:.0f}% subsidised) · '
            f'full allowance is <strong>{inr_cap_x:.0f}×</strong>.</div></div>'
        )

    used_pct = (pace / tot_mo * 100.0) if tot_mo > 0 else 0.0
    headroom = max(0.0, tot_mo - pace)
    used_rows = [
        ("Combined monthly allowance", pace, tot_mo, "var(--blue)",
         f'<strong>{used_pct:.0f}%</strong> used · ${headroom:,.0f}/mo headroom' if pace <= tot_mo else f'<strong>{used_pct:.0f}%</strong> of combined reference'),
    ]
    if monthly_pace_pools and len(monthly_pace_pools) == 2:
        g_pace, p_pace = max(0.0, float(monthly_pace_pools[0])), max(0.0, float(monthly_pace_pools[1]))
        if g_mo > 0:
            used_rows.append(("Gemini pool", g_pace, g_mo, "var(--mint)", f'<strong>{g_pace/g_mo*100:.0f}%</strong> (${g_pace:,.0f} / ~${g_mo:,.0f})'))
        if p_mo > 0:
            used_rows.append(("Claude & GPT pool", p_pace, p_mo, "var(--lav)", f'<strong>{p_pace/p_mo*100:.0f}%</strong> (${p_pace:,.0f} / ~${p_mo:,.0f})'))

    used_html = ''.join(
        '<div class="mrank-row">'
        f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
        f'<strong>{escape(lbl)}</strong></span><span>{meta}</span></div>'
        f'<div class="stack-bar stack-sm"><div style="width:{min(100.0, max(0.0 if val <= 0 else 3.0, val / max(1.0, cap) * 100.0)):.1f}%;background:{col}"></div></div></div>'
        for lbl, val, cap, col, meta in used_rows
    )

    yr_line = (
        f'<p class="kpi-sub" style="margin-top:8px"><strong>Yearly view:</strong> '
        f'At your 30-day pace, that is <strong>~${pace*12:,.0f}/yr</strong> of API-equivalent value on a '
        f'<strong>${plan_cost*12:,.0f}/yr</strong> plan (full allowance ceiling ~${tot_mo*12:,.0f}/yr).</p>'
    )

    sub_card = (
        '<div class="card">'
        '<div class="row-between"><strong>Plan subsidisation &amp; allowance used</strong>'
        f'<span class="pill pill-sun">{escape(hdr_pill)}</span></div>'
        '<div class="kpi-sub">Monthly plan price vs. your 30-day API-value pace and full observed ceiling.</div>'
        '<div class="depth-list">'
        '<div class="mrank-row">'
        f'<div class="row-between kpi-sub"><span><span class="dot" style="background:var(--amber)"></span><strong>Plan price</strong></span>'
        f'<span><strong>${plan_cost:g}/mo</strong> (Google AI Pro list price)</span></div>'
        f'<div class="stack-bar stack-sm"><div style="width:{w_pay:.1f}%;background:var(--amber)"></div></div></div>'
        '<div class="mrank-row">'
        f'<div class="row-between kpi-sub"><span><span class="dot" style="background:var(--blue)"></span><strong>Your 30-day pace</strong></span>'
        f'<span>{pace_tag}</span></div>'
        f'<div class="stack-bar stack-sm">{f"<div style=\"width:{w_pace:.1f}%;background:var(--blue)\"></div>" if w_pace > 0 else ""}</div></div>'
        '<div class="mrank-row">'
        f'<div class="row-between kpi-sub"><span><span class="dot" style="background:var(--mint)"></span><strong>Full monthly allowance</strong></span>'
        f'<span><strong>~${tot_mo:,.0f}/mo</strong> · {max_mult:.1f}× (${max_sub_usd:,.0f}/mo max subsidy · {max_sub_pct:.0f}% covered)</span></div>'
        f'<div class="stack-bar stack-sm"><div style="width:{w_cap:.1f}%;background:var(--mint)"></div></div></div>'
        '</div>'
        f'{inr_note}'
        '<div class="viz-sub">'
        '<div class="row-between"><strong>How much of your monthly allowance you use</strong></div>'
        f'<div class="depth-list">{used_html}</div>{yr_line}</div></div>'
    )
    return allow_card + sub_card

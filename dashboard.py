"""Self-contained, offline Color Sketchbook × Neobrutalism HTML for the usage report."""
import math
from datetime import datetime
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCT = "Antigravity"
ANCHORS = ("overview", "quota", "value", "activity", "models", "changes", "advanced")
TAB_IDS = ("t-overview", "t-quota", "t-value", "t-activity", "t-models", "t-changes")
NAV_LABELS = ("Home", "Quota", "Value", "Usage", "Models", "Changes")

ICONS = {
    "Home": "M3 10L12 2L21 10V21H15V14H9V21H3Z",
    "Quota": "M3 18a10 10 0 1 1 18 0H3ZM12 14l5-6M12 14h.01",
    "Usage": "M2 12h5l3-9 4 18 3-9h5",
    "Value": "M3 6h18v14H3zM3 6l15-3v3M21 11h-6v4h6M17 13h.1",
    "Activity": "M2 12h5l3-9 4 18 3-9h5",
    "Changes": "M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14ZM15 15l6 6M6 11l3-3 2 2 3-3",
    "Overview": "M3 18a10 10 0 1 1 18 0H3ZM12 14l5-6M12 14h.01",
    "Usage": "M2 12h5l3-9 4 18 3-9h5",
    "Models": "M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5",
    "Performance": "M13 2 3 14h7l-1 8 10-12h-7l1-8Z",
    "Limits": "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z",
    "Cache": "M4 6c0 1.7 3.6 3 8 3s8-1.3 8-3-3.6-3-8-3-8 1.3-8 3ZM4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6",
    "Speed": "M13 2 3 14h7l-1 8 10-12h-7l1-8Z",
    "Tools": "M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76Z",
    "Pace": "M4 19h16M7 15v-4M12 15V7M17 15v-6",
    "Clock": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 6v6l4 2",
    "Chat": "M4 5h16v11H8l-4 4V5Z",
    "Check": "M20 6 9 17l-5-5",
    "Shield": "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z",
    "Target": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM12 12h.01",
    "Sliders": "M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6",
}

SWATCHES = ("var(--blue)", "var(--lav)", "var(--mint)", "var(--amber)", "var(--pink)")


def _hatch_pattern(pid, bg, stripe="var(--border-ink)", op=".18", rot="45"):
    return (
        f'<pattern id="{pid}" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate({rot})">'
        f'<rect width="8" height="8" fill="{bg}"/>'
        f'<line x1="0" y1="0" x2="0" y2="8" stroke="{stripe}" stroke-opacity="{op}" stroke-width="2"/>'
        "</pattern>"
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
    + "</defs></svg>"
)


def icon(name):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


def _mini_star(cx, cy, r=4.6, fill="var(--sun)"):
    pts = []
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.44
        pts.append(f"{cx + rad * math.cos(ang):.1f},{cy + rad * math.sin(ang):.1f}")
    return (
        f'<polygon points="{" ".join(pts)}" fill="{fill}" '
        'stroke="var(--border-ink)" stroke-width="1.2" stroke-linejoin="round"/>'
    )


def _fmt_usd(v):
    if v < 0.01:
        return "&lt;$0.01"
    return f"${v:.2f}"


def _fmt_fit(n):
    if n >= 10:
        return f"~{round(n):,}"
    if n >= 1:
        return f"~{n:.1f}"
    return f"{n:.2f}"


def _fmt_tok(n):
    if n >= 1e9:
        return f"{n/1e9:.2f}B"
    if n >= 1e6:
        return f"{n/1e6:.2f}M"
    if n >= 1e3:
        return f"{n/1e3:.1f}K"
    return f"{int(n)}"


def _fmt_rate(r):
    if r <= 0:
        return "$0"
    if r >= 1:
        return f"${r:.0f}" if abs(r - round(r)) < 1e-6 else f"${r:.2f}"
    return f"${r:.3f}".rstrip("0").rstrip(".")


def header(plan, updated, metadata):
    art = (HERE / "mascot.svg").read_text()
    tabs = tuple(zip(TAB_IDS, NAV_LABELS))
    radios = "".join(
        f'<input type="radio" name="tab" id="{tid}" class="sr-only" '
        f'aria-label="{name}"{" checked" if tid == "t-overview" else ""}>'
        for tid, name in tabs + (("t-advanced", "Advanced"), ("t-all", "All"))
    )
    nav = "".join(
        f'<label for="{tid}">{icon(name)}<span>{name}</span></label>'
        for tid, name in tabs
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
      <div class="meta"><span class="stamp">Updated {escape(updated)}</span><span class="metadata">{escape(metadata)}</span></div>
    </div>
  </div>
  <div class="hero-actions">
    <label for="t-advanced" class="adv-btn" title="Open infrequently needed diagnostics">⚙ Advanced</label>
    <label for="t-all" class="all-btn" title="Show all sections on one page">⊞ All</label>
    <label for="theme-flip" class="theme-btn" title="Switch between light and dark theme" aria-label="Switch theme">◐ Theme</label>
  </div>
</header>
<nav class="tabs" aria-label="Report sections"><div class="tabs-rail">{nav}</div></nav>"""


def heading(anchor, title):
    if anchor == "advanced":
        badge = "ADV"
    else:
        badge = f"{ANCHORS.index(anchor) + 1:02d}"
    return f'<section id="{anchor}"><h2><span class="index">{badge}</span>{escape(title)}</h2>'


# ---------------------------------------------------------------------------
# Tab 1: Overview
# ---------------------------------------------------------------------------
def overview(banner_cls, title, subtitle, notes, heading_title="Overview", anchor="overview"):
    """Open status banner — preserves <span>Title</span> for agy-watch publish guard."""
    mark = {"banner-ok": "✓", "banner-warn": "!"}.get(banner_cls, "i")
    detail = f'<p class="banner-sub">{escape(subtitle)}</p>' if subtitle else ""
    notes_html = f'<ul class="banner-notes">{notes}</ul>' if notes else ""
    signal = f'<span class="signal" aria-hidden="true">{mark}</span>'
    return (
        heading(anchor, heading_title)
        + f'<div class="banner {banner_cls}">'
        + f'<div class="banner-head">{signal}<span>{escape(title)}</span></div>'
        + f"{detail}{notes_html}</div>"
    )


def _kpi_tile(tone, label, icon_name, value, sub):
    return (
        f'<div class="kpi-tile {tone}">'
        f'<div class="kpi-tile-head"><span class="kpi-tile-lbl">{escape(label)}</span>'
        f'<span class="kpi-glyph">{icon(icon_name)}</span></div>'
        f'<div class="kpi-tile-val">{value}</div>'
        f'<div class="kpi-tile-sub">{escape(sub)}</div></div>'
    )


def _overview_kpi_strip(week, stats, live_quota, forecast):
    tiles = []
    # 1. Lowest live quota
    if live_quota:
        if live_quota.get("ok"):
            lowest = None
            for pool in live_quota.get("pools") or ():
                for short_lbl, rem in (("5h", pool.get("rem_5h")), ("week", pool.get("rem_weekly"))):
                    if rem is None:
                        continue
                    frac = max(0.0, min(1.0, float(rem)))
                    if lowest is None or frac < lowest[0]:
                        lowest = (frac, pool["name"], short_lbl)
            if lowest is not None:
                pct = lowest[0] * 100.0
                tone = "tone-mint" if pct >= 50 else ("tone-amber" if pct >= 20 else "tone-primary")
                tiles.append(_kpi_tile(tone, "Lowest quota", "Overview", f"{pct:.1f}%", f"{lowest[1]} · {lowest[2]} left"))
        else:
            tiles.append(_kpi_tile("tone-amber", "Live quota", "Overview", "—", "Offline / unavailable"))

    # 2. Safe daily budget until reset (Est.)
    hl = forecast.get("headline") if (forecast and forecast.get("ok")) else None
    if hl:
        mode = hl["safe_mode"]
        if mode == "idle":
            tiles.append(_kpi_tile("tone-mint", "Safe daily budget", "Target", f'~${hl["base_daily_usd"]:.0f}<span class="unit-sm">/d</span>', f'{hl["name"]} full · ref pace'))
        elif mode == "empty":
            tiles.append(_kpi_tile("tone-primary", "Safe daily budget", "Target", "$0", f'{hl["name"]} · wait for reset'))
        elif mode == "daily" and hl["safe_daily_usd"] is not None:
            tone = "tone-primary" if hl["wk_status"] == "at_risk" else ("tone-amber" if hl["safe_daily_usd"] < hl["base_daily_usd"] * 0.85 else "tone-mint")
            tiles.append(_kpi_tile(tone, "Safe budget (est.)", "Target", f'~${hl["safe_daily_usd"]:.2f}<span class="unit-sm">/d</span>', f'{hl["name"]} · vs ${hl["base_daily_usd"]:.0f}/d ref'))
        elif mode in ("under_24h", "imminent") and hl["rem_wk_usd"] is not None:
            tone = "tone-primary" if hl["wk_status"] == "at_risk" else "tone-amber"
            tiles.append(_kpi_tile(tone, "Left to reset (est.)", "Target", f'~${hl["rem_wk_usd"]:.2f}', f'{hl["name"]} · {hl["reset_weekly"]}'))
        else:
            tiles.append(_kpi_tile("tone-blue", "Safe daily budget", "Target", "—", f'{hl["name"]} · reset unknown'))
    elif live_quota and not live_quota.get("ok"):
        tiles.append(_kpi_tile("tone-blue", "Safe daily budget", "Target", "—", "Needs live quota"))

    if week and "today" in week:
        cur = week["today"]
        sub = f'From 12 AM · {cur["calls"]:,} calls'
        tiles.append(_kpi_tile("tone-blue", "Today", "Usage", f'${cur["cost"]:,.2f}', sub))

    # 4. Cache efficiency
    if stats and stats.get("calls"):
        fresh_pct = max(0.0, 100.0 - stats["cache_hit_pct"])
        tiles.append(_kpi_tile(
            "tone-mint", "Overall cache", "Cache",
            f'{stats["cache_hit_pct"]:.1f}%',
            f'{fresh_pct:.1f}% fresh input',
        ))

    if not tiles:
        return ""
    return f'<div class="kpi-strip">{"".join(tiles)}</div>'


def _quota_dial_svg(frac, color_var, hatch_id):
    r = 40.0
    cx, cy = 54.0, 52.0
    arc_len = math.pi * r
    dash = arc_len * max(0.0, min(1.0, frac))
    d = f"M {cx - r:.1f} {cy:.1f} A {r:.1f} {r:.1f} 0 0 1 {cx + r:.1f} {cy:.1f}"
    pct = frac * 100.0
    return (
        '<svg class="dial-svg" viewBox="0 0 108 66" role="img" aria-hidden="true">'
        f'<path d="{d}" fill="none" stroke="var(--border-ink)" stroke-width="15" stroke-linecap="round"/>'
        f'<path d="{d}" fill="none" stroke="url(#{hatch_id})" stroke-width="11" stroke-linecap="round"/>'
        f'<path d="{d}" fill="none" stroke="var(--{color_var})" stroke-width="11" stroke-linecap="round" '
        f'stroke-dasharray="{dash:.2f} {arc_len:.2f}"/>'
        f'<text x="{cx:.0f}" y="{cy - 4:.0f}" text-anchor="middle" font-size="16" font-weight="900" fill="var(--ink)">{pct:.1f}%</text>'
        f'<text x="{cx:.0f}" y="{cy + 9:.0f}" text-anchor="middle" font-size="7.5" font-weight="800" fill="var(--muted)">LEFT</text>'
        "</svg>"
    )


def live_quota_card(live_quota, forecast=None):
    """Live 5h & weekly remaining dials paired with safe daily budgets & exhaustion forecasts."""
    if not live_quota:
        return ""
    if not live_quota.get("ok"):
        if live_quota.get("reason") == "schema":
            return (
                '<div class="card live-quota">'
                '<div class="row-between"><span class="kpi-lbl">Live quota &amp; forecasts</span>'
                '<span class="pill pill-primary">Format changed</span></div>'
                "<h3>Live quota bucket names changed</h3>"
                '<p class="kpi-sub"><code>agy usage --json</code> succeeded with a new format — update <code>check_usage.py</code>.</p></div>'
            )
        return (
            '<div class="card live-quota">'
            '<div class="row-between"><span class="kpi-lbl">Live quota &amp; forecasts</span>'
            '<span class="pill pill-sun">Unavailable</span></div>'
            "<h3>Live quota couldn’t be read</h3>"
            '<p class="kpi-sub">Run <code>agy usage</code> when online to restore live dials, safe budgets, and exhaustion forecasts.</p></div>'
        )
    pools = live_quota.get("pools") or ()
    if not pools:
        return ""
    fc_by_name = {}
    if forecast and forecast.get("ok"):
        for fp in forecast.get("pools") or ():
            fc_by_name[fp["name"]] = fp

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
        if not dials:
            continue

        fp = fc_by_name.get(pool["name"])
        fc_html = ""
        if fp:
            head_bits = []
            if fp["rem_5h_usd"] is not None:
                head_bits.append(f'5h ~${fp["rem_5h_usd"]:.2f} / ${fp["cap_5h"]:g}')
            if fp["rem_wk_usd"] is not None:
                head_bits.append(f'Week ~${fp["rem_wk_usd"]:.2f} / ${fp["cap_wk"]:g}')
            head_line = (
                f'<div class="fc-row"><span class="tag">Est. left</span> <strong>{" · ".join(head_bits)}</strong></div>'
                if head_bits else ""
            )
            budget_line = (
                f'<div class="fc-row"><span class="tag">Safe pace</span> <strong>{escape(fp["safe_label"])}</strong></div>'
                if fp["safe_mode"] != "unpriced" else ""
            )
            fc_cls = "fc-risk" if fp["wk_status"] in ("at_risk", "exhausted") else ("fc-ok" if fp["wk_status"] == "on_track" else "fc-calm")
            notes = []
            if fp["wk_note"]:
                notes.append(f'<div class="fc-note {fc_cls}">{escape(fp["wk_note"])}</div>')
            if fp["s5_status"] in ("at_risk", "exhausted") and fp["s5_note"]:
                notes.append(f'<div class="fc-note fc-risk">{escape(fp["s5_note"])}</div>')
            fc_html = f'<div class="forecast-box">{head_line}{budget_line}{"".join(notes)}</div>'

        status_tag = ""
        if fp:
            risks = [name for name, key in (("5h", "s5_status"), ("Week", "wk_status"))
                     if fp[key] in ("at_risk", "exhausted")]
            if risks:
                status_tag = f'<span class="tag tag-warn">Check {" + ".join(risks)}</span>'
            elif fp["wk_status"] == "on_track":
                status_tag = '<span class="tag tag-g">Week on track</span>'
            elif fp["wk_status"] == "idle":
                status_tag = '<span class="tag">Week full</span>'
        groups.append(
            f'<div class="pace-pool"><div class="pool-head"><strong>{escape(pool["name"])}</strong>{status_tag}</div>'
            f'<div class="dial-grid">{"".join(dials)}</div>{fc_html}</div>'
        )
    if not groups:
        return ""

    if lowest and lowest[0] >= 0.80:
        headline = "Plenty of live quota left across pools."
        pill_cls, pill_txt, tone_cls = "pill-mint", "Plenty left", "tone-mint"
    elif lowest:
        low_pct = lowest[0] * 100.0
        headline = f'{escape(lowest[1])} is lowest: {low_pct:.1f}% left ({lowest[2]}).'
        pill_cls = "pill-mint" if low_pct >= 50 else ("pill-sun" if low_pct >= 20 else "pill-primary")
        tone_cls = "tone-mint" if low_pct >= 50 else ("tone-amber" if low_pct >= 20 else "tone-primary")
        pill_txt = f"{low_pct:.1f}% lowest"
    else:
        headline = "Live quota snapshot."
        pill_cls, pill_txt, tone_cls = "pill-blue", "Live", "tone-blue"

    return (
        f'<div class="card live-quota {tone_cls}">'
        f'<div class="row-between"><span class="kpi-lbl">Live quota · observed % &amp; est. forecasts</span>'
        f'<span class="pill {pill_cls}">{pill_txt}</span></div>'
        f'<h3>{headline}</h3>{"".join(groups)}'
        '<p class="kpi-sub">Dials and reset times are observed live. Dollar headroom, safe daily budgets, and exhaustion forecasts are estimates.</p></div>'
    )


def situation_brief_card(brief):
    """Plain-English situation summary and evidence-based next steps for 5-second clarity."""
    if not brief:
        return ""
    bullets = brief.get("bullets") or ()
    actions = brief.get("actions") or ()
    bullet_html = "".join(
        f'<li><span class="brief-k">{escape(k)}</span><span>{escape(txt)}</span></li>'
        for k, txt in bullets
    )
    action_html = "".join(f"<li>{escape(a)}</li>" for a in actions)
    return (
        '<div class="card brief-card">'
        '<div class="row-between"><span class="kpi-lbl">Plain-English summary</span>'
        '<span class="pill pill-sun">At a glance</span></div>'
        "<h3>What’s happening right now</h3>"
        f'<ul class="brief-list">{bullet_html}</ul>'
        '<div class="next-steps">'
        f'<div class="next-head">{icon("Check")}<strong>What to do next</strong></div>'
        f"<ul>{action_html}</ul></div></div>"
    )


def workload_fit_card(week):
    """Compare local activity in active quota cycles with the full references."""
    if not week or not week.get("full_week"):
        return ""
    if week.get("excluded") or not week.get("history_ok", True):
        return ('<div class="card"><strong>Does your workload fit?</strong>'
                '<p class="kpi-sub">Comparison paused while local records are incomplete.</p></div>')
    tiles = []
    for pool in week["pools"]:
        burst, weekly = pool["burst"] / pool["short"], pool["cost"] / pool["weekly"]
        peak = max(burst, weekly)
        if peak <= 0:
            continue
        window = "5h" if burst > weekly else "Weekly"
        if peak > 1 + 1e-9:
            verdict, tone = "Above reference", "primary"
            if min(burst, weekly) > 1 + 1e-9:
                tip = "Both windows exceeded their references."
            elif burst > weekly:
                tip = "Spread out heavy sessions to lower the 5h peak."
            else:
                tip = "Reducing total weekly usage would help more than spacing out sessions."
        else:
            verdict, tone = ("Near limit", "sun") if peak >= .85 else ("Within both", "mint")
            gap = (pool["short"] - pool["burst"] if burst > weekly else pool["weekly"] - pool["cost"])
            tip = (f"{window} usage reached the reference." if gap < .005
                   else f"{window} usage came closest, ${gap:.2f} below the reference.")
            if abs(burst - weekly) < .01:
                tip = "Both windows used a similar share of their allowance."
        bars = []
        for name, share, cost in (("5-hour quota", burst, pool["burst"]), ("Weekly quota", weekly, pool["cost"])):
            color = "primary" if share > 1 + 1e-9 else ("amber" if share >= .85 else "mint")
            bars.append(
                f'<div class="row-between kpi-sub"><strong>{name}</strong><span>${cost:.2f} · <b>{share:.1%}</b></span></div>'
                f'<div class="bar-wrap"><div class="bar-fill" style="width:{min(1, share):.2%};background:var(--{color})"></div></div>'
            )
        tiles.append(
            '<div class="research-box fit-pool">'
            f'<div class="row-between"><strong>{escape(pool["name"])}</strong>'
            f'<span class="pill pill-{tone}">{verdict}</span></div>'
            f'{"".join(bars)}<p class="kpi-sub">{tip}</p></div>'
        )
    if not tiles:
        return ""
    return (
        '<div class="card workload-fit"><div class="row-between"><strong>Does your workload fit?</strong>'
        '<span class="pill pill-blue">Active quotas</span></div>'
        f'<div class="research-grid">{"".join(tiles)}</div>'
        '<p class="kpi-sub research-note">Phone usage at API prices vs. full reference allowances. '
        'Starts are estimated from Google’s reset times. Check the live meters for remaining quota.</p></div>'
    )


def overview_view(analysis, stats, live_quota):
    week = analysis.get("overview")
    forecast = analysis.get("forecast")
    brief = analysis.get("brief")
    strip = _overview_kpi_strip(week, stats, live_quota, forecast)
    lq = live_quota_card(live_quota, forecast=forecast)
    sb = situation_brief_card(brief)
    cards = "".join(c for c in (lq, sb) if c)
    grid = f'<div class="overview-grid">{cards}</div>' if cards else ""
    return strip + grid + workload_fit_card(week)


# ---------------------------------------------------------------------------
# Tab 2: Usage
# ---------------------------------------------------------------------------
def daily_spend_chart(day_items, spike_days=None, daily_budget=17.14, budget_label="Daily ref budget"):
    """Hand-sketched SVG bar chart of daily consumption with unusual spikes highlighted."""
    if not day_items:
        return ""
    spike_days = set(spike_days or ())
    n = len(day_items)
    w, h = 420, 188
    pl, pr, pt, pb = 38, 16, 26, 28
    pw, ph = w - pl - pr, h - pt - pb
    max_cost = max(max((d["cost"] for _, d in day_items), default=0.0), daily_budget * 1.15, 1.0) * 1.12

    grid = []
    for frac in (0.0, 0.5, 1.0):
        gy = pt + ph * (1.0 - frac)
        val_usd = max_cost * frac
        grid.append(
            f'<line x1="{pl}" y1="{gy:.1f}" x2="{w-pr}" y2="{gy:.1f}" stroke="var(--line)" stroke-dasharray="4 4"/>'
            f'<text x="{pl-5}" y="{gy+3:.1f}" text-anchor="end" font-size="9" font-weight="800" fill="var(--muted)">${val_usd:.0f}</text>'
        )

    step = pw / max(1, n)
    bar_w = max(8.0, min(22.0, step * 0.64))
    bars, x_labels = [], []
    label_every = 1 if n <= 7 else (2 if n <= 12 else 3)
    for i, (day, d) in enumerate(day_items):
        cx = pl + step * (i + 0.5)
        is_spike = day in spike_days
        bh = 0.0 if d["cost"] <= 0 else max(4.0, (d["cost"] / max_cost) * ph)
        by = pt + ph - bh
        if bh > 0:
            fill = "url(#hatch-coral)" if is_spike else "url(#hatch-blue)"
            bars.append(
                f'<rect x="{cx - bar_w/2 + 1.5:.1f}" y="{by + 1.5:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
                'rx="3" fill="var(--shadow-ink)" opacity=".16"/>'
            )
            tag_txt = " · SPIKE" if is_spike else ""
            bars.append(
                f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" '
                f'fill="{fill}" stroke="var(--border-ink)" stroke-width="1.5">'
                f'<title>{escape(day)}: ${d["cost"]:.2f}{tag_txt} · {d["calls"]} calls · {d["cache_hit_pct"]:.1f}% cache</title></rect>'
            )
            if is_spike:
                bars.append(_mini_star(cx, max(12.0, by - 7.5), 4.4))
        if label_every == 1 or (i % label_every == 0 and (n - 1 - i) >= 2) or i == n - 1:
            x_labels.append(
                f'<text x="{cx:.1f}" y="{h-9}" text-anchor="middle" font-size="8.5" font-weight="800" fill="var(--muted)">{escape(day[5:])}</text>'
            )

    base_axis = f'<path d="M{pl} {pt+ph:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
    axis_hdr = f'<text x="{pl}" y="14.5" text-anchor="start" font-size="8" font-weight="850" fill="var(--muted)">DAILY SPEND ($)</text>'
    bud_svg = ""
    bud_pill = ""
    if daily_budget > 0:
        bud_y = pt + ph * (1.0 - daily_budget / max_cost)
        bud_svg = (
            f'<line x1="{pl}" y1="{bud_y:.1f}" x2="{w-pr}" y2="{bud_y:.1f}" '
            'stroke="var(--border-ink)" stroke-width="2" stroke-dasharray="6 4" opacity=".75"/>'
        )
        pill_w, pill_h = 74, 13
        pill_x, pill_y = w - pr - pill_w, 5.0
        bud_pill = (
            f'<line x1="{pill_x-14:.1f}" y1="{pill_y + pill_h/2:.1f}" x2="{pill_x-3:.1f}" y2="{pill_y + pill_h/2:.1f}" '
            'stroke="var(--border-ink)" stroke-width="1.6" stroke-dasharray="3 2"/>'
            f'<rect x="{pill_x:.1f}" y="{pill_y:.1f}" width="{pill_w}" height="{pill_h}" rx="4" '
            'fill="var(--sun)" stroke="var(--border-ink)" stroke-width="1.4"/>'
            f'<text x="{pill_x + pill_w/2:.1f}" y="{pill_y + 9.5:.1f}" text-anchor="middle" font-size="8" font-weight="900" fill="#141412">${daily_budget:.0f}/D REF</text>'
        )

    spike_leg = (
        '<span><span class="dot" style="background:var(--primary)"></span>Unusual spike day</span>'
        if spike_days else ""
    )
    return (
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Daily API value consumption">'
        f'{"".join(grid)}{"".join(bars)}{base_axis}{bud_svg}{axis_hdr}{bud_pill}{"".join(x_labels)}</svg>'
        '<div class="legend" style="margin-top:8px">'
        '<span><span class="dot" style="background:var(--blue)"></span>Daily API value ($)</span>'
        f"{spike_leg}"
        f'<span><span class="dot" style="background:var(--amber)"></span>{escape(budget_label)} (${daily_budget:.2f}/d)</span>'
        "</div>"
    )


def weekly_visual(week_viz):
    """Compare the same elapsed time across two weekly quotas."""
    if not week_viz or not week_viz.get("complete"):
        return '<p class="kpi-sub">Waiting for a live weekly reset and enough dated records from an earlier cycle.</p>'
    pools = week_viz.get("pools") or []
    if not pools:
        return '<p class="kpi-sub">No calls recorded in the matched periods.</p>'
    cards = []
    for item in pools:
        label = item["label"]
        a, b = item["prior"], item["recent"]
        old_c, new_c = a["cost"], b["cost"]
        mx = max(old_c, new_c, 0.01)
        if old_c > 0:
            pct = (new_c / old_c - 1.0) * 100.0
            if abs(pct) < 3:
                pill_cls, pill_txt = "pill-sun", "Steady"
            elif pct > 0:
                pill_cls, pill_txt = "pill-primary", f"+{pct:.0f}%"
            else:
                pill_cls, pill_txt = "pill-mint", f"{pct:.0f}%"
        else:
            pill_cls, pill_txt = "pill-lav", "New"
        bar_col = "blue" if item["pool"] == "gemini" else "lav"
        avg_old = old_c / a["calls"] if a["calls"] else None
        avg_new = new_c / b["calls"] if b["calls"] else None
        avg_old_s = f"${avg_old:.3f}" if avg_old is not None else "—"
        avg_new_s = f"${avg_new:.3f}" if avg_new is not None else "—"
        c_old_s = f'{a["cache_hit_pct"]:.1f}%' if a["calls"] else "—"
        c_new_s = f'{b["cache_hit_pct"]:.1f}%' if b["calls"] else "—"
        impact = item.get("impact")

        def week_bar(period, total, color, chat):
            rest = max(0, total - chat)
            segments = "".join(
                f'<div style="width:{v/mx:.2%};background:var(--{fill})"></div>'
                for v, fill in ((rest, color), (chat, "amber")) if v > 0
            )
            return (
                f'<div class="wk-row"><span>{period}</span><div class="stack-bar stack-sm">'
                f"{segments}</div><strong>${total:.2f}</strong></div>"
            )

        note = ""
        if impact:
            flipped = (impact["rest_after"] - impact["rest_before"]) * (new_c - old_c) < 0
            title = "One chat stood out"
            if flipped:
                title = "Without one chat, usage fell" if new_c > old_c else "Without one chat, usage rose"
            note = (
                f'<div class="impact"><strong>{title}</strong>'
                f'<div><span class="dot" style="background:var(--amber)"></span>That chat · ${impact["before"]:.2f} → ${impact["after"]:.2f}</div>'
                f'<div>The rest · ${impact["rest_before"]:.2f} → ${impact["rest_after"]:.2f}</div></div>'
            )
        cards.append(
            '<div class="wk-card">'
            f'<div class="row-between"><strong>{escape(label)}</strong>'
            f'<span class="pill {pill_cls}">{escape(pill_txt)}</span></div>'
            '<div class="wk-bars">'
            f'{week_bar("Earlier", old_c, "bar-prior", impact["before"] if impact else 0)}'
            f'{week_bar("Now", new_c, bar_col, impact["after"] if impact else 0)}'
            "</div>"
            '<div class="wk-meta">'
            f'<span>Calls: <strong>{a["calls"]:,} → {b["calls"]:,}</strong></span>'
            f"<span>Avg/call: <strong>{avg_old_s} → {avg_new_s}</strong></span>"
            f"<span>Cache: <strong>{c_old_s} → {c_new_s}</strong></span>"
            f"</div>{note}</div>"
        )
    grid_cls = "wk-grid wk-grid-one" if len(cards) == 1 else "wk-grid"
    return f'<div class="{grid_cls}">{"".join(cards)}</div>'


def weekly_cost_chart(bridge):
    if not bridge:
        return ""
    largest = max(abs(value) for _, value in bridge["parts"])
    if largest < 0.005:
        return ""

    def signed(value):
        if abs(value) < .005:
            return "$0.00"
        return ("+" if value > 0 else "−") + f"${abs(value):,.2f}"

    rows = []
    for label, value in bridge["parts"]:
        side = "increase" if value >= 0 else "decrease"
        rows.append(
            f'<div class="driver"><span>{label}</span><div class="driver-axis" aria-hidden="true">'
            f'<i class="{side}" style="width:{abs(value) / largest * 50:.2f}%"></i></div>'
            f'<b>{signed(value)}</b></div>'
        )
    return (
        '<div class="driver-chart"><div class="row-between"><strong>Change in API value</strong>'
        f'<span class="tag">{signed(bridge["delta"])}</span></div>{"".join(rows)}'
        '<p class="kpi-sub">Estimated effects, applied from top to bottom. New and dropped models count '
        'toward model mix. Totals may differ by pennies after rounding.</p></div>'
    )


def period_card(periods, activity=None):
    if not periods:
        return ""

    def stamp(ts):
        return datetime.fromtimestamp(ts).strftime("%d %b, %I:%M %p")

    def totals(stats):
        value = _fmt_usd(stats["cost"]) if stats["cost"] else "$0.00"
        cache = f' · {stats["cache_hit_pct"]:.1f}% input reused' if stats["total_in"] else ""
        return (
            f'<div class="row-between"><b class="period-value">{value}</b>'
            f'<strong>{_fmt_tok(stats["total"])} tokens</strong></div>'
            f'<div class="kpi-sub">{stats["calls"]:,} calls · {stats["chats"]:,} chats{cache}</div>'
            + "".join(f'<div class="reading"><span>{label}</span><b>{stats[key]:,} · ${stats[price]:,.2f}</b></div>'
                      for label, key, price in (("Fresh input", "fresh_in", "cost_fresh"),
                                                ("Cached input", "cache_read", "cost_cache"),
                                                ("Reasoning", "thinking", "cost_thinking"),
                                                ("Reply", "visible", "cost_visible")) if key in stats and price in stats)
        )

    controls, panels = [], []
    choices = [("day", "Day"), ("5h", "5-hour quota"), ("weekly", "Weekly quota")]
    if "plan" in periods:
        choices.append(("plan", "Month" if periods["plan_title"].startswith("Calendar") else "Plan"))
    for key, label in choices + [("lifetime", "Lifetime")]:
        controls.append(
            f'<input class="sr-only" type="radio" name="usage-period" id="usage-{key}"'
            f'{" checked" if key == "day" else ""}><label for="usage-{key}">{label}</label>')
        if key in ("day", "lifetime", "plan"):
            title = "Today from 12 AM local time" if key == "day" else "All calls saved on this device"
            if key == "plan":
                title = periods["plan_title"]
            body = f'<strong>{escape(title)}</strong>{totals(periods[key])}'
            for pool in periods["pools"]:
                cost = periods[key][pool["key"] + "_cost"]
                body += (f'<div class="row-between kpi-sub"><span>{escape(pool["name"])}</span>'
                         f'<b>{_fmt_usd(cost) if cost else "$0.00"}</b></div>')
            if activity:
                body += activity.get(key, "")
        else:
            rows = []
            for pool in periods["pools"]:
                win = pool[key]
                left = f'{win["left"]:.1%} left' if win["left"] is not None else "Unavailable"
                row = (f'<div class="row-between"><strong>{escape(pool["name"])}</strong>'
                       f'<span class="pill pill-blue">{left}</span></div>')
                if "stats" in win:
                    row += (f'<div class="kpi-sub">Estimated start · {stamp(win["start"])}<br>'
                            f'Resets · {stamp(win["end"])}</div>{totals(win["stats"])}')
                    if "previous" in win:
                        old = win["previous"]
                        row += (f'<p class="kpi-sub">Previous recorded cycle at the same point · '
                                f'${old["cost"]:.2f} from {old["calls"]:,} calls<br>'
                                f'{stamp(win["old_start"])} – {stamp(win["old_stop"])}</p>')
                    else:
                        row += '<p class="kpi-sub">No earlier cycle with enough records to compare.</p>'
                else:
                    reason = "Full allowance. No active reset reported." if win["idle"] else "No usable reset time. Local usage for this cycle is unknown."
                    row += f'<p class="kpi-sub">{reason}</p>'
                if activity:
                    row += activity.get((pool["key"], key), "")
                rows.append(f'<div class="cycle-row">{row}</div>')
            body = ('<p class="kpi-sub">Google reports the percentage left and the next reset. '
                    'We count local calls from the estimated start up to this refresh. Only steps with a known pool are included. Times are local.</p>'
                    f'<div class="research-grid">{"".join(rows)}</div>')
        panels.append(f'<div class="period-panel panel-{key}">{body}</div>')
    note = ""
    if periods["excluded"]:
        note += f' {periods["excluded"]:,} calls without a reliable time at refresh appear only in Lifetime here.'
    if not periods["history_ok"]:
        note += " Local history is incomplete. Comparisons are paused."
    return (
        '<div class="card usage-periods"><div class="row-between"><strong>What did I use?</strong>'
        '<span class="pill pill-sun">On this device</span></div>'
        f'<div class="period" role="group" aria-label="Usage period">{"".join(controls)}</div>'
        f'{"".join(panels)}<p class="kpi-sub research-note">Dollar amounts estimate what this work '
        f'would cost at public API prices. Your subscription is billed separately.{note}</p></div>'
    )


def usage_view(day_items, daily_stats, spikes, week_viz, week_explain, ordered_days, daily_budget, budget_label):
    """Usage tab: daily consumption + spending spikes, weekly comparison & why it changed, 7d ledger."""
    # 1. Daily consumption + unusual spending spikes
    partial_sub = " · averages exclude partial today" if daily_stats.get("today_excluded") else ""
    chart_label = f"last {len(day_items)} days" if len(ordered_days) > len(day_items) else f"all {len(day_items)} days"
    spike_days = spikes.get("spike_days", set()) if spikes else set()
    chart_html = daily_spend_chart(day_items, spike_days=spike_days, daily_budget=daily_budget, budget_label=budget_label)

    if spikes and spikes.get("ready"):
        if spikes.get("spikes"):
            items_html = "".join(
                '<div class="spike-row">'
                f'<div class="row-between"><strong>{escape(s["day"])} · ${s["cost"]:.2f}</strong>'
                f'<span class="pill pill-primary">{s["mult"]:.1f}× typical</span></div>'
                f'<div class="kpi-sub">{escape(s["reason"])}</div></div>'
                for s in spikes["spikes"][:3]
            )
            extra = (
                f'<p class="kpi-sub" style="margin-top:6px">Showing top 3 of {len(spikes["spikes"])} unusual days '
                f'(threshold ≥ ${spikes["threshold"]:.2f} based on your ${spikes["median"]:.2f} typical active day).</p>'
                if len(spikes["spikes"]) > 3
                else f'<p class="kpi-sub" style="margin-top:6px">Flagged days exceeded ${spikes["threshold"]:.2f} (vs. your ${spikes["median"]:.2f} typical active day).</p>'
            )
            spike_block = (
                '<div class="viz-sub">'
                '<div class="row-between"><strong>Unusual spending spikes detected</strong>'
                f'<span class="pill pill-primary">{len(spikes["spikes"])} {"day" if len(spikes["spikes"]) == 1 else "days"}</span></div>'
                f'<div class="spike-list">{items_html}</div>{extra}</div>'
            )
        else:
            spike_block = (
                '<div class="impact impact-ok"><strong>No unusual spending spikes</strong>'
                f'<p>Daily consumption stayed below your ${spikes["threshold"]:.2f} spike threshold (typical active day: ${spikes["median"]:.2f}).</p></div>'
            )
    else:
        n_act = spikes.get("active_days", 0) if spikes else 0
        spike_block = (
            f'<p class="kpi-sub" style="margin-top:10px">Need at least 5 active days to detect unusual spending spikes ({n_act} active so far).</p>'
        )

    daily_card = (
        '<div class="card">'
        '<div class="row-between"><strong>Daily consumption &amp; spikes</strong>'
        f'<span class="pill pill-sun">Typical ${daily_stats["med_cal_usd"]:.2f}/d · Avg ${daily_stats["mean_cal_usd"]:.2f}/d</span></div>'
        f'<div class="kpi-sub">Chart shows {chart_label}{partial_sub} · {daily_stats["active_days"]} active / {daily_stats["rest_days"]} rest days · peak ${daily_stats["peak_usd"]:.2f} ({escape(daily_stats["peak_day"])})</div>'
        f"{chart_html}{spike_block}</div>"
    )

    # 2. Weekly comparison & plain-English change explanation
    wk_bars_html = weekly_visual(week_viz)
    explain_html = ""
    if week_explain and week_explain.get("complete") and week_explain.get("pools"):
        exp_blocks = []
        for ep in week_explain["pools"]:
            why_tags = "".join(f'<span class="tag">{escape(w)}</span>' for w in ep["why"])
            meaning_p = f'<p class="kpi-sub" style="margin-top:5px"><strong>What it means:</strong> {escape(ep["meaning"])}</p>' if ep["meaning"] else ""
            exp_blocks.append(
                '<div class="explain-item">'
                f'<p>{escape(ep["sentence"])}</p>'
                f'{f"<div class=\"explain-tags\">{why_tags}</div>" if why_tags else ""}'
                f'{weekly_cost_chart(ep.get("bridge"))}{meaning_p}</div>'
            )
        explain_html = (
            '<div class="viz-sub">'
            '<div class="row-between"><strong>What changed &amp; why</strong>'
            '<span class="pill pill-blue">Plain English</span></div>'
            f'<div class="explain-list">{"".join(exp_blocks)}</div></div>'
        )

    wk_headline = escape(week_explain.get("headline", "")) if week_explain else ""
    weekly_card = (
        '<div class="card">'
        '<div class="row-between"><strong>Weekly quota comparison</strong>'
        '<span class="pill pill-lav">Same elapsed time</span></div>'
        f'{f"<p class=\"kpi-sub\" style=\"margin-bottom:10px\">{wk_headline}</p>" if wk_headline else ""}'
        f"{wk_bars_html}{explain_html}</div>"
    )

    # 3. Compact last 7 days ledger (full history lives in Advanced)
    recent_7 = ordered_days[:7]
    max_day = max((s["cost"] for _, s in recent_7), default=0.0) or 1.0
    rows = []
    for ds, s in recent_7:
        gc, pc, tot = s["gemini_cost"], s["3p_cost"], s["cost"]
        gw = max(2.0, gc / max_day * 100.0) if gc > 0 else 0.0
        pw = max(2.0, pc / max_day * 100.0) if pc > 0 else 0.0
        bar_segs = (
            (f'<div style="width:{gw:.1f}%;background:var(--mint)" title="Gemini ${gc:.2f}"></div>' if gc > 0 else "")
            + (f'<div style="width:{pw:.1f}%;background:var(--lav)" title="Claude &amp; GPT ${pc:.2f}"></div>' if pc > 0 else "")
        )
        split_txt = (
            f"Gem ${gc:.2f} · C/G ${pc:.2f}" if (gc > 0 and pc > 0)
            else (f"Gemini ${gc:.2f}" if gc > 0 else (f"Claude/GPT ${pc:.2f}" if pc > 0 else "Rest day"))
        )
        spike_badge = '<span class="tag tag-warn">Spike</span>' if ds in spike_days else ""
        cache_tag = f'{s["cache_hit_pct"]:.0f}% cache' if s["calls"] > 0 else "idle"
        rows.append(
            '<div class="ledger-row">'
            f'<div class="ledger-day"><strong>{escape(ds)}</strong><span>{s["calls"]:,.0f} calls</span></div>'
            f'<div class="ledger-mid"><div class="stack-bar">{bar_segs}</div>'
            f'<div class="ledger-split">{escape(split_txt)} · {cache_tag}</div></div>'
            f'<div class="ledger-amt"><strong>${tot:,.2f}</strong>{spike_badge}</div></div>'
        )
    extra_days = max(0, len(ordered_days) - len(recent_7))
    more_note = (
        f'<p class="kpi-sub" style="margin-top:8px">{extra_days} earlier {"day" if extra_days == 1 else "days"} and recorded quota peaks are in Advanced.</p>'
        if extra_days > 0 else ""
    )
    ledger_card = (
        '<div class="card">'
        '<div class="row-between"><strong>Recent daily breakdown</strong>'
        '<span class="pill pill-mint">Local dates</span></div>'
        '<div class="legend" style="margin-top:6px">'
        '<span><span class="dot" style="background:var(--mint)"></span>Gemini</span>'
        '<span><span class="dot" style="background:var(--lav)"></span>Claude &amp; GPT</span></div>'
        f'<div class="ledger-list">{"".join(rows) if rows else "<p class=kpi-sub>No daily calls recorded yet.</p>"}</div>'
        f"{more_note}</div>"
    )
    return daily_card + weekly_card + ledger_card


# ---------------------------------------------------------------------------
# Tab 3: Models
# ---------------------------------------------------------------------------
def model_mix_visual(items, total_cost, total_calls):
    """Chunky Neobrutalist SVG donut + ranked spend bars (zero redundant thinking subchart)."""
    priced = sorted((x for x in items if x[1] > 0), key=lambda x: (-x[1], -x[2]))
    if not priced or total_cost <= 0:
        return ""
    if len(priced) <= 5:
        top = list(priced)
        rest_cost, rest_calls = 0.0, 0
    else:
        top = list(priced[:4])
        rest_cost = sum(x[1] for x in priced[4:])
        rest_calls = sum(x[2] for x in priced[4:])
    slices = [(n, c, k) for n, c, k, *_ in top]
    if rest_cost > 0:
        slices.append((f"Other ({len(priced)-4})", rest_cost, rest_calls))

    r = 43
    circ = 2 * 3.14159265 * r
    offset = 0.0
    arcs, dividers, rank_rows = [], [], []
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
            '<div class="mrank-row">'
            f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
            f"<strong>{escape(name)}</strong></span>"
            f"<span><strong>{pct:.1f}%</strong> · ${cost:.2f} ({calls:,})</span></div>"
            f'<div class="stack-bar stack-sm"><div style="width:{bw:.1f}%;background:{col}"></div></div></div>'
        )
    top_name, top_cost, _ = slices[0]
    top_pct = top_cost / max(1e-9, total_cost) * 100.0
    m_word = "model" if len(items) == 1 else "models"
    c_word = "call" if total_calls == 1 else "calls"
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Model spend &amp; quota share</strong>'
        f'<span class="pill pill-lav">{len(items)} {m_word} · {total_calls:,} {c_word}</span></div>'
        f'<div class="kpi-sub"><strong>{escape(top_name)}</strong> drives {top_pct:.1f}% of lifetime API value (${top_cost:.2f} of ${total_cost:.2f}).</div>'
        '<div class="mix-hero">'
        '<div class="donut-wrap" role="img" aria-label="Model spend share donut">'
        '<svg viewBox="0 0 120 120" width="120" height="120">'
        '<circle cx="60" cy="60" r="43" fill="var(--surface)" stroke="var(--border-ink)" stroke-width="18"/>'
        f'{"".join(arcs)}{"".join(dividers)}'
        '<circle cx="60" cy="60" r="34" fill="var(--surface)" stroke="var(--border-ink)" stroke-width="2"/>'
        f'<text x="60" y="58" text-anchor="middle" font-size="16.5" font-weight="900" fill="var(--ink)">{top_pct:.0f}%</text>'
        '<text x="60" y="71" text-anchor="middle" font-size="7.5" font-weight="800" fill="var(--muted)">TOP MODEL</text>'
        "</svg></div>"
        f'<div class="mix-ranks">{"".join(rank_rows)}</div></div></div>'
    )


def model_tradeoffs_card(tradeoffs):
    """Evidence-based, model-neutral comparison of switching a portion of calls to lighter same-pool models."""
    if not tradeoffs or not tradeoffs.get("ready"):
        reason = (tradeoffs or {}).get("reason", "Not enough multi-model data yet to estimate quota savings.")
        return (
            '<div class="card">'
            '<div class="row-between"><strong>Model-switching trade-offs &amp; quota savings</strong>'
            '<span class="pill pill-blue">Needs more data</span></div>'
            f'<p class="kpi-sub" style="margin-top:6px">{escape(reason)}</p></div>'
        )
    a_rates = tradeoffs["anchor_rates"]
    rate_s = f"{_fmt_rate(a_rates[0])} / {_fmt_rate(a_rates[1])} / {_fmt_rate(a_rates[2])}" if a_rates[2] > 0 else "—"
    cards = []
    for alt in tradeoffs["alternatives"]:
        ar = alt["rates"]
        ar_s = f"{_fmt_rate(ar[0])} / {_fmt_rate(ar[1])} / {_fmt_rate(ar[2])}" if ar[2] > 0 else "—"
        if alt["list_ratio"] is not None:
            if abs(alt["list_ratio"] - 1.0) < 0.05:
                list_note = "Same list rates (smaller avg turns)"
            else:
                list_note = f'{alt["list_ratio"]:.2g}× list price ({ar_s} / 1M)'
        else:
            list_note = ar_s
        speed_bits = []
        if alt["med_tps"] is not None and alt["tps_ratio"] is not None:
            speed_bits.append(f'{alt["med_tps"]:.0f} tok/s ({alt["tps_ratio"]:.1f}×)')
        if alt["med_ttft"] is not None and alt["ttft_delta"] is not None:
            speed_bits.append(f'{alt["med_ttft"]:.1f}s wait ({alt["ttft_delta"]:+.1f}s)')
        speed_txt = " · ".join(speed_bits) if speed_bits else "Timing sample < 10 calls"

        if alt["est_wk_save"] is not None and alt["est_wk_cap_pct"] is not None:
            save_html = (
                f'<div class="to-save"><strong>Est. savings (25% shift · {alt["shift_calls"]:,} calls/wk):</strong> '
                f'~${alt["est_wk_save"]:.2f} so far this cycle (~{alt["est_wk_cap_pct"]:.0f}% of {escape(tradeoffs["pool_label"])} weekly cap)</div>'
            )
        else:
            save_html = '<div class="to-save">Need 20 calls on this model in the current weekly quota to estimate savings.</div>'

        cards.append(
            '<div class="tradeoff-card">'
            f'<div class="row-between"><strong>{escape(alt["model"])}</strong>'
            f'<span class="pill pill-mint">-{alt["pct_cheaper"]:.0f}% / call (obs.)</span></div>'
            f'<div class="kpi-sub">Observed <strong>${alt["avg_cost"]:.4f}/call</strong> ({alt["calls"]:,} calls) · {escape(list_note)}</div>'
            f'<div class="kpi-sub">Speed &amp; latency: <strong>{escape(speed_txt)}</strong></div>'
            f"{save_html}</div>"
        )
    return (
        '<div class="card">'
        '<div class="row-between"><strong>Model-switching trade-offs &amp; potential quota savings</strong>'
        f'<span class="pill pill-sun">Est. · {escape(tradeoffs["pool_label"])} pool</span></div>'
        f'<div class="kpi-sub">Compared against your top model <strong>{escape(tradeoffs["anchor"])}</strong> '
        f'(observed ${tradeoffs["anchor_avg"]:.4f}/call · list {rate_s} per 1M · {tradeoffs["anchor_calls"]:,} calls).</div>'
        f'<div class="tradeoff-grid">{"".join(cards)}</div>'
        '<p class="kpi-sub" style="margin-top:9px">Estimates use your observed averages across different tasks; actual savings depend on task difficulty and call count. '
        "Start a fresh chat on the lighter model rather than switching mid-chat (mid-chat switches lose prompt cache).</p></div>"
    )


def _render_model_card(mname, ms, total_cost, max_model_cost, recent_by_model, wl_entry=None):
    priced = ms.get("known_price", True)
    avg_cost = ms["cost"] / ms["calls"] if priced and ms["calls"] else None
    spend_pct = ms["cost"] / max(1e-9, total_cost) * 100.0 if priced else None
    bar_w = max(4.0, ms["cost"] / max(1e-9, max_model_cost) * 100.0) if priced and ms["cost"] > 0 else 0.0
    is_gem = ms["pool"] == "gemini"
    pool_cls = "pool-g" if is_gem else "pool-p"
    bar_col = "var(--mint)" if is_gem else "var(--lav)"
    pool_badge = '<span class="tag tag-g">Gemini</span>' if is_gem else '<span class="tag tag-p">Claude/GPT</span>'
    est_badge = "" if ms.get("known_price", True) else '<span class="tag tag-est">Price unavailable</span>'
    c7 = recent_by_model.get(mname, 0.0)
    c7_badge = f'<span class="tag">Weekly quota ${c7:.2f}</span>' if c7 >= 0.005 else ""

    verdict_badge = ""
    wk_fit_s = "—"
    p5_fit_s = "—"
    if wl_entry:
        v = wl_entry["verdict"]
        v_short = {
            "Over reference": ("Solo over cap", "tag-warn"),
            "Near reference": ("Solo near cap", "tag-sun"),
            "Within reference": ("Solo fits", "tag-g"),
            "Fits comfortably": ("Fits well", "tag-g"),
            "Fits with little room": ("Tight fit", "tag-sun"),
            "Heavy sessions can exceed limits": ("5h bursts tight", "tag-warn"),
            "Weekly pace exceeds limit": ("Exceeds wk cap", "tag-warn"),
            "Limited sample": ("Small sample", ""),
            "Estimated rate": ("Est. price", "tag-est"),
        }.get(v, (v, ""))
        verdict_badge = f'<span class="tag {v_short[1]}">{escape(v_short[0])}</span>'
        if wl_entry["last_wk"] is not None:
            wk_fit_s = f'{wl_entry["last_wk"]:.0%}'
        if wl_entry["peak_5h"] is not None:
            p5_fit_s = f'{wl_entry["peak_5h"]:.0%}'

    rates = ms.get("rates")
    price_line = (
        f'<div class="mc-price">API list / 1M: <strong>{_fmt_rate(rates[0])}</strong> in · '
        f'<strong>{_fmt_rate(rates[1])}</strong> cache · <strong>{_fmt_rate(rates[2])}</strong> out</div>'
        if rates else ""
    )
    out_lbl, out_val = (
        ("Thinking", f'{ms["thinking_pct"]:.0f}%') if ms.get("thinking", 0) > 0
        else ("Out/call", _fmt_tok(ms["out"] / max(1, ms["calls"])))
    )
    cost_text = f'${ms["cost"]:.2f}' if priced else "—"
    share_text = f'{spend_pct:.1f}% share' if spend_pct is not None else "share unavailable"
    avg_text = f'${avg_cost:.4f}' if avg_cost is not None else "—"
    return (
        f'<div class="model-card {pool_cls}">'
        '<div class="mc-head">'
        f'<div><div class="mc-title">{escape(mname)}</div>'
        f'<div class="mc-badges">{pool_badge}{verdict_badge}{est_badge}{c7_badge}</div></div>'
        f'<div class="mc-cost"><strong>{cost_text}</strong><span>{share_text}</span></div>'
        "</div>"
        f"{price_line}"
        f'<div class="stack-bar stack-xs">{f"<div style=\"width:{bar_w:.1f}%;background:{bar_col}\"></div>" if bar_w > 0 else ""}</div>'
        '<div class="mc-stats">'
        f'<div><span>Calls</span><b>{ms["calls"]:,d}</b></div>'
        f'<div><span>Avg/Call</span><b>{avg_text}</b></div>'
        f'<div><span>Cache</span><b>{ms["cache_hit_pct"]:.1f}%</b></div>'
        f"<div><span>{out_lbl}</span><b>{out_val}</b></div>"
        f"<div><span>Solo week</span><b>{wk_fit_s}</b></div>"
        f"<div><span>Solo 5h</span><b>{p5_fit_s}</b></div>"
        '</div>'
        f'<p class="kpi-sub model-tokens"><strong>{_fmt_tok(ms["total"])} tokens</strong> · '
        f'{_fmt_tok(ms["fresh_in"])} fresh · {_fmt_tok(ms["cache_read"])} cached · '
        f'{_fmt_tok(ms["thinking"])} thinking · {_fmt_tok(ms["visible"])} reply</p></div>'
    )


def active_models_card(by_model, total_cost, recent_by_model, wl_models):
    """Unified active model usage, public API pricing, workload suitability & quota impact."""
    if not by_model:
        return '<div class="card"><p class="kpi-sub">No model usage recorded yet.</p></div>'
    by_name = (wl_models or {}).get("by_name", {})
    top_wl = (wl_models or {}).get("top", [])
    max_model_cost = max((ms["cost"] for _, ms in by_model), default=0.0) or 1.0

    # Top-4 solo weekly workload suitability bars (0% -> 120% scale so 100% cap sits at 83.3%)
    fit_bars = ""
    if top_wl:
        rows = []
        for entry in top_wl:
            last = entry["last_wk"]
            burst = entry["peak_5h"]
            color = "red" if last > 1 else ("amber" if last >= 0.85 else "green")
            bar_w = min(last / 1.2, 1.0)
            rows.append(
                f'<div class="row-between"><strong>{escape(entry["model"])}</strong>'
                f'<span>{last:.0%} wk cap · {burst:.0%} 5h quota · <span class="muted-sm">{escape(entry["verdict"])}</span></span></div>'
                f'<div class="bar-wrap bar-cap"><div class="bar-fill" style="width:{bar_w:.1%};background:var(--{color})"></div>'
                '<span class="cap-mark" title="100% weekly limit"></span></div>'
            )
        fit_bars = (
            '<div class="viz-box">'
            '<div class="row-between"><strong>Workload suitability (if one model handled its pool’s calls so far)</strong>'
            '<span class="kpi-sub"><strong>┆ 100% weekly limit</strong></span></div>'
            f'{"".join(rows)}'
            '<p class="kpi-sub">Estimate at each model’s observed avg $/call; tasks and call counts vary.</p></div>'
        )

    active = sorted(by_model, key=lambda item: -item[1]["calls"])[:3]
    active_names = {m for m, _ in active}
    rest = [(m, ms) for m, ms in by_model if m not in active_names]

    cards = [
        _render_model_card(m, ms, total_cost, max_model_cost, recent_by_model, by_name.get(m))
        for m, ms in active
    ]
    rest_note = ""
    if rest:
        rest_cost = sum(ms["cost"] for _, ms in rest)
        rest_calls = sum(ms["calls"] for _, ms in rest)
        rest_note = (
            f'<p class="kpi-sub" style="margin-top:10px">Plus <strong>{len(rest)}</strong> other '
            f'{"model" if len(rest) == 1 else "models"} (${rest_cost:.2f} across {rest_calls:,} calls combined) — '
            "open <strong>Advanced</strong> for the full model archive.</p>"
        )
    return (
        '<div class="card">'
        f"{fit_bars}"
        f'<div class="{"viz-sub" if fit_bars else "viz-box"}">'
        '<div class="row-between"><strong>Most used by lifetime calls</strong>'
        f'<span class="pill pill-sun">{len(active)} of {len(by_model)} {"model" if len(by_model) == 1 else "models"}</span></div>'
        '<div class="kpi-sub">Public API list prices per 1M tokens (Fresh / Cache / Output+Thinking). Solo estimates use calls so far in each active quota.</div>'
        f'<div class="model-deck">{"".join(cards)}</div>{rest_note}</div></div>'
    )


def _render_chat_fit_grid(entry):
    accents = (("var(--mint)", "var(--tint-mint)"), ("var(--amber)", "var(--tint-sun)"), ("var(--lav)", "var(--tint-lav)"))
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
    """How many typical, heavy, and marathon chats fit in 5h & weekly limits."""
    if not chat_fit or not chat_fit.get("tiers"):
        return ""
    label = chat_fit.get("pool_label", "Gemini")
    c5 = chat_fit.get("cap_5h", 0)
    cw = chat_fit.get("cap_weekly", 0)
    c_word = "chat" if chat_fit["chat_count"] == 1 else "chats"
    extras = []
    for other in chat_fit.get("other_pools") or ():
        o_label = other.get("pool_label", "")
        o_c5, o_cw = other.get("cap_5h", 0), other.get("cap_weekly", 0)
        o_word = "chat" if other["chat_count"] == 1 else "chats"
        extras.append(
            '<div class="also-compare">'
            f'<div class="row-between"><strong>Also compare {escape(o_label)}</strong>'
            f'<span class="pill pill-lav">{other["chat_count"]:,} {o_word}</span></div>'
            f'<div class="kpi-sub">Multi-turn {escape(o_label)} chats vs. ${o_c5:g} 5h / ${o_cw:g} weekly reference.</div>'
            f"{_render_chat_fit_grid(other)}</div>"
        )
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>How many chats fit in one limit?</strong>'
        f'<span class="pill pill-mint">{chat_fit["chat_count"]:,} {escape(label)} {c_word}</span></div>'
        f'<div class="kpi-sub">Observed multi-turn {escape(label)} chat sizes vs. your ${c5:g} 5h and ${cw:g} weekly reference limits.</div>'
        f'{_render_chat_fit_grid(chat_fit)}{"".join(extras)}</div>'
    )


def capacity_card(comparisons, messages=None):
    """Switch all model estimates together without scripting."""
    def message_fit(pool, budget, model=None):
        sample = (messages or {}).get((pool, model))
        if not sample:
            return ""
        n, price = sample
        return f'<div class="kpi-sub">{_fmt_fit(budget / price)} typical messages · {n:,} linked samples</div>'

    pools = []
    for pool in comparisons:
        mix = pool["mix"]
        if not mix and not pool["models"]:
            continue
        windows = []
        for idx, budget in enumerate(pool["budgets"]):
            summary = ""
            if mix:
                w = mix["windows"][idx]
                summary = (f'<div class="capacity-total">{_fmt_tok(w["tokens"])} tokens</div>'
                           f'<div class="kpi-sub">{_fmt_fit(w["calls"])} calls at your usual mix '
                           f'· based on {mix["count"]:,} calls</div>'
                           f'<div class="kpi-sub">{_fmt_tok(w["fresh_in"])} fresh · {_fmt_tok(w["cache_read"])} cached · '
                           f'{_fmt_tok(w["thinking"])} reasoning · {_fmt_tok(w["visible"])} reply</div>')
                summary += message_fit(pool["pool"], budget)
            else:
                summary = '<p class="kpi-sub">Pool estimate unavailable due to unpriced calls.</p>'
            rows = []
            for rank, model in enumerate(pool["models"]):
                helper = f' · {model["helpers"]:,} from helpers' if model["helpers"] else ""
                extra = " extra-model" if rank >= 3 else ""
                w = model["windows"][idx]
                chats = f' · {_fmt_fit(w["chats"])} chats' if w["chats"] is not None else ""
                rows.append(
                    f'<div class="capacity-row{extra}">'
                    f'<div class="row-between"><strong>{escape(model["name"])}</strong>'
                    f'<b>{_fmt_tok(w["tokens"])} tokens</b></div>'
                    f'<div class="capacity-count">{_fmt_fit(w["calls"])} calls{chats}</div>'
                    f'{message_fit(pool["pool"], budget, model["name"])}'
                    f'<div class="kpi-sub">Sample of {model["count"]:,} calls{helper}</div></div>'
                )
            windows.append(
                f'<div class="window window-{idx}"><div class="capacity-head">'
                f'<div class="row-between"><strong>{escape(pool["label"])}</strong>'
                f'<span class="tag">${budget:,.2f} reference</span></div>{summary}</div>'
                f'{"".join(rows)}</div>'
            )
        pools.append(f'<div class="capacity-pool pool-{pool["pool"]}">{"".join(windows)}</div>')
    if not pools:
        return ""
    scope = ""
    if any(len(pool["models"]) > 3 for pool in comparisons):
        count = sum(len(pool["models"]) for pool in comparisons)
        scope = ('<label class="model-scope"><input type="checkbox"> '
                 f'Show all {count} models instead of the top 3 per pool</label>')
    controls = "".join(
        f'<input class="sr-only" type="radio" id="period-{i}" name="capacity-period"'
        f'{" checked" if i == 1 else ""}><label for="period-{i}">{label}</label>'
        for i, label in enumerate(("5-hour quota", "Weekly quota"))
    )
    return (
        '<div class="card capacity"><div class="row-between"><strong>How far does one allowance go?</strong>'
        '<span class="pill pill-sun">Estimate</span></div>'
        '<p class="kpi-sub">Full allowance at past usage rates. Tokens include cached input. Different tasks make direct rankings unreliable.</p>'
        f'<div class="period" role="group" aria-label="Allowance period">{controls}</div>'
        f'{scope}<div class="research-grid">{"".join(pools)}</div>'
        '<p class="kpi-sub research-note">Estimates use public API prices and at least 10 recorded calls. '
        'Message estimates use the median cost of at least 10 single-message executions without helper costs. Chat counts use the median of at least 3 multi-turn chats on one model, excluding helper runs. '
        'Both quota windows still apply.</p></div>'
    )


def cache_comparison_card(comparisons):
    blocks = []
    for pool in comparisons:
        data = pool.get("cache")
        if not data:
            continue
        week = pool["budgets"][1]
        saving = data["overlap_value"]
        improved = data["cost"] - saving
        if saving > 0:
            upside = (
                '<div class="cache-case improved"><strong>If Google improved reuse</strong>'
                f'<b>{data["overlap_hit"]:.2f}% cached</b>'
                f'<span>{_fmt_usd(improved)} · {improved / week:.2%} of week</span></div>'
                f'<p class="kpi-sub research-note">At most <strong>{_fmt_usd(saving)}</strong> less in API value '
                f'if Google reused up to {_fmt_tok(data["overlap"])} more input tokens.</p>'
            )
        else:
            upside = '<p class="kpi-sub research-note">No missed reuse could be estimated from these calls.</p>'
        blocks.append(
            '<div class="research-box">'
            f'<div class="row-between"><strong>{escape(pool["label"])}</strong>'
            f'<span class="tag">{data["count"]:,} calls</span></div>'
            '<div class="cache-case"><strong>Current</strong>'
            f'<b>{data["hit"]:.2f}% cached</b>'
            f'<span>{_fmt_usd(data["cost"])} · {data["cost"] / week:.2%} of week</span></div>'
            f'{upside}</div>'
        )
    if not blocks:
        return ""
    return (
        '<div class="card"><div class="row-between"><strong>What if Google improved caching?</strong>'
        '<span class="pill pill-blue">Weekly quota so far</span></div>'
        '<p class="kpi-sub">Same calls, models and output. Only input reuse changes.</p>'
        f'<div class="research-grid">{"".join(blocks)}</div>'
        '<p class="kpi-sub research-note">Optimistic estimate after a complete cache miss or model change in the same chat. '
        'Input lengths limit possible reuse but cannot prove the text matched. '
        'Weekly shares use API prices and reference allowances. Actual quota savings may differ.</p></div>'
    )


def efficiency_note(s, comparisons):
    if min(s["ref_5h"], s["ref_wk"]) <= 0:
        return ""
    ratio = s["ref_wk"] / s["ref_5h"]
    data = next((p.get("efficiency") for p in comparisons if p["pool"] == s["pool"]), None)
    note = '<p class="kpi-sub">Need 10 priced calls in each matched weekly period.</p>'
    if data:
        change = data["call_change"]
        direction = "more" if change > 0 else "fewer"
        result = (f'{abs(change):.1%} {direction} calls' if abs(change) >= .001 else "about as many calls")
        note = (
            '<p class="kpi-sub">Weekly quota · previous cycle → now at the same point</p>'
            f'<p><strong>${data["old"]:.4f} → ${data["new"]:.4f}</strong> per call</p>'
            f'<p class="kpi-sub">Input cached {data["old_hit"]:.1f}% → {data["new_hit"]:.1f}%</p>'
            f'<p class="kpi-sub">At the same allowance, the newer workload would fit <strong>{result}</strong>. '
            'Model choice and task size also affect this estimate.</p>'
        )
    return (
        '<div class="viz-sub"><strong>Workload vs. allowance</strong>'
        f'<p class="kpi-sub">One 5h allowance equals {1 / ratio:.1%} of the weekly reference.'
        f' Weekly to 5h ratio · {ratio:.2f} to 1</p>{note}</div>'
    )


def models_view(by_model, total_cost, total_calls, recent_by_model, tradeoffs, wl_models, chat_fit):
    mix_items = [(m, ms["cost"], ms["calls"], ms["thinking"], ms["visible"]) for m, ms in by_model]
    mix_html = model_mix_visual(mix_items, total_cost, total_calls)
    mix_card = f'<div class="card">{mix_html}</div>' if mix_html else ""
    to_card = model_tradeoffs_card(tradeoffs)
    deck_card = active_models_card(by_model, total_cost, recent_by_model, wl_models)
    fit_html = chat_fit_visual(chat_fit)
    fit_card = f'<div class="card">{fit_html}</div>' if fit_html else ""
    return mix_card + to_card + deck_card + fit_card


# ---------------------------------------------------------------------------
# Tab 4: Performance (Cache + Switching + Speed + Latency + Agent Effort & Reliability)
# ---------------------------------------------------------------------------
def _cache_gap_svg(cache_gaps):
    if not cache_gaps or not any(b["calls"] > 0 for b in cache_gaps):
        return '<p class="kpi-sub">No follow-up gap timings recorded yet.</p>'
    w, h = 420, 148
    pl, pr, pt, pb = 18, 18, 22, 34
    pw, ph = w - pl - pr, h - pt - pb
    step = pw / len(cache_gaps)
    bar_w = min(44.0, step * 0.62)
    grid = [
        f'<line x1="{pl}" y1="{pt + ph * (1 - f):.1f}" x2="{w-pr}" y2="{pt + ph * (1 - f):.1f}" '
        'stroke="var(--line)" stroke-width="1.2" stroke-dasharray="4 4"/>'
        for f in (0.5, 1.0)
    ]
    bars = []
    for idx, b in enumerate(cache_gaps):
        cx = pl + step * (idx + 0.5)
        if b["calls"] > 0:
            hit_pct = b["hit_pct"]
            bh = max(4.0, hit_pct / 100.0 * ph) if hit_pct > 0 else 0.0
            by = pt + ph - bh
            fill = "url(#hatch-mint)" if hit_pct >= 75 else ("url(#hatch-amber)" if hit_pct >= 40 else "url(#hatch-coral)")
            if bh > 0:
                bars.append(f'<rect x="{cx - bar_w/2 + 2:.1f}" y="{by + 2:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" fill="var(--shadow-ink)" opacity=".16"/>')
                bars.append(
                    f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" '
                    f'fill="{fill}" stroke="var(--border-ink)" stroke-width="1.6">'
                    f'<title>{escape(b["name"])}: {hit_pct:.1f}% input reused · {b["any_pct"]:.0f}% any reuse · {b["calls"]:,} calls</title></rect>'
                )
            bars.append(f'<text x="{cx:.1f}" y="{max(12.0, by - 5.0):.1f}" text-anchor="middle" font-size="9.5" font-weight="900" fill="var(--ink)">{hit_pct:.0f}%</text>')
            cnt_lbl = f'{b["calls"]:,} · {b["any_pct"]:.0f}% hit'
        else:
            bars.append(f'<text x="{cx:.1f}" y="{pt + ph - 5.0:.1f}" text-anchor="middle" font-size="9" font-weight="750" fill="var(--muted)">—</text>')
            cnt_lbl = "0 calls"
        bars.append(
            f'<text x="{cx:.1f}" y="{h-19}" text-anchor="middle" font-size="9.5" font-weight="850" fill="var(--ink)">{escape(b["short"])}</text>'
            f'<text x="{cx:.1f}" y="{h-7}" text-anchor="middle" font-size="7.6" font-weight="700" fill="var(--muted)">{escape(cnt_lbl)}</text>'
        )
    base = f'<path d="M{pl-2} {pt+ph:.1f} H{w-pr+2}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
    return (
        f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Cache input reused by break duration">'
        f'{"".join(grid)}{"".join(bars)}{base}</svg>'
    )


def cache_efficiency_card(stats, cache_upside, cache_gaps, switch_impact, cache_vs_overall=None):
    """Cache efficiency & model-switching impact compared against your own overall average."""
    if not stats or not stats.get("calls"):
        return '<div class="card"><p class="kpi-sub">Cache efficiency will appear after your first recorded calls.</p></div>'
    pct = max(0.0, min(100.0, stats["cache_hit_pct"]))
    r = 41
    circ = 2 * 3.14159265 * r
    dash = circ * pct / 100.0
    cost = stats.get("cost", 0.0)
    out_share = ((stats["cost_thinking"] + stats["cost_visible"]) / cost * 100.0) if cost > 0 else 0.0
    out_tok_pct = (stats["out"] / stats["total"] * 100.0) if stats["total"] > 0 else 0.0

    # Compare recent periods against your overall lifetime cache hit rate
    vs_rows = []
    if cache_vs_overall:
        for label, key in (("Today", "today"), ("Active weekly quota", "week")):
            cmp = cache_vs_overall.get(key)
            if not cmp:
                continue
            saved = cmp["saved_usd"]
            if abs(saved) < 0.005:
                delta_lbl = "on par with your overall average"
            elif saved > 0:
                delta_lbl = f'{_fmt_usd(saved)} less than at your {cmp["baseline_pct"]:.1f}% average'
            else:
                delta_lbl = f'{_fmt_usd(abs(saved))} more than at your {cmp["baseline_pct"]:.1f}% average'
            vs_rows.append(
                f'<div class="reading"><span>{escape(label)} ({cmp["hit_pct"]:.1f}% · {cmp["diff_pts"]:+.1f} pts)</span>'
                f'<b>{escape(delta_lbl)}</b></div>'
            )
    vs_html = (
        '<div class="viz-sub"><div class="row-between"><strong>Recent caching vs. your overall average</strong>'
        f'<span class="pill pill-mint">Baseline {pct:.1f}%</span></div>'
        + "".join(vs_rows)
        + '<p class="kpi-sub">Compares actual spend against what the same input would cost at your own overall cache hit rate.</p></div>'
        if vs_rows else ""
    )

    # Observed fresh-input breakdown (what caused the uncached %)
    miss_html = ""
    parts = (cache_upside or {}).get("miss_parts") or []
    if parts:
        miss_cols = {
            "new_turn": "var(--blue)",
            "cold_break": "var(--amber)",
            "first_turn": "var(--lav)",
            "model_switch": "var(--pink)",
        }
        segs = "".join(
            f'<div style="width:{p["pct"]:.2f}%;background:{miss_cols.get(p["key"], "var(--wash)")}" '
            f'title="{escape(p["label"])}: {p["pct"]:.1f}% ({_fmt_tok(p["tokens"])})"></div>'
            for p in parts
        )
        leg = "".join(
            f'<span><span class="dot" style="background:{miss_cols.get(p["key"], "var(--wash)")}"></span>'
            f'{escape(p["label"])}: <strong>{p["pct"]:.0f}%</strong></span>'
            for p in parts
        )
        rem_pct = max(0.0, 100.0 - pct)
        miss_html = (
            f'<div class="kpi-sub" style="margin-top:8px"><strong>Where the {rem_pct:.1f}% fresh input came from:</strong></div>'
            f'<div class="stack-bar stack-sm">{segs}</div><div class="legend">{leg}</div>'
        )

    # Observed mid-chat switching impact
    sw = switch_impact or {}
    same_n = sw.get("same_count", 0)
    sw_n = sw.get("switch_count", 0)
    same_card = (
        '<div class="reuse-card"><span class="kpi-lbl">Same model &amp; effort</span>'
        + (
            f'<div class="rc-big">{sw["same_hit_pct"]:.1f}%</div>'
            f'<div class="rc-meta">{same_n:,} follow-ups · {_fmt_tok(sw["same_fresh_per_call"])} fresh/call</div>'
            if same_n else '<div class="rc-big">—</div><div class="rc-meta">No follow-ups yet</div>'
        )
        + "</div>"
    )
    sw_card = (
        '<div class="reuse-card is-switch"><span class="kpi-lbl">After model / effort switch</span>'
        + (
            f'<div class="rc-big">{sw["switch_hit_pct"]:.1f}%</div>'
            f'<div class="rc-meta">{sw_n:,} switches · {_fmt_tok(sw["switch_fresh_per_call"])} fresh/call</div>'
            if sw_n else '<div class="rc-big">—</div><div class="rc-meta">No mid-chat switches recorded</div>'
        )
        + "</div>"
    )
    if sw.get("ready"):
        drop = sw["hit_drop_pts"]
        if drop >= 15:
            sw_callout = (
                '<div class="impact"><strong>Less cache reuse after switches</strong>'
                f'<p>Cache reuse was <strong>{drop:.0f} percentage points lower</strong> after a switch. '
                f'Possible repeated input was worth up to <strong>~${sw["est_extra_usd"]:.2f}</strong> '
                'at API rates. Input lengths alone cannot confirm which tokens were repeated. '
                'For related follow-ups, consider staying with the same model and effort.</p></div>'
            )
        else:
            sw_callout = (
                '<div class="impact"><strong>Cache reuse after switching</strong>'
                f'<p>Compared with unchanged follow-ups, the hit rate differed by '
                f'{-drop:+.1f} percentage points across {sw_n:,} switches.</p></div>'
            )
    else:
        sw_callout = (
            f'<p class="kpi-sub" style="margin-top:8px">Too few mid-chat switches ({sw_n}) to measure switching impact reliably (need ≥3 switches and ≥5 same-model follow-ups).</p>'
        )

    return (
        '<div class="card">'
        '<div class="cache-hero">'
        '<div class="donut-wrap" role="img" aria-label="Input cache hit rate gauge">'
        '<svg viewBox="0 0 112 112" width="112" height="112">'
        '<circle cx="56" cy="56" r="41" fill="var(--surface)" stroke="var(--border-ink)" stroke-width="15"/>'
        '<circle cx="56" cy="56" r="41" fill="none" stroke="url(#hatch-empty)" stroke-width="11"/>'
        f'<circle cx="56" cy="56" r="41" fill="none" stroke="var(--mint)" stroke-width="11" '
        f'stroke-linecap="round" stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 56 56)"/>'
        f'<text x="56" y="54" text-anchor="middle" font-size="16" font-weight="900" fill="var(--ink)">{pct:.1f}%</text>'
        '<text x="56" y="67" text-anchor="middle" font-size="7.5" font-weight="800" fill="var(--muted)">INPUT CACHE</text>'
        "</svg></div>"
        '<div class="cache-bars">'
        '<div class="row-between"><strong>Cache efficiency (observed)</strong>'
        f'<span class="pill pill-mint">{pct:.1f}% overall average</span></div>'
        f'<p class="kpi-sub">Recorded usage is worth <strong>${cost:,.2f}</strong> at API prices. '
        f"Output &amp; thinking are {out_tok_pct:.2f}% of tokens but <strong>{out_share:.0f}%</strong> of cost.</p>"
        f"{miss_html}</div></div>"
        f"{vs_html}"
        '<div class="viz-sub">'
        '<div class="row-between"><strong>Model-switching impact (mid-chat)</strong>'
        '<span class="pill pill-pink">Observed follow-ups</span></div>'
        f'<div class="reuse-pair">{same_card}{sw_card}</div>{sw_callout}</div>'
        '<div class="viz-sub">'
        '<div class="row-between"><strong>Cache reuse after breaks (same model)</strong>'
        '<span class="pill pill-blue">% input reused</span></div>'
        '<div class="kpi-sub">Same-model follow-ups grouped by time between calls. This shows observed reuse, not an exact cache expiry time.</div>'
        f"{_cache_gap_svg(cache_gaps)}</div></div>"
    )


def speed_summary_card(speed):
    """Focused generation speed & start wait comparison by model."""
    if not speed or speed.get("n_calls", 0) <= 0:
        return '<div class="card"><p class="kpi-sub">No timing data recorded yet. Run a few chats to measure TTFT and generation speed.</p></div>'
    models = speed.get("models") or []
    max_tps = max((m["med_tps"] for m in models), default=1.0) or 1.0
    m_rows = []
    for idx, m in enumerate(models):
        bw = max(6.0, m["med_tps"] / max_tps * 100.0)
        col = SWATCHES[idx % len(SWATCHES)]
        m_rows.append(
            '<div class="mrank-row">'
            f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
            f'<strong>{escape(m["model"])}</strong> ({m["calls"]:,})</span>'
            f'<span><strong>{m["med_tps"]:.0f} tok/s</strong> · {m["med_ttft"]:.2f}s wait · {m["med_turn"]:.1f}s turn</span></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{bw:.1f}%;background:{col}"></div></div></div>'
        )
    takeaway = ""
    if len(models) >= 2:
        fast, slow = models[0], models[-1]
        ratio = fast["med_tps"] / max(1.0, slow["med_tps"])
        takeaway = (
            f'<p class="kpi-sub" style="margin-top:8px"><strong>Takeaway:</strong> {escape(fast["model"])} streamed '
            f'<strong>{ratio:.1f}× faster</strong> than {escape(slow["model"])} ({fast["med_ttft"]:.1f}s vs. {slow["med_ttft"]:.1f}s median start wait). '
            "Daily speed trends and context-size latency scaling are in Advanced.</p>"
        )
    return (
        '<div class="card">'
        '<div class="row-between"><strong>Generation speed &amp; latency by model</strong>'
        f'<span class="pill pill-mint">Med {speed["med_tps"]:.0f} tok/s · {speed["med_ttft"]:.2f}s wait</span></div>'
        f'<div class="kpi-sub">Across {speed["n_calls"]:,} timed calls ({speed["n_speed"]:,} with speed; 9 in 10 start under {speed["p90_ttft"]:.1f}s).</div>'
        f'<div class="depth-list">{"".join(m_rows) if m_rows else "<p class=kpi-sub>Not enough per-model speed samples yet.</p>"}</div>'
        f"{takeaway}</div>"
    )


def tools_summary_card(tools):
    """Focused agent effort & reliability card (without redundant daily trend chart)."""
    if not tools or tools.get("total_steps", 0) <= 0:
        return '<div class="card"><p class="kpi-sub">No agent step or tool history recorded yet.</p></div>'
    err_pct = 100.0 - tools["success_pct"]
    rel_cls = "pill-mint" if err_pct < 2.0 else ("pill-sun" if err_pct < 5.0 else "pill-primary")
    rel_note = (
        f'Recorded steps ({tools["success_pct"]:.1f}% error-free across {tools["total_steps"]:,} steps).'
        if err_pct < 2.0 else
        f'Elevated step error rate ({err_pct:.1f}% — {tools["error_steps"]:,} errors of {tools["total_steps"]:,} steps); review failing tool commands.'
    )
    duration = f'{tools["med_tool_s"]:.2f}s med' if tools.get("med_tool_s") else "—"
    chips = (
        '<div class="burst-strip">'
        f'<div class="burst-chip"><span>Turns / input</span><strong>{tools["turns_per_prompt"]:.1f}× turns</strong></div>'
        f'<div class="burst-chip"><span>Tools / AI turn</span><strong>{tools["tools_per_turn"]:.2f}</strong></div>'
        f'<div class="burst-chip"><span>Tool runtime</span><strong>{duration}</strong></div>'
        "</div>"
    )
    models = tools.get("models") or []
    m_rows = []
    if models:
        max_r = max((m["tools_per_turn"] for m in models), default=1.0) or 1.0
        for idx, m in enumerate(models[:6]):
            bw = 0.0 if m["tools_per_turn"] <= 0 else max(6.0, m["tools_per_turn"] / max_r * 100.0)
            col = SWATCHES[idx % len(SWATCHES)]
            bar = f'<div style="width:{bw:.1f}%;background:{col}"></div>' if bw > 0 else ""
            m_rows.append(
                '<div class="mrank-row">'
                f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
                f'<strong>{escape(m["model"])}</strong> ({m["turns"]:,} turns)</span>'
                f'<span><strong>{m["tools_per_turn"]:.2f} tools/turn</strong> · {m["tools"]:,} tools</span></div>'
                f'<div class="stack-bar stack-sm">{bar}</div></div>'
            )
    m_block = (
        '<div class="viz-sub">'
        '<div class="row-between"><strong>Tool intensity by model</strong>'
        f'<span class="kpi-sub">{tools["compactions"]:,} compactions · p90 tool {tools["p90_tool_s"]:.1f}s</span></div>'
        '<div class="kpi-sub">Counts actions only. Heavier tasks can require more tools.</div>'
        f'<div class="depth-list">{"".join(m_rows)}</div></div>'
    ) if m_rows else ""
    return (
        '<div class="card">'
        '<div class="row-between"><strong>Agent effort &amp; reliability</strong>'
        f'<span class="pill {rel_cls}">{tools["success_pct"]:.1f}% error-free</span></div>'
        f'<p class="kpi-sub">{rel_note}</p>'
        f"{chips}{m_block}</div>"
    )


def context_cost_card(comparisons):
    pools = []
    for pool in comparisons:
        tiers = pool.get("context", [])
        if not tiers:
            continue
        largest = max(t["cost"] / t["calls"] for t in tiers)
        if largest <= 0:
            continue
        rows = []
        for tier in tiers:
            n = tier["calls"]
            avg = tier["cost"] / n
            components = (("Fresh", "blue", tier["fresh_cost"]), ("Cached", "mint", tier["cache_cost"]),
                          ("Output", "lav", tier["output_cost"]))
            bars = "".join(
                f'<div style="background:var(--{color});width:{cost / n / largest:.3%}"></div>'
                for _, color, cost in components if cost > 0
            )
            costs = " · ".join(f'{label} ${cost / n:.4f}' for label, _, cost in components)
            share = (f'10 calls ≈ {10 * avg / pool["budgets"][0]:.2%} of 5h'
                     if n >= 10 else "Small sample")
            rows.append(
                '<div class="context-band">'
                f'<div class="row-between"><strong>{escape(tier["label"])}</strong><b>${avg:.4f}/call</b></div>'
                f'<div class="stack-bar" aria-hidden="true">{bars}</div>'
                f'<p class="kpi-sub">{costs}</p>'
                f'<p class="kpi-sub">{n:,} calls · {tier["cache_hit_pct"]:.1f}% cached</p>'
                f'<span class="tag">{share}</span></div>'
            )
        summary = ""
        # Compare only well-sampled endpoints. Do not infer causality from task mix.
        sampled = [t for t in tiers if t["calls"] >= 10]
        if len(sampled) >= 2:
            first, last = sampled[0], sampled[-1]
            baseline = first["cost"] / first["calls"]
            if baseline > 0:
                ratio = last["cost"] / last["calls"] / baseline
                summary = (f'<p class="kpi-sub">Average call value in <strong>{escape(last["label"])}</strong> '
                           f'was <strong>{ratio:.2f}×</strong> that in {escape(first["label"])}.</p>')
        missing = f'<p class="kpi-sub">{pool["unpriced"]:,} calls without known prices omitted.</p>' if pool["unpriced"] else ""
        pools.append(
            f'<div class="research-box"><strong>{escape(pool["label"])}</strong>{summary}{missing}{"".join(rows)}</div>'
        )
    if not pools:
        return ""
    return (
        '<div class="card"><div class="row-between"><strong>What do longer inputs cost?</strong>'
        '<span class="pill pill-lav">All local history</span></div>'
        '<p class="kpi-sub">Average API value per call by input size, including cached tokens. '
        'Bars share a scale within each pool.</p>'
        '<div class="context-key kpi-sub"><span><i class="dot" style="background:var(--blue)"></i>Fresh</span>'
        '<span><i class="dot" style="background:var(--mint)"></i>Cached</span>'
        '<span><i class="dot" style="background:var(--lav)"></i>Output incl. thinking</span></div>'
        f'<div class="research-grid">{"".join(pools)}</div>'
        '<p class="kpi-sub research-note">The 10-call estimate uses the full 5h reference. '
        'Models, tasks and output length also vary across groups. Shortening a chat can lose cached input.</p></div>'
    )


def performance_view(stats, cache_upside, cache_gaps, switch_impact, speed, tools, comparisons=()):
    tiles = []
    if stats and stats.get("calls"):
        fresh_pct = max(0.0, 100.0 - stats["cache_hit_pct"])
        tiles.append(_kpi_tile("tone-mint", "Overall cache", "Cache", f'{stats["cache_hit_pct"]:.1f}%', f"{fresh_pct:.1f}% fresh input"))
    if speed and speed.get("n_calls", 0) > 0:
        tiles.append(_kpi_tile("tone-blue", "Start wait", "Clock", f'{speed["med_ttft"]:.2f}s', f'p90 under {speed["p90_ttft"]:.1f}s'))
        tps_v = f'{speed["med_tps"]:.0f}<span class="unit-sm"> tok/s</span>' if speed["n_speed"] else "—"
        tiles.append(_kpi_tile("tone-lav", "Output speed", "Speed", tps_v, f'Med turn {speed["med_turn"]:.1f}s'))
    if tools and tools.get("total_steps", 0) > 0:
        err_pct = 100.0 - tools["success_pct"]
        tone = "tone-mint" if err_pct < 2.0 else ("tone-amber" if err_pct < 5.0 else "tone-primary")
        tiles.append(_kpi_tile(tone, "Reliability", "Shield", f'{tools["success_pct"]:.1f}%', f'{tools["tools_per_turn"]:.2f} tools/turn'))
    strip = f'<div class="kpi-strip">{"".join(tiles)}</div>' if tiles else ""
    return (strip + cache_efficiency_card(stats, cache_upside, cache_gaps, switch_impact)
            + cache_comparison_card(comparisons) + context_cost_card(comparisons)
            + speed_summary_card(speed) + tools_summary_card(tools))


# ---------------------------------------------------------------------------
# Tab 5: Limits
# ---------------------------------------------------------------------------
def limit_stability_card(stability, comparisons=()):
    """Per-pool limit stability & confidence assessment."""
    if not stability:
        return ""
    blocks = []
    for s in stability:
        st_cls = "pill-primary" if s["level"] == "warn" else ("pill-mint" if s["level"] == "ok" else "pill-sun")
        if s["med_5h_cur"] is not None:
            obs_lbl = f'~${s["med_5h_cur"]:.2f}/5h · ~${s["med_wk_cur"]:.2f}/wk'
            obs_sub = f'{s["cur_count"]} current'
        elif s["med_5h_all"] is not None:
            obs_lbl = f'~${s["med_5h_all"]:.2f}/5h · ~${s["med_wk_all"]:.2f}/wk'
            obs_sub = f'{s["all_count"]} all-time'
        else:
            obs_lbl = "No comparable checks yet"
            obs_sub = "0 checks"
        blocks.append(
            f'<div class="stab-card stab-{s["level"]}">'
            f'<div class="row-between"><strong>{escape(s["label"])}</strong>'
            f'<div class="mc-badges"><span class="pill {st_cls}">{escape(s["status"])}</span>'
            '</div></div>'
            '<div class="stab-stats">'
            f'<div><span>Reference</span><b>${s["ref_5h"]:g}/5h · ${s["ref_wk"]:g}/wk</b></div>'
            f'<div><span>Observed med ({escape(obs_sub)})</span><b>{escape(obs_lbl)}</b></div>'
            "</div>"
            f'<p class="kpi-sub" style="margin-top:7px"><strong>What it means:</strong> {escape(s["summary"])}</p>'
            f'<p class="kpi-sub" style="margin-top:4px"><strong>Next step:</strong> {escape(s["action"])}</p>'
            f"{efficiency_note(s, comparisons)}"
            "</div>"
        )
    overall_warn = any(s["level"] == "warn" for s in stability)
    hdr_pill = '<span class="pill pill-primary">Shift detected</span>' if overall_warn else '<span class="pill pill-mint">No confirmed cut</span>'
    return (
        '<div class="card">'
        f'<div class="row-between"><strong>Limit stability</strong>{hdr_pill}</div>'
        '<div class="kpi-sub">Distinguishes genuine repeated shifts (2+ consecutive same-direction checks) from isolated meter lag or Cloud Agent usage.</div>'
        f'<div class="stab-grid">{"".join(blocks)}</div></div>'
    )


def plan_value_visual(caps, lifetime, paid_inr=None, fx=85, forecast=None):
    if not caps:
        return ""
    refs = []
    for key, label in (("gemini", "Gemini"), ("3p", "Claude &amp; GPT")):
        short, weekly = caps[key + "_5h"], caps[key + "_weekly"]
        if min(short, weekly) > 0:
            refs.append(f'<div class="row-between"><strong>{label} pool</strong>'
                        f'<span>5h ~${short:g} · Weekly ~${weekly:g}</span></div>')
    # Live remaining headroom rows (when online)
    live_rows = []
    if forecast and forecast.get("ok"):
        for fp in forecast.get("pools") or ():
            if fp["cap_wk"] <= 0 or fp["rem_wk"] is None:
                continue
            pct = fp["rem_wk"] * 100.0
            col = "var(--mint)" if pct >= 50 else ("var(--amber)" if pct >= 20 else "var(--primary)")
            live_rows.append(
                '<div class="mrank-row">'
                f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
                f'<strong>{escape(fp["name"])} weekly left</strong></span>'
                f'<span><strong>{pct:.1f}%</strong> (~${fp["rem_wk_usd"]:.2f} / ${fp["cap_wk"]:g} est.) · {escape(fp["reset_weekly"])}</span></div>'
                f'<div class="stack-bar stack-sm"><div style="width:{max(2.0 if pct > 0 else 0.0, pct):.1f}%;background:{col}"></div></div></div>'
            )
    live_block = (
        '<div class="viz-sub">'
        '<div class="row-between"><strong>Remaining weekly headroom right now</strong>'
        '<span class="pill pill-blue">Live % · Est. $</span></div>'
        f'<div class="depth-list">{"".join(live_rows)}</div></div>'
    ) if live_rows else ""

    bill = ""
    if paid_inr and paid_inr > 0:
        bill = (f'<p class="kpi-sub">At ₹{fx:g} per dollar, lifetime API value is about ₹{lifetime*fx:,.0f}. '
                f'Your entered subscription payment is ₹{paid_inr:g} per bill.</p>')
    return (
        '<div class="card"><strong>What the allowances are worth</strong>'
        '<p class="kpi-sub">Each pool has two limits. These estimates use public API prices.</p>'
        f'{"".join(refs)}{live_block}<div class="research-note">Lifetime API value on this device '
        f'<strong>${lifetime:,.2f}</strong></div>{bill}</div>'
    )


def limit_detection_card(changes, has_alert, saved_notices_html):
    """Meaningful limit-change detection notes & summary of flagged history."""
    notes_html = (
        '<ul class="banner-notes">' + "".join(f"<li>{escape(c)}</li>" for c in changes) + "</ul>"
        if changes else '<p class="kpi-sub" style="margin-top:6px">No check notes from this refresh.</p>'
    )
    pill = '<span class="pill pill-sun">Review notes</span>' if has_alert else '<span class="pill pill-mint">Clean check</span>'
    return (
        '<div class="card">'
        f'<div class="row-between"><strong>Latest limit-change check</strong>{pill}</div>'
        f"{notes_html}"
        f'{f"<div class=\"viz-sub\">{saved_notices_html}</div>" if saved_notices_html else ""}'
        '<p class="kpi-sub" style="margin-top:10px">Open <strong>Advanced</strong> for implied-cap verification plots, raw interval readings, and price-set boundaries.</p></div>'
    )


def limits_view(stability, caps, forecast, lifetime, paid_inr, fx, changes, has_alert, saved_notices_html, comparisons=()):
    return (
        limit_stability_card(stability, comparisons)
        + plan_value_visual(caps, lifetime, paid_inr, fx, forecast)
        + limit_detection_card(changes, has_alert, saved_notices_html)
    )


# ---------------------------------------------------------------------------
# Separate View: Advanced Diagnostics (infrequently needed deep-dive tools)
# ---------------------------------------------------------------------------
def peak_visual(peaks):
    if not peaks:
        return ""
    tiles = []
    for p in peaks:
        ratio = p["cost"] / p["cap"]
        color = "blue" if p["period"] == "5 hours" else "lav"
        pill_cls = "pill-primary" if ratio >= 1.0 else ("pill-sun" if ratio >= 0.8 else "pill-mint")
        tiles.append(
            f'<div class="peak"><div class="row-between"><strong>{escape(p["name"])} · {p["period"]}</strong>'
            f'<span class="pill {pill_cls}">{ratio:.1%}</span></div>'
            f'<div class="row-between"><span>${p["cost"]:.2f} / ${p["cap"]:g}</span></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{min(1, ratio):.2%};background:var(--{color})"></div></div>'
            f'<div class="kpi-sub">Ended {escape(p["end"])}</div></div>'
        )
    return (
        '<div class="peak-box"><div class="row-between"><strong>Highest recorded quota usage</strong>'
        '<span class="pill pill-sun">Peak window</span></div>'
        '<p class="kpi-sub">Local API value in completed cycles estimated from saved resets. Unobserved cycles are omitted.</p>'
        f'<div class="peak-grid">{"".join(tiles)}</div></div>'
    )


def top_chats_visual(top_chats):
    """Anonymous leaderboard of heaviest main chats (zero titles or IDs)."""
    if not top_chats or not top_chats.get("rows"):
        return ""
    rows = top_chats["rows"]
    max_c = max(r["cost"] for r in rows) or 1.0
    cols = ("var(--blue)", "var(--lav)", "var(--mint)", "var(--amber)", "var(--pink)")
    items = []
    for idx, r in enumerate(rows):
        bw = max(6.0, r["cost"] / max_c * 100.0)
        col = cols[idx % len(cols)]
        c_word = "call" if r["calls"] == 1 else "calls"
        pool_lbl = r.get("pool_label", "")
        span = r["span"]
        elapsed = ""
        if span is not None:
            minutes = int(span // 60)
            elapsed = f" · {minutes//60}h {minutes%60}m" if minutes >= 60 else (f" · {minutes}m" if minutes else " · &lt;1m")
        cap_note = (
            f'Peak recorded 5h quota · ${r["peak"]:.2f} · {r["pct_5h"]:.0f}% of {escape(pool_lbl)} 5h ref'
            if r["peak"] is not None else "Peak unavailable without matching 5-hour reset and call times"
        )
        vs = r.get("cache_vs")
        if vs:
            if abs(vs["saved_usd"]) < 0.005:
                vs_note = f' ({vs["diff_pts"]:+.1f} pts vs {vs["baseline_pct"]:.1f}% avg)'
            elif vs["saved_usd"] > 0:
                vs_note = f' ({vs["diff_pts"]:+.1f} pts · {_fmt_usd(vs["saved_usd"])} less than {vs["baseline_pct"]:.1f}% avg)'
            else:
                vs_note = f' ({vs["diff_pts"]:+.1f} pts · {_fmt_usd(abs(vs["saved_usd"]))} more than {vs["baseline_pct"]:.1f}% avg)'
        else:
            vs_note = ""
        items.append(
            '<div class="chat-row">'
            '<div class="row-between kpi-sub">'
            f'<span><span class="rank-badge" style="background:{col}">#{idx+1}</span>'
            f'<strong>{escape(r["day"])}</strong>{elapsed} · {r["calls"]:,} {c_word}</span>'
            f'<strong>${r["cost"]:.2f}</strong></div>'
            f'<div class="stack-bar stack-sm"><div style="width:{bw:.1f}%;background:{col}"></div></div>'
            f'<div class="kpi-sub">{cap_note} · {_fmt_tok(r["peak_ctx"])} peak ctx · {r["cache_hit_pct"]:.1f}% cache{escape(vs_note)}</div></div>'
        )
    tot = top_chats["total_chats"]
    pill = f"Top {len(rows)} of {tot:,} chats" if tot > len(rows) else f'{tot:,} {"chat" if tot == 1 else "chats"}'
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Heaviest chats (anonymous)</strong>'
        f'<span class="pill pill-sun">{escape(pill)}</span></div>'
        '<div class="kpi-sub">Total API value per main chat (zero chat titles or IDs stored).</div>'
        f'<div class="chat-list">{"".join(items)}</div></div>'
    )


def model_changes_visual(changes):
    """Detailed week-over-week metrics for the same model (Advanced diagnostic)."""
    if not changes:
        return ""
    cards = []
    for name, a, b in changes:
        cells = []
        for key, label, fmt in (
            ("wait", "Wait to start", "{:.2f}s"),
            ("speed", "Tokens/sec", "{:.0f}"),
            ("tools", "Tools/turn", "{:.2f}"),
            ("cost", "API $/call", "${:.4f}"),
            ("cache_hit_pct", "Cache hit", "{:.1f}%"),
            ("total", "Tokens/call", None),
            ("thinking", "Thinking/call", None),
        ):
            if a[key] is None or b[key] is None:
                continue
            values = []
            for s in (a, b):
                v = s[key] / s["calls"] if key in ("total", "thinking", "cost") else s[key]
                values.append(fmt.format(v) if fmt else _fmt_tok(v))
            cells.append(f"<div><span>{label}</span><strong>{values[0]} → {values[1]}</strong></div>")
        cards.append(
            f'<div class="shift"><div class="row-between"><strong>{escape(name)}</strong>'
            f'<span class="pill pill-lav">{a["calls"]:,} → {b["calls"]:,}</span></div>'
            f'<div class="shift-metrics">{"".join(cells)}</div></div>'
        )
    return (
        '<div class="card"><div class="row-between"><strong>Same model across weekly quotas</strong>'
        f'<span class="pill pill-blue">{len(cards)} {"model" if len(cards) == 1 else "models"}</span></div>'
        '<p class="kpi-sub">Earlier cycle → current cycle at the same point. Wait and speed need 10 samples each.</p>'
        f'<div class="shift-grid">{"".join(cards)}</div></div>'
    )


def subagent_split_visual(split):
    """Main chats vs helper subagents API-value split (Advanced diagnostic)."""
    if not split or (split["main_calls"] + split["sub_calls"]) <= 0:
        return ""
    mp, sp = split["main_pct"], split["sub_pct"]
    pill = f"Subagents: {sp:.1f}%" if split["sub_calls"] > 0 else "Main chats only"
    m_bar = f'<div style="width:{mp:.1f}%;background:var(--blue)"></div>' if mp > 0 else ""
    s_bar = f'<div style="width:{sp:.1f}%;background:var(--lav)"></div>' if sp > 0 else ""

    def detail(key):
        usage = split.get(key + "_usage")
        count = split[key + "_calls"]
        if not usage or not count:
            return ""
        hit = f'{usage["hit"]:.1f}% cached' if usage["hit"] is not None else "No input"
        return (f'<p class="rc-meta">{_fmt_tok(usage["tokens"])} tokens · {hit}</p>'
                f'<p class="rc-meta">${split[key + "_cost"] / count:.4f} per call</p>')

    note = ""
    if split["sub_calls"]:
        note = ('<p class="kpi-sub research-note">Shares use API value. Helpers handle different tasks. '
                'These logs cannot show how much the same work would cost without them.</p>')
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Main chats vs. subagents</strong>'
        f'<span class="pill pill-lav">{escape(pill)}</span></div>'
        f'<div class="split-bar" style="margin-top:10px">{m_bar}{s_bar}</div>'
        '<div class="reuse-pair">'
        '<div class="reuse-card" style="background:var(--tint-blue)">'
        '<span class="kpi-lbl">Main chats</span>'
        f'<div class="rc-big">{mp:.1f}%</div>'
        f'<div class="rc-meta">${split["main_cost"]:.2f} · {split["main_calls"]:,} calls · {split["main_chats"]:,} chats</div>{detail("main")}</div>'
        '<div class="reuse-card" style="background:var(--tint-lav)">'
        '<span class="kpi-lbl">Subagents</span>'
        f'<div class="rc-big">{sp:.1f}%</div>'
        f'<div class="rc-meta">${split["sub_cost"]:.2f} · {split["sub_calls"]:,} calls · {split["sub_runs"]:,} runs</div>{detail("sub")}</div>'
        f"</div>{note}</div>"
    )


def context_depth_visual(depth):
    """4-tier breakdown of input context size per call (Advanced diagnostic)."""
    if not depth or not depth.get("tiers"):
        return ""
    tiers = depth["tiers"]
    max_pct = max((t["call_pct"] for t in tiers), default=1.0) or 1.0
    cols = {"quick": "var(--blue)", "medium": "var(--amber)", "deep": "var(--lav)", "marathon": "var(--primary)"}
    rows = []
    for t in tiers:
        bw = 0.0 if t["calls"] == 0 else max(4.0, t["call_pct"] / max_pct * 100.0)
        col = cols.get(t["key"], "var(--wash)")
        bar = f'<div style="width:{bw:.1f}%;background:{col}"></div>' if t["calls"] > 0 else ""
        meta = f'<strong>{t["cache_hit_pct"]:.0f}% cache</strong> · {t["cost_pct"]:.0f}% of $' if t["calls"] > 0 else "—"
        rows.append(
            '<div class="mrank-row">'
            f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
            f'<strong>{escape(t["label"])}</strong> ({t["call_pct"]:.0f}% · {t["calls"]:,})</span>'
            f"<span>{meta}</span></div>"
            f'<div class="stack-bar stack-sm">{bar}</div></div>'
        )
    avg_part = f' · Avg {depth["avg_turns"]:.0f} calls/chat' if depth.get("avg_turns", 0) >= 1 else ""
    pill = f'Peak {_fmt_tok(depth["peak_ctx"])}{avg_part}'
    return (
        '<div class="viz-box">'
        '<div class="row-between"><strong>Chat context depth distribution</strong>'
        f'<span class="pill pill-sun">{escape(pill)}</span></div>'
        f'<div class="depth-list">{"".join(rows)}</div></div>'
    )


def speed_advanced_cards(speed):
    """Daily speed/TTFT trend & context-size latency scaling (Advanced diagnostics)."""
    if not speed or speed.get("n_calls", 0) <= 0:
        return ""
    trend_card = ""
    tdays = speed.get("trend_days") or []
    if len(tdays) >= 2:
        n = len(tdays)
        w, h = 420, 200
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
            bars.append(
                f'<rect x="{cx - bar_w/2:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3" '
                f'fill="url(#hatch-mint)" stroke="var(--border-ink)" stroke-width="1.5">'
                f'<title>{escape(day)}: {tps_v:.0f} tok/s · {ttft:.2f}s TTFT ({cnt} calls)</title></rect>'
            )
            ty = pt + ph * (1.0 - min(max_ttft, ttft) / max_ttft)
            ttft_pts.append((cx, ty, day, ttft, tps_v, cnt))
            if label_every == 1 or (i % label_every == 0 and (n - 1 - i) >= 2) or i == n - 1:
                x_lbls.append(f'<text x="{cx:.1f}" y="{h-9}" text-anchor="middle" font-size="8.5" font-weight="800" fill="var(--muted)">{escape(day[5:])}</text>')
        base_axis = f'<path d="M{pl} {pt+ph:.1f} H{w-pr}" stroke="var(--border-ink)" stroke-width="2.2" stroke-linecap="round"/>'
        pts_str = " ".join(f"{x:.1f},{y:.1f}" for x, y, *_ in ttft_pts)
        line_svg = (
            f'<g><polyline points="{pts_str}" fill="none" stroke="var(--border-ink)" stroke-width="4.4" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<polyline points="{pts_str}" fill="none" stroke="var(--blue)" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/></g>'
        )
        dots = "".join(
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
        trend_card = (
            '<div class="card">'
            f'<div class="row-between"><strong>Speed &amp; wait time over time</strong>'
            f'<span class="pill pill-sun">{escape(speed["trend_model"])}</span></div>'
            f'<svg class="neo-svg" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Daily median speed and TTFT over time">'
            f'{"".join(grid)}{"".join(bars)}{base_axis}{line_svg}{dots}{hdr_badges}{"".join(x_lbls)}</svg></div>'
        )

    ctx_card = ""
    by_ctx = speed.get("by_context") or []
    if by_ctx:
        ceil_note = f' · {_fmt_tok(max(speed["ctx_ceilings"]))} max window' if speed.get("ctx_ceilings") else ""
        max_ct = max((t["med_ttft"] for t in by_ctx), default=1.0) or 1.0
        cols = {"quick": "var(--blue)", "medium": "var(--amber)", "deep": "var(--lav)", "marathon": "var(--primary)"}
        c_rows = []
        for t in by_ctx:
            bw = max(6.0, t["med_ttft"] / max_ct * 100.0)
            col = cols.get(t["key"], "var(--wash)")
            tps_part = f' · {t["med_tps"]:.0f} tok/s' if t["med_tps"] > 0 else ""
            c_rows.append(
                '<div class="mrank-row">'
                f'<div class="row-between kpi-sub"><span><span class="dot" style="background:{col}"></span>'
                f'<strong>{escape(t["label"])}</strong> ({t["calls"]:,})</span>'
                f'<span><strong>{t["med_ttft"]:.2f}s TTFT</strong>{tps_part}</span></div>'
                f'<div class="stack-bar stack-sm"><div style="width:{bw:.1f}%;background:{col}"></div></div></div>'
            )
        ct = speed.get("cache_ttft")
        cache_note = (
            f'<div class="impact"><strong>Warm vs. cold start wait (≥50K context)</strong>'
            f'<p>Warm cached turns (≥80% hit): <strong>{ct["warm"]:.2f}s</strong> ({ct["warm_n"]:,} calls) vs. '
            f'cold (&lt;20% hit): <strong>{ct["cold"]:.2f}s</strong> ({ct["cold_n"]:,} calls).</p></div>'
        ) if ct else ""
        ctx_card = (
            '<div class="card">'
            '<div class="row-between"><strong>Context size vs. start wait (TTFT)</strong>'
            f'<span class="pill pill-lav">{escape(speed["ctx_model"])}{ceil_note}</span></div>'
            f'<div class="depth-list">{"".join(c_rows)}</div>{cache_note}</div>'
        )
    return trend_card + ctx_card


def token_cost_mix_card(stats):
    """Token Volume % vs. Estimated Cost % breakdown (Advanced diagnostic)."""
    if not stats or not stats.get("total") or not stats.get("cost"):
        return ""
    tot_t = max(1, stats["total"])
    w_cache = stats["cache_read"] / tot_t * 100.0
    w_fresh = stats["fresh_in"] / tot_t * 100.0
    w_think = stats["thinking"] / tot_t * 100.0
    w_vis = stats["visible"] / tot_t * 100.0

    c_tot = max(1e-9, stats["cost"])
    wc_cache = stats["cost_cache"] / c_tot * 100.0
    wc_fresh = stats["cost_fresh"] / c_tot * 100.0
    wc_think = stats["cost_thinking"] / c_tot * 100.0
    wc_vis = stats["cost_visible"] / c_tot * 100.0
    return (
        '<div class="card">'
        f'<div class="row-between"><strong>Token volume vs. API cost mix</strong>'
        f'<span class="pill pill-sun">{_fmt_tok(stats["total"])} tokens · ${stats["cost"]:,.2f}</span></div>'
        '<div style="margin-top:8px" class="row-between kpi-sub"><span><strong>By Token Volume</strong></span>'
        f"<span>Cache = {w_cache:.1f}%</span></div>"
        f'<div class="stack-bar"><div class="seg-cache" style="width:{w_cache:.2f}%"></div>'
        f'<div class="seg-fresh" style="width:{w_fresh:.2f}%"></div>'
        f'<div class="seg-think" style="width:{w_think:.2f}%"></div>'
        f'<div class="seg-vis" style="width:{w_vis:.2f}%"></div></div>'
        '<div class="row-between kpi-sub"><span><strong>By Estimated Cost</strong></span>'
        f"<span>Output + thinking = {wc_think+wc_vis:.1f}% (from {w_think+w_vis:.2f}% of tokens)</span></div>"
        f'<div class="stack-bar"><div class="seg-cache" style="width:{wc_cache:.2f}%"></div>'
        f'<div class="seg-fresh" style="width:{wc_fresh:.2f}%"></div>'
        f'<div class="seg-think" style="width:{wc_think:.2f}%"></div>'
        f'<div class="seg-vis" style="width:{wc_vis:.2f}%"></div></div>'
        '<div class="vc-grid">'
        f'<div class="vc-chip"><div class="vc-name">Cached</div><b>${stats["cost_cache"]:.2f}</b><span>{wc_cache:.1f}% $ · {_fmt_tok(stats["cache_read"])}</span></div>'
        f'<div class="vc-chip"><div class="vc-name">New input</div><b>${stats["cost_fresh"]:.2f}</b><span>{wc_fresh:.1f}% $ · {_fmt_tok(stats["fresh_in"])}</span></div>'
        f'<div class="vc-chip"><div class="vc-name">Thinking</div><b>${stats["cost_thinking"]:.2f}</b><span>{wc_think:.1f}% $ · {_fmt_tok(stats["thinking"])}</span></div>'
        f'<div class="vc-chip"><div class="vc-name">Reply</div><b>${stats["cost_visible"]:.2f}</b><span>{wc_vis:.1f}% $ · {_fmt_tok(stats["visible"])}</span></div>'
        "</div></div>"
    )


def advanced_view(trends, peaks, top_chats, model_changes, speed, ctx_depth, sub_split, stats,
                  by_model, recent_by_model, wl_models, value_details_html, diag_note=""):
    """Separate Advanced Diagnostics view for deep verification plots and complete archives."""
    intro = (
        '<div class="banner banner-info">'
        '<div class="banner-head"><span class="signal" aria-hidden="true">⚙</span>'
        "<span>Advanced diagnostics &amp; full archives</span></div>"
        '<p class="banner-sub">Infrequently needed verification plots, full model &amp; daily archives, '
        f"and deeper latency diagnostics.{f' {escape(diag_note)}' if diag_note else ''}</p></div>"
    )
    peaks_html = peak_visual(peaks)
    top_html = top_chats_visual(top_chats)
    peaks_chats = f'<div class="card">{peaks_html}{top_html}</div>' if (peaks_html or top_html) else ""

    ctx_html = context_depth_visual(ctx_depth)
    sub_html = subagent_split_visual(sub_split)
    deep_card = f'<div class="card">{ctx_html}{sub_html}</div>' if (ctx_html or sub_html) else ""

    # Complete model archive (all models ever used)
    all_models_card = ""
    if by_model:
        total_cost = max(1e-9, stats.get("cost", 0.0))
        max_c = max((ms["cost"] for _, ms in by_model), default=0.0) or 1.0
        by_name = (wl_models or {}).get("by_name", {})
        cards = [
            _render_model_card(m, ms, total_cost, max_c, recent_by_model, by_name.get(m))
            for m, ms in by_model
        ]
        all_models_card = (
            '<div class="card">'
            f'<div class="row-between"><strong>Complete model archive</strong>'
            f'<span class="pill pill-lav">All {len(by_model)} {"model" if len(by_model) == 1 else "models"}</span></div>'
            '<div class="kpi-sub">Every model seen in retained local logs, sorted by lifetime API-equivalent value.</div>'
            f'<div class="model-deck">{"".join(cards)}</div></div>'
        )

    ledger_card = f'<div class="card">{value_details_html}</div>' if value_details_html else ""
    return (
        intro
        + (trends or "")
        + peaks_chats
        + (model_changes or "")
        + speed_advanced_cards(speed)
        + deep_card
        + all_models_card
        + ledger_card
    )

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
        for tid, name in tabs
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


# ---------------------------------------------------------------------------
# Tab 5: Limits
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Separate View: Advanced Diagnostics (infrequently needed deep-dive tools)
# ---------------------------------------------------------------------------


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



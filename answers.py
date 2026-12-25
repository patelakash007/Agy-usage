"""Small question-led cards shared by the manual phone report."""
from datetime import date, timedelta
from html import escape
from statistics import median

from daily import POOLS
from report_views import amount, card, figures, fmt, line, metric, note


def meter(label, value, fraction, color="mint"):
    return ('<div class="meter">' + line(label, value) + '<div class="rail">'
            f'<i style="width:{min(1, max(0, fraction)):.2%};background:var(--{color})"></i></div></div>')


def home(d, periods, forecast, data, summary, partial=False):
    pools = forecast.get("pools", [])
    warnings, meters, readings = [], [], []
    for p in pools:
        body = ""
        for kind, key, label in (("5h", "s5", "5 hours"), ("weekly", "wk", "Week")):
            left = p["rem_5h" if kind == "5h" else "rem_wk"]
            if left is None:
                continue
            readings.append((left, p["name"], label))
            risk = p[key + "_status"] in ("exhausted", "at_risk")
            if risk and not partial:
                warnings.append((p[key + "_hrs_to_empty"] or 0, p["name"] + " · " + label,
                                 p[key + "_note"]))
            body += meter(label, f"{left:.2%} left", left, "primary" if left < .1 or risk else "mint")
            body += note(p["reset_" + kind])
            if risk and not partial:
                body += note("Exhausted" if p[key + "_status"] == "exhausted" else "May run out early")
        if body:
            meters.append('<div class="pool-read"><strong>' + escape(p["name"]) + '</strong>' + body + '</div>')
    if partial and readings:
        left, name, _ = min(readings)
        title = f"{name} is running low" if left < .1 else "Partial quota reading"
        text = "Only the meters below were reported. Forecasts are paused."
    elif warnings:
        _, title, text = min(warnings)
    elif not meters:
        title, text = "Live quota unavailable", "Local activity is shown below. Check Quota for details."
    else:
        left, name, _ = min(readings)
        title = "Your pace looks comfortable" if left >= .5 else f"{name} has the least left"
        text = ("Still learning your pace since reset." if any(
            p[k] in ("early", "unknown") for p in pools for k in ("wk_status", "s5_status"))
                else "At your current pace, the reported limits should last until reset.")
    intro = ('<div class="card now"><small>CAN I KEEP WORKING?</small>'
             f'<h3>{escape(title)}</h3>{note(text)}<div class="pool-pair">{"".join(meters)}</div></div>')
    a = periods["day"]
    old = d.get("previous")
    body = figures((amount(a["cost"]), "API value"), (fmt(a["total"]), "Tokens"),
                   (fmt(data["activity"]["day"]["messages"]), "Messages"), (fmt(a["calls"]), "Calls"))
    if a["total_in"]:
        body += line("Input reused", fmt(a["cache_hit_pct"], ".1f", "%"))
    if old:
        delta = a["calls"] - old["calls"]
        text = f'{abs(delta):,} {"more" if delta > 0 else "fewer"} calls' if delta else "The same number of calls"
        body += note(f'{text} than yesterday at this time. API value went from {amount(old["cost"])} to {amount(a["cost"])}.')
        body += cost_story(d.get("drivers"))
        if a["total_in"] and old["total_in"]:
            body += line("Cache hit change", f'{a["cache_hit_pct"]-old["cache_hit_pct"]:+.1f} points')
    else:
        body += note("No earlier comparison yet." if data["history_ok"] else "Partial scan. Comparisons paused.")
    spotlight = ""
    for name, profile in d["profiles"].items():
        if profile["comparison"] and all(profile["samples"]):
            spotlight = card(name, note(model_story(*profile["comparison"])), "Since yesterday", "lav")
            break
    signals = [f"{name} · {key} {change}" for name, key, change in data["alerts"][:3]]
    if not signals and not spotlight:
        signals += [p["sentence"] for p in summary.get("pools", [])[:1]]
    if not data["history_ok"]:
        signals = ["Some local records are missing. Check Changes before relying on these totals."]
    if not signals and not spotlight:
        signals = ["No confirmed shifts yet. See Changes for the checks behind this summary."]
    notices = card("What changed?", "".join(note(s) for s in signals), "Weekly checks", "sun") if signals else ""
    return intro + card("Today since midnight", body, "On this phone", "blue") + spotlight + notices


def quotas(forecast, stability, partial=False):
    out = []
    for p in forecast.get("pools", []):
        body = ""
        for k, cap, key, label in (("5h", "cap_5h", "s5", "5 hours"), ("weekly", "cap_wk", "wk", "Weekly")):
            left = p["rem_5h" if k == "5h" else "rem_wk"]
            if not p[cap] or left is None:
                continue
            body += meter(label, f"{1-left:.1%} used", 1-left, "blue")
            if partial:
                body += note(p["reset_" + k])
                continue
            body += line("Used / reference", f'{amount((1-left)*p[cap])} / {amount(p[cap])}')
            body += line("Remaining", amount(left*p[cap])) + note(p["reset_" + k])
            if p[key + "_note"]:
                body += note(p[key + "_note"])
        if body:
            if not partial:
                body += line("Safe weekly pace", p["safe_label"])
            out.append(card(p["name"], body, "Partial reading" if partial else "API estimates"))
    for s in stability or ():
        short, week = s["med_5h_cur"], s["med_wk_cur"]
        body = line("Reference · week ÷ 5 hours", f'{s["ref_wk"]/s["ref_5h"]:.2f}×') if s["ref_5h"] else ""
        if short and week:
            body += line("Observed · ratio of medians", f'{week/short:.2f}×')
        body += note(s["summary"])
        if partial:
            body += note("Based on earlier complete readings.")
        out.append(card(s["label"] + " · Did the limits move?", body, s["status"], "sun"))
    return "".join(out)


def baseline_and_resets(baseline, refills, partial=False, stability=None):
    out = []
    if baseline:
        stab_by_pool = {s["pool"]: s for s in (stability or ())}
        since = date.fromisoformat(baseline[0]["since"])
        body = note(f"Compares comparable cap checks before {since:%d %b %Y} (baseline) against checks from {since:%d %b %Y} onward to spot buffs or nerfs.")
        tone = "sun"
        badge = "Tracking"
        mixed = False
        for b in baseline:
            stab = stab_by_pool.get(b["pool"])
            streak = stab.get("streak") if stab else None
            pool_status = b["status"]
            if streak and pool_status in ("Holding steady", "Tracking"):
                pool_status = "Repeated shift"
            if pool_status == "Possible nerf":
                tone, badge = "primary", "Possible nerf"
            elif pool_status == "Repeated shift" and badge != "Possible nerf":
                tone = "primary" if streak[0].startswith("lower") else "sun"
                badge = "Repeated shift"
            elif pool_status == "Ratio shifted" and badge not in ("Possible nerf", "Repeated shift"):
                tone, badge = "sun", "Ratio shifted"
            elif pool_status == "Possible buff" and badge not in ("Possible nerf", "Repeated shift", "Ratio shifted"):
                tone, badge = "mint", "Possible buff"
            elif pool_status == "Holding steady" and badge == "Tracking":
                tone, badge = "mint", "Holding steady"
            if b.get("mixed_rates"):
                mixed = True
            body += f'<h4>{escape(b["label"])} · {escape(pool_status)}</h4>'
            body += line(f'Baseline ({b["base_count"]} checks)', f'~{amount(b["base_5h"])}/5h · ~{amount(b["base_wk"])}/wk')
            if b["cur_count"]:
                body += line(f'Since {since:%d %b} ({b["cur_count"]} {"check" if b["cur_count"] == 1 else "checks"})',
                             f'~{amount(b["cur_5h"])}/5h · ~{amount(b["cur_wk"])}/wk')
            if stab and stab.get("cur_count"):
                short, week = stab.get("med_5h_cur"), stab.get("med_wk_cur")
                ratio_txt = f' · ratio {week/short:.2f}×' if short and week else ""
                body += line("Current price set", f'{stab["matched_cur"]}/{stab["cur_count"]} matched{ratio_txt}')
            if streak:
                direction_word = "lower" if streak[0].startswith("lower") else "higher"
                body += line("Recent streak",
                             f'{streak[1]} {direction_word} in a row · latest ~{amount(streak[2]["cap_5h"])}/5h · ~{amount(streak[2]["cap_weekly"])}/wk')
            body += note(b["verdict"])
        if mixed:
            body += note("Checks span multiple price-table updates. Verify no existing model prices changed if a shift appears.")
        if partial:
            body += note("Based on earlier complete readings.")
        out.append(card(f"Buff or nerf since {since:%d %b %Y}?", body, badge, tone))
    if refills:
        since_str = baseline[0]["since"] if baseline else ""
        total_usd = sum(r["usd"] for r in refills)
        since_refills = [r for r in refills if not since_str or r["end"][:10] >= since_str]
        body = figures((fmt(len(refills)), "Detected"), (amount(total_usd), "Est. bonus credited"))
        if since_str and len(since_refills) != len(refills):
            body += line(f"Since {date.fromisoformat(since_str):%d %b %Y}",
                         f"{len(since_refills)} · {amount(sum(r['usd'] for r in since_refills))}")
        for r in reversed(refills[-6:]):
            kind = "silent full" if r["kind"] == "silent" and r["full_reset"] else (
                "silent" if r["kind"] == "silent" else ("full" if r["full_reset"] else "partial"))
            body += line(f'{r["end"][5:16].replace("T", " ")} · {r["label"]}', f'+{amount(r["usd"])} (+{r["pct"]:.1%}) · {kind}')
        body += note("Detects when Google refills your weekly meter without pushing back your weekly reset date. "
                     "Silent refills are inferred when a new 5-hour window drains more than the weekly meter dropped.")
        out.append(card("Bonus quota resets", body, f"{len(refills)} detected", "mint"))
    return "".join(out)


def receipt(d, fx):
    out = []
    gaps_by_after = {}
    for gap in d.get("gaps", ()):
        gaps_by_after.setdefault(gap["after"], []).append(gap)
    for i, cycle in enumerate(d["cycles"]):
        calendar = not i and d.get("calendar")
        a = cycle["stats"]
        title = "This calendar month" if calendar else "Subscription period"
        start, end = cycle["start"], cycle["end"]
        start_lbl = f'{start:%d %b %Y}' + (f' {cycle["start_time"]}' if cycle.get("start_time") else "")
        end_lbl = f'{end:%d %b %Y}' + (f' {cycle["end_time"]}' if cycle.get("end_time") else "")
        body = note(f'{start_lbl} – {end_lbl} · counted through {cycle["through"]:%d %b}')
        body += figures((amount(a["cost"]), "Recorded API value"), (fmt(a["calls"]), "Calls"))
        if cycle["partial"]:
            first = cycle["recorded_from"]
            body += note(f"Partial coverage. Records begin {first:%d %b %Y}." if first else "No dated records for this period.")
        if not cycle["priced"]:
            body += note("Some prices are unknown. Dollar totals exclude those calls.")
        paid = cycle["paid"]
        if paid:
            body += line("Paid", f"₹{paid:,.2f}")
            if a["calls"] and cycle["priced"] and fx > 0:
                value = fx*a["cost"]
                diff = value - paid
                sign = "+" if diff >= 0 else "−"
                body += line(f"API value at ₹{fx:g}/$", f"₹{value:,.0f}")
                body += line("Value per ₹1 paid", f"₹{value/paid:.2f}") + line("Difference", f"{sign}₹{abs(diff):,.0f}")
        for key, potential in cycle["potential"].items():
            if potential:
                used = a[key + "_cost"]
                body += meter(POOLS[key], f"{amount(used)} / {amount(potential)} · {used/potential:.1%}", used/potential, "lav")
        body += note("Local value vs full-period estimate from historical weekly limits. This is not a monthly quota.")
        if calendar:
            body += note("Calendar total overlaps the receipts below. Keep it separate from paid usage." if d["plan_count"]
                         else "No current billing dates. This covers the calendar month.")
        out.append(card(title, body, "Value", "lav"))
        if not calendar:
            for gap in gaps_by_after.get(start, ()):
                gs = gap["stats"]
                g_start = f'{gap["start"]:%d %b %Y}' + (f' {gap["start_time"]}' if gap.get("start_time") else "")
                g_end = f'{gap["end"]:%d %b %Y}' + (f' {gap["end_time"]}' if gap.get("end_time") else "")
                gap_note = note("Included in daily and lifetime totals (such as Free-plan usage between subscriptions).")
                if not gap.get("priced", True):
                    gap_note = note("Some prices are unknown. Dollar totals exclude those calls.") + gap_note
                out.append(card(f"{g_start} – {g_end} · Between plans",
                                line("Outside paid plans", f'{gs["calls"]:,} calls · {amount(gs["cost"])}') + gap_note,
                                "Separate", "sun"))
    for stamp, stats in d["transitions"]:
        out.insert(0, card(f"{stamp:%d %b %Y} · Transition day",
                           line("Outside paid plans", f'{stats["calls"]:,} calls · {amount(stats["cost"])}') +
                           note("Included in daily, calendar and lifetime totals. The exact expiry time is unknown."), "Separate", "sun"))
    return "".join(out)


def rhythm(by_day, today, today_excluded=None):
    # Fill calendar gaps so streaks and quiet days stay accurate even for sparse callers.
    by_day_full = {}
    for k, v in by_day.items():
        if k <= today.isoformat():
            by_day_full[date.fromisoformat(k)] = (v["cost"], v["calls"])
    all_days = []
    if by_day_full:
        cur_dt = min(by_day_full)
        end_dt = max(max(by_day_full), today if today_excluded is False else max(by_day_full))
        while cur_dt <= end_dt:
            c_val, n_val = by_day_full.get(cur_dt, (0.0, 0))
            all_days.append((cur_dt, c_val, n_val))
            cur_dt += timedelta(days=1)
    active_all = [r for r in all_days if r[2]]
    if not active_all:
        return ""
    if today_excluded is False:
        stats_days = all_days
    elif today_excluded is True and len(all_days) > 1 and all_days[-1][0] == today:
        stats_days = all_days[:-1]
    else:
        stats_days = all_days
    active_stats = [r for r in stats_days if r[2]]
    active_typical = active_stats if today_excluded is not None else [r for r in all_days if r[0] < today and r[2]]
    # Streaks across calendar days through today
    longest = cur = 0
    for _, _, n in all_days:
        if n:
            cur += 1
            longest = max(longest, cur)
        else:
            cur = 0
    # If today has 0 calls so far, keep yesterday's active streak alive
    streak = cur
    if not streak and all_days and all_days[-1][0] == today and not all_days[-1][2]:
        for _, _, n in reversed(all_days[:-1]):
            if n:
                streak += 1
            else:
                break
    body = figures(
        (f"{len(active_stats)}", "Active days"),
        (f"{len(stats_days) - len(active_stats)}", "Quiet days"),
        (f"{streak}d", "Current streak"),
        (f"{longest}d", "Longest streak"),
    )
    if active_typical:
        typ_lbl = "Typical active day (excl. today)" if (today_excluded is True and stats_days != all_days) else "Typical active day"
        body += line(typ_lbl, amount(median(x[1] for x in active_typical)))
    peak_row = max(active_all, key=lambda x: x[1])
    body += line("Most expensive day", f"{peak_row[0]:%d %b %Y} · {amount(peak_row[1])} · {peak_row[2]:,} calls")

    # GitHub-style weekday-aligned calendar (recent 3 months max so phone stays snappy)
    by_month = {}
    for row in all_days:
        by_month.setdefault((row[0].year, row[0].month), []).append(row)
    months = sorted(by_month.keys())[-3:]
    shown = [r for m in months for r in by_month[m]]
    peak = max((x[1] for x in shown), default=0.0)
    cal_html = '<div class="heat-dow"><span>M</span><span>T</span><span>W</span><span>T</span><span>F</span><span>S</span><span>S</span></div>'
    for ym in months:
        m_rows = by_month[ym]
        cal_html += f'<div class="heat-month">{m_rows[0][0]:%b %Y}</div><div class="heat">'
        # Pad empty cells before the first date's real weekday (Mon=0..Sun=6)
        cal_html += '<span class="heat-pad" aria-hidden="true"></span>' * m_rows[0][0].weekday()
        for dt, cost, n in m_rows:
            level = 0 if not n else 1 + round(3 * (cost / peak) ** 0.5) if peak else 1
            today_cls = " heat-today" if dt == today else ""
            cal_html += f'<span class="heat-{level}{today_cls}" title="{dt:%d %b %Y} · {amount(cost)} · {n:,} calls">{dt.day}</span>'
        cal_html += '</div>'
    legend = ('<div class="heat-legend"><span>Less</span>'
              '<i class="heat-0"></i><i class="heat-1"></i><i class="heat-2"></i><i class="heat-3"></i><i class="heat-4"></i>'
              '<span>More</span></div>')
    body += cal_html + legend
    return card("Activity calendar", body, "GitHub style", "mint")


def history_strips(series, today):
    rows = []
    for name, values in series.items():
        present = [v for v in values if v is not None]
        if len(present) < 2:
            continue
        peak = max(present) or 1
        columns = []
        for i, value in enumerate(values):
            stamp = today - timedelta(days=len(values)-1-i)
            description = f"{stamp:%d %b} · {metric(name, value)}"
            height = 2 if value is None else max(3, 33*value / peak)
            color = "line-strong" if value is None else "mint" if stamp == today else "blue"
            columns.append(f'<rect x="{i*20+1}" y="{35-height:.1f}" width="16" height="{height:.1f}" '
                           f'rx="1" fill="var(--{color})"><title>{escape(description)}</title></rect>')
        rows.append(line(name, f"{metric(name, min(present))} – {metric(name, max(present))}") +
                    '<svg viewBox="0 0 280 36" width="100%" role="img" aria-label="Daily medians">' +
                    "".join(columns) + "</svg>")
    if not rows:
        return ""
    return ('<h4>How has it changed?</h4>' +
            note(f'{today-timedelta(days=13):%d %b} – {today:%d %b} · Daily medians and range. Green is today. Grey marks missing days.') +
            '<div class="history-strips">' + "".join(rows) + '</div>')


def profiles(d, data):
    out = [note("Ranked by calls in active weekly quotas, then lifetime to fill gaps. Daily medians compare the same local time. Changes compares similar work across weeks.")]
    for i, (name, p) in enumerate(d["profiles"].items(), 1):
        info = data["profiles"][name]
        body = line("Active weekly calls", fmt(data["active"][name]) if data["active"][name] else "Lifetime selection") + line("Lifetime calls", fmt(info["n"]))
        before, now = p["samples"]
        if p["comparison"] and now:
            old, new = p["comparison"]
            if before:
                body += '<h4>Does it feel different today?</h4>'
                body += note(f'Yesterday → today · {before:,} → {now:,} calls by this time. Work can differ.')
                body += '<p class="take">' + escape(model_story(old, new)) + '</p>'
                for k, v in new.items():
                    if v is not None or old[k] is not None:
                        unit = "First token" if k == "Message time" else k
                        body += line(k, metric(unit, old[k]) + " → " + metric(unit, v))
            else:
                body += '<h4>Today so far</h4>'
                body += note(f'{now:,} calls today · no calls yesterday by this time.')
                for k, v in new.items():
                    if v is not None:
                        unit = "First token" if k == "Message time" else k
                        body += line(k, metric(unit, v))
            body += note("Message measures use linked, single-model requests. Other rows describe individual calls.")
        else:
            body += note("No timed calls today." if not now else "Daily comparison paused for incomplete history.")
            for key, value in info["values"].items():
                body += line("Typical " + key.lower(), metric(key, value))
        trends = history_strips(p["series"], d["today"])
        panels = [("Today", body)]
        if trends:
            panels.append(("Trends", trends))
        body = ""
        n = sum(p["mix"].values())
        body += f'<h4>What did it do? · {n:,} tool actions</h4>'
        if n:
            for (task, count), color in zip(p["mix"].items(), ("blue", "lav", "mint", "amber")):
                body += meter(task, f"{count:,} · {count/n:.1%}", count/n, color)
        else:
            body += note("No linked tool actions.")
        body += note("Lifetime share of this model’s recorded tool actions. Replies are counted separately.")
        panels.append(("Tools", body))
        body = ""
        pace = p["pace"]
        if pace:
            body += '<h4>Could I use it for everything?</h4>'
            high = max(pace["usual"], pace["burst"])
            verdict = ("Likely to hit a limit" if high >= 1 else "Little room to spare" if high >= .85
                       else "Ample room at your pace" if max(high, pace["heavy"]) < .6 else "Usual pace fits")
            body += '<p class="take">' + verdict + '</p>'
            body += line("Typical active day × 7", f'{pace["usual"]:.0%} of week')
            body += line("Heaviest day × 7", f'{pace["heavy"]:.0%} of week')
            body += line("Busiest 5-hour stretch", f'{pace["burst"]:.0%} of 5 hours')
            body += line("Estimated calls · 5h / week", f'{pace["short"]:,} / {pace["week"]:,}')
            body += note(f'Compared with historical reference limits at this model’s average price for all phone calls. Based on {pace["days"]} prior active days. The rolling peak tests your busiest 5-hour burst (including today).')
            panels.append(("Capacity", body))
        tabs = []
        for idx, (label, contents) in enumerate(panels):
            key = f"model-{i}-{idx}"
            checked = " checked" if not idx else ""
            tabs.append(f'<input class="sr-only" type="radio" name="model-{i}" id="{key}"{checked}>'
                        f'<label for="{key}">{label}</label><div class="model-pane">{contents}</div>')
        out.append(card(name, '<div class="model-tabs">' + "".join(tabs) + '</div>', f"#{i}", "lav"))
    return "".join(out)


def model_story(old, new):
    """Describe measured differences without attributing them to a provider change."""
    def delta(key):
        a, b = old.get(key), new.get(key)
        return b/a - 1 if a and b is not None else None

    facts = []
    for key, down, up in (
        ("Speed", "slower", "faster"),
        ("First token", "shorter", "longer"),
        ("Reasoning tokens", "fewer", "more"),
        ("Reply tokens", "shorter", "longer"),
        ("Thinking time", "shorter", "longer"),
        ("Input tokens", "smaller", "larger"),
        ("Calls / message", "fewer", "more"),
        ("Tools / message", "fewer", "more"),
    ):
        diff = delta(key)
        if diff is None or abs(diff) < .05 - 1e-10:
            continue
        phrase = f"{abs(diff):.1%} {up if diff > 0 else down}"
        text = {
            "Speed": f"Generation was {phrase}.",
            "First token": f"The wait for the first token was {phrase}.",
            "Reasoning tokens": f"Calls used {phrase} reasoning tokens.",
            "Reply tokens": f"Replies were {phrase}.",
            "Thinking time": f"Thinking time was {phrase}.",
            "Input tokens": f"Inputs were {phrase}.",
            "Calls / message": f"Messages took {phrase} calls.",
            "Tools / message": f"Messages involved {phrase} tool actions.",
        }
        facts.append(text[key])
    if old.get("Input reused") is not None and new.get("Input reused") is not None:
        points = new["Input reused"] - old["Input reused"]
        if abs(points) >= 5:
            facts.append(f"Input reuse moved {points:+.1f} percentage points.")
    story = facts[:3]
    elapsed = delta("Message time")
    if elapsed is not None:
        timing = ("stayed about the same" if abs(elapsed) < .05 else
                  f'{"rose" if elapsed > 0 else "fell"} {abs(elapsed):.1%}')
        story.append(f'Total time per linked message {timing} ({old["Message time"]:.1f}s → {new["Message time"]:.1f}s).')
    if not story:
        comparable = any(old.get(k) and new.get(k) is not None for k in old)
        return "No large change in the comparable measurements." if comparable else "No earlier comparison yet."
    return " ".join(story)


def cost_story(drivers):
    if not drivers:
        return ""
    parts = sorted(drivers["parts"], key=lambda p: -abs(p[1]))
    names = {"Call count": "The number of calls", "Model mix": "The mix of models",
             "Input size": "Input size", "Cache reuse": "Cache reuse",
             "Thinking": "Reasoning per call", "Replies": "Reply length"}
    sentences = [f'{names[key]} {"added" if value > 0 else "cut"} {amount(abs(value))}.'
                 for key, value in parts[:2] if abs(value) >= .005]
    return note(" ".join(sentences)) if sentences else ""


def cycle_changes(d):
    if not d["plan_count"]:
        return ""
    if d["plan_count"] == 1:
        return card("What changed between plans?", note("One plan recorded. The next plan will be compared over the same days since purchase."), "Plans")
    if not d["comparisons"]:
        return card("What changed between plans?", note("No overlapping days with reliable records yet."), "Plans")
    cards = []
    for change in d["comparisons"]:
        old, new = change["samples"]
        start_bit = f' from {change["start_from"]} on day 1' if change.get("start_from") else ""
        cutoff = " through " + change["until"] + " on each final day" if change["until"] else ""
        body = note(f'Days {change["first"]}–{change["last"]} since purchase{start_bit}{cutoff}.')
        for label, row in (("Earlier", old), ("Later", new)):
            body += line(label, f'{row["start"]:%d %b %Y} – {row["end"]:%d %b %Y}')
        a, b = old["stats"], new["stats"]
        body += line("Calls", f'{a["calls"]:,} → {b["calls"]:,}')
        if old["priced"] and new["priced"]:
            body += line("API value", f'{amount(a["cost"])} → {amount(b["cost"])}')
            if a["calls"] and b["calls"]:
                body += line("Average per call", f'{amount(a["cost"]/a["calls"])} → {amount(b["cost"]/b["calls"])}')
        else:
            body += note("Unknown model prices prevent a cost comparison.")
        if not change["ranked"]:
            body += note("No shared models in these periods.")
        else:
            body += note("Top shared models by later call count. Medians describe your actual workload in each plan.")
        for name in change["ranked"]:
            left, right = old["models"][name], new["models"][name]
            body += f'<h4>{escape(name)}</h4>'
            body += line("Calls", f'{left["calls"]:,} → {right["calls"]:,}')
            body += '<p class="take">' + escape(model_story(left["values"], right["values"])) + '</p>'
            for key, val in left["values"].items():
                after = right["values"][key]
                if val is not None and after is not None:
                    body += line(key, f'{metric(key, val)} → {metric(key, after)}')
            totals = [sum(row["mix"].values()) for row in (left, right)]
            if all(totals):
                body += note(f"Share of tool actions · {totals[0]:,} → {totals[1]:,} actions")
                for task in left["mix"]:
                    body += line(task, f'{left["mix"][task]/totals[0]:.1%} → {right["mix"][task]/totals[1]:.1%}')
        cards.append(card("What changed between plans?", body, "Matched dates", "lav"))
    return "".join(cards)

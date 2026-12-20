"""Question-led, offline report sections. Only aggregate values reach these renderers."""
from html import escape
from collections import Counter

import dashboard as ui
from observations import stamp, METRICS


def card(title, contents, badge="", tone="blue"):
    tag = f'<span class="pill pill-{tone}">{escape(badge)}</span>' if badge else ""
    return ('<div class="card insight"><div class="row-between">'
            f'<h3>{escape(title)}</h3>{tag}</div>{contents}</div>')


def note(text):
    return f'<p class="kpi-sub">{escape(text)}</p>'


def figure(value, label):
    return f'<div class="figure"><b>{escape(str(value))}</b><span>{escape(label)}</span></div>'


def figures(*pairs):
    return '<div class="figures">' + "".join(figure(*pair) for pair in pairs) + '</div>'


def line(label, value):
    return f'<div class="reading"><span>{escape(label)}</span><b>{escape(str(value))}</b></div>'


def fmt(value, pattern=",.0f", suffix=""):
    return "—" if value is None else format(value, pattern) + suffix


def amount(v):
    return "—" if v is None else f'${v:,.4f}' if 0 < v < .1 else f'${v:,.2f}'


def metric(name, v):
    if name == "API value":
        return amount(v)
    if name in ("First token", "Thinking time"):
        return fmt(v, ".2f", "s")
    if name == "Speed":
        return fmt(v, ",.1f", " tok/s")
    if name == "Input reused":
        return fmt(v, ".1f", "%")
    return fmt(v)


def bars(items, shares=False):
    if not items:
        return note("No recorded breakdown for this selection.")
    total = sum(items.values()) if shares else max(items.values())
    out = []
    for i, (name, count) in enumerate(Counter(items).most_common()):
        ratio = count / total if total else 0
        label = f"{ratio:.1%}" if shares else f"{count:,}"
        out.append(f'<div class="meter">{line(name, label)}<div class="stack-bar stack-sm">'
                   f'<div style="width:{ratio:.2%};background:{ui.SWATCHES[i % len(ui.SWATCHES)]}"></div></div></div>')
    return "".join(out)


def signed(key, value):
    if value is None:
        return "Too few matches"
    return f"{value:+.1f}" + (" points" if key == "Input reused" else "%")


def caution(data, limit=1):
    items = data.get("cautions") or []
    if not items:
        return ""
    if limit:
        items = items[:limit]
    blocks = []
    for name, key, delta in items:
        result = data["investigations"][name]["weekly"][key]
        reason = "The result depends on the sample or on which measurements were available."
        if delta:
            for kind, noun in (("chat", "chat"), ("day", "day")):
                tests = [t for t in result["checks"] if t[2] is not None and t[1] and kind in t[0]]
                if tests:
                    title, n, value = min(tests, key=lambda t: t[2] / delta)
                    if value / delta < .5:
                        sample = {"Earlier": "earlier", "Later": "later", "Both": "shared"}[title.split()[0]]
                        reason = (f"Removing the busiest {noun} in the {sample} sample ({n:,} calls) changes the result "
                                  f"from {signed(key, delta)} to {signed(key, value)}.")
                        break
            else:
                cov = result.get("coverage")
                if cov and abs(cov[1] - cov[0]) >= .15:
                    reason = (f"Measurement coverage shifted from {cov[0]:.0%} to {cov[1]:.0%}, "
                              "so the two samples are not directly comparable.")
        blocks.append('<div class="signal-note sensitive"><b>' + escape(f"{name} · {key}") + '</b>'
                      + note(reason + " We can’t tell whether the model changed.") + '</div>')
    return "".join(blocks)


def study_card(study):
    if not study:
        return ""
    a, b = study["pair"]
    text = f'<h4>After a switch from set {a} to set {b}</h4>'
    text += note(f'This switch appeared in {study["chats"]} chats. We checked the first switch in each chat. '
                 f'First sightings ranged from {study["dates"][0]} to {study["dates"][1]}. '
                 f'In {study["upgrades"]} of those chats, a CLI version change was recorded between calls.')
    if not study["results"]:
        return text + note("We need readings on both sides in at least three chats.")
    text += note("Typical change across chats, comparing up to five calls on each side. Tasks may change too.")
    for key, r in study["results"].items():
        change = metric(key, abs(r["delta"]))
        if key == "Input reused":
            change = change.replace("%", " points")
        sign = "+" if r["delta"] > 0 else "−" if r["delta"] < 0 else ""
        text += line(key, sign + change)
        parts = [f'{r["n"]} chats · {r["up"]} up · {r["down"]} down']
        for field, label in (("persisted", "still moved the same way during calls 6–10"),
                             ("reversed", "moved closer to the starting value when the old set returned")):
            count, total = r[field]
            if total:
                parts.append(f"{count}/{total} {label}")
        text += note(" · ".join(parts))
    return text


def room_left(data, forecast):
    rows = []
    for pool in (forecast or {}).get("pools", []):
        sample = data.get("messages", {}).get((pool["pool"], None))
        if not sample or None in (pool["rem_5h_usd"], pool["rem_wk_usd"]):
            continue
        n, typical = sample
        left = min(pool["rem_5h_usd"], pool["rem_wk_usd"])
        limit = "5-hour" if pool["rem_5h_usd"] <= pool["rem_wk_usd"] else "Weekly"
        rows.append(line(pool["name"], f'About {int(left/typical):,} typical messages')
                    + note(f"{limit} allowance is tighter at {amount(left)} left. "
                           f"Based on {n:,} linked messages at {amount(typical)} each."))
    if not rows:
        return ""
    return card("How much more can I do right now?", "".join(rows)
                + note("Uses the smaller remaining allowance and median API value per message. "
                       "Long tasks, helper work and cloud activity can use more."), "Estimate", "mint")


def highlights(data, stats):
    if not data or not stats["calls"]:
        return ""
    a = data["activity"]["day"]
    if a["interactions"]:
        text = (f'Of {a["messages"]:,} messages today, {a["interactions"]:,} linked to {a["linked"]:,} model calls '
                f'and {a["linked_tools"]:,} tool actions on this device.')
    elif not a["steps"]:
        text = "No dated activity steps recorded since 12 AM."
    else:
        text = f'{a["messages"]:,} messages recorded today. No direct links to model calls yet.'
    more = ""
    if data["alerts"]:
        name, label, delta = data["alerts"][0]
        result = data["investigations"].get(name, {}).get("weekly", {}).get(label)
        if result:
            change = f'{metric(label, result["old"])} → {metric(label, result["new"])}'
            detail = (f'{change} per comparable call at the same point in two weekly quotas. '
                      'See Changes for the sample and limitations.')
        else:
            detail = "See Changes for the repeated allowance checks."
        more = (f'<div class="signal-note"><b>{escape(name)} · {escape(label)} {escape(delta)}</b>'
                + note(detail) + "</div>")
    elif data.get("cautions"):
        more = caution(data, limit=1)
    elif data["active"]:
        top, n = data["active"].most_common(1)[0]
        more = line("Most used in active weekly quotas", f"{top} · {n:,} calls")
    return card("What stands out?", f'<p class="lead">{escape(text)}</p>{more}', "On this device", "mint")


def headroom(data):
    if not data:
        return ""
    rows = []
    for pool, kind, n, near, peak in data["pressure"]:
        rows.append(line(pool + " · " + kind, f"{near} of {n} near limit · peak {peak:.0%}"))
    if not rows:
        return ""
    return card("How often did I get close?", "".join(rows) +
                note("Near means at least 85% of the reference at public API prices. Counts cover completed, recorded cycles with local activity. "
                     "Missing resets, gaps in local history and cloud work can change the picture."), "Estimated", "sun")


def workload_changes(data):
    rows = []
    for pool, pair in data.get("workload", {}).items():
        a, b = pair
        if not a["calls"] or not b["calls"]:
            continue
        body = line("API value", f'{amount(a["value"])} → {amount(b["value"])}')
        for key, name in (("messages", "Your messages"), ("calls", "Model calls"), ("tools", "Tool actions"),
                          ("inputs", "Typical input size"), ("reasoning", "Typical reasoning tokens"),
                          ("retries", "Retries"), ("errors", "Step errors")):
            body += line(name, f'{fmt(a[key])} → {fmt(b[key])}')
        body += line("Typical reuse", f'{metric("Input reused", a["reused"])} → {metric("Input reused", b["reused"])}')
        body += line("Most used model", a["model"][0][0] + " → " + b["model"][0][0])
        if a["interactions"] and b["interactions"]:
            old, new = [x["linked"]/x["interactions"] for x in pair]
            body += line("Calls per linked message", f'{old:.1f} → {new:.1f}')
        if a["value"] and b["value"]:
            calls = b["calls"]/a["calls"]
            avg = b["value"]/a["value"]/calls
            body = note(f"Call count changed {calls-1:+.1%}. Average API value per call changed {avg-1:+.1%}. "
                        "Check whether your task mix shifted before attributing differences to the service.") + body
        rows.append(card(f"What else changed for {pool}?", body, "Same weekly point", "mint"))
    return "".join(rows)


def statement(stats, paid, fx, plan, observations):
    a = observations.get("activity", {}).get("lifetime")
    total_paid = observations.get("total_paid")
    bill = f"₹{paid:,.0f}" if paid and paid > 0 else f"${plan:g}"
    source = "Your payment" if paid and paid > 0 else "Plan reference"
    body = figures((bill, source + " per bill"), (amount(stats["cost"]), "Lifetime API value"))
    if paid and paid > 0:
        body += line("Plan reference", f"${plan:g} per bill")
    if (paid or total_paid) and fx > 0:
        body += line(f"At ₹{fx:g} per dollar", f'₹{stats["cost"]*fx:,.0f} lifetime')
    body += note("The CLI does not give billing dates. Lifetime covers all retained calls and may span several bills. "
                 "API value estimates what these calls would cost at public prices. Your actual savings are unknown.")
    if total_paid and fx > 0:
        body += line("Total paid for this history", f"₹{total_paid:,.2f}")
        body += line("Estimated API value per ₹1 paid", f'₹{stats["cost"]*fx/total_paid:,.2f}')
    else:
        body += note("Value per rupee is unknown without the total you paid over the same history.")
    if stats["total"] and stats["cost"]:
        body += (f'<div class="signal-note">Reasoning and replies account for <b>{stats["out"]/stats["total"]:.1%}</b> '
                 f'of tokens and <b>{(stats["cost_thinking"]+stats["cost_visible"])/stats["cost"]:.1%}</b> of API value.</div>')
    if a and a["interactions"]:
        body += line("Typical linked message", amount(a["median_cost"]))
    return card("What did my payment cover?", body, "Estimated", "sun")


def activity_panel(a):
    if not a:
        return ""
    if not a["steps"]:
        return note("No recorded steps in this period." if not a["calls"] else
                    "Call totals are available, but there are no linked step records in this period.")
    body = figures((f'{a["messages"]:,}', "Your messages"), (f'{a["responses"]:,}', "AI response steps"),
                   (f'{a["tools"]:,}', "Tool actions"), (f'{a["helpers"]:,}', "Helper chats"))
    if a["interactions"]:
        body += ('<h4>Behind your messages</h4><div class="flow">'
                 + figure(f'{a["interactions"]:,}', "Linked messages")
                 + figure(f'{a["linked"]:,}', "Model calls")
                 + figure(f'{a["linked_tools"]:,}', "Tool actions") + '</div>')
        body += note("Only main chats with one message per execution count here. Each action must fall in this period.")
        body += line("Linked API value", amount(a["linked_cost"]))
        body += line("Other work, including helpers", f'{a["calls"]-a["linked"]:,} calls · {amount(a["unlinked_cost"])}')
        body += '<h4>Typical linked message</h4>'
        body += figures((amount(a["median_cost"]), "API value"), (fmt(a["median_calls"], "g"), "Model calls"),
                        (fmt(a["median_tools"], "g"), "Tool actions"), (fmt(a["duration"], ".1f", "s"), "Observed span"))
        body += line("Tokens used", fmt(a["median_tokens"])) + line("Reasoning tokens", fmt(a["median_thinking"]))
        body += note(f'Medians. Span runs from the message to the last recorded completion in this selection '
                     f'({a["durations"]:,} measured). A boundary can cut an interaction short.')
        body += line("No linked tools", f'{a["tool_free"]:,} messages')
        body += line("Most calls for one message", a["max_calls"]) + line("Highest message value", amount(a["max_cost"]))
    else:
        body += note("No single-message links with recorded calls in this selection.")
    body += '<h4>What the tools did</h4>' + bars(a["categories"])
    body += note("Counts include attempts and cleared steps. Names of files, commands and search text stay private.")
    body += line("Reasoning tokens", fmt(a["thinking"])) + line("Reply tokens", fmt(a["replies"]))
    body += line("Checkpoints", a["checkpoints"]) + line("Recorded retries", a["retries"] if a["retries_sample"] else "—")
    body += line("Steps with errors", a["errors"]) + line("Cancelled or interrupted", a["interruptions"])
    if a["affected"]:
        body += line("Calls with retries or in interrupted runs", f'{a["affected"]:,} · {amount(a["affected_cost"])}')
        body += note("This counts the full value of those calls. The records cannot isolate the cost of retrying or show how much work was wasted.")
    return '<div class="activity-panel">' + body + '</div>'


def work_detail(data):
    if not data:
        return ""
    a = data["activity"]["lifetime"]
    states = {3: "Done", 4: "Invalid", 5: "Cleared", 6: "Cancelled", 7: "Error", 12: "Interrupted"}
    rows = "".join(line(states.get(state, "Other or unknown"), n) for state, n in a["statuses"].most_common())
    timing = figures((fmt(data["queue"], ".2f", "s"), "Created to start"),
                     (fmt(data["duration"], ".2f", "s"), "Start to finish"))
    timing += note(f'Median times for tools. {data["timed_tools"]:,} of {a["tools"]:,} have valid start and finish times. '
                   "Tools can overlap, so adding their durations would overstate your wait.")
    detail = card("Where did the time go?", timing + rows, "Lifetime", "lav")
    h = data["helpers"]
    if h["rows"]:
        body = "".join(line(name, f"{n} chats · {calls:,} calls · {amount(cost)}") for name, n, calls, cost in h["rows"])
        if h["parents"]:
            body += line("Typical chat including helpers", amount(h["typical"])) + line("Highest combined value", amount(h["maximum"]))
            body += note(f'Across {h["parents"]:,} main chats with directly linked helper chats. Helpers already count toward totals.')
        detail += card("What did I delegate?", body, "Lifetime")
    return detail


def profiles(data, by_model, stats, recent, fit):
    if not data or not data["profiles"]:
        return ""
    totals = dict(by_model)
    cards = []
    metric_labels = {
        "Speed": "Median speed",
        "First token": "Median start wait",
        "Thinking time": "Median thinking time",
        "Reasoning tokens": "Median reasoning",
        "Input reused": "Median cache / call",
        "API value": "Median cost / call",
    }
    for name, p in data["profiles"].items():
        n = data["active"][name]
        intro = line("Weekly calls so far", f"{n:,}" if n else "Lifetime selection")
        intro += line("Lifetime", f'{p["n"]:,} calls · {p["chats"]:,} chats')
        for key in METRICS:
            intro += line(f'{metric_labels[key]} · {p["coverage"][key]:,} calls', metric(key, p["values"][key]))
        intro += line(f'Per linked message · {p["messages"]:,}', amount(p["per_message"]))
        intro += line("Tool actions", fmt(p["tools"])) + line("Step errors / retries", f'{p["errors"]} / {p["retries"]}')
        if p["breaks"][1] is not None:
            intro += line(f'Reuse after breaks · {p["breaks"][0]:,}', metric("Input reused", p["breaks"][1]))
        if p["busy"][1] is not None:
            intro += line(f'Tool-heavy calls · {p["busy"][0]:,}', amount(p["busy"][1]))
        nameplate = ui._render_model_card(name, totals[name], stats["cost"], max(1e-9, max(m["cost"] for _, m in by_model)),
                                           recent, (fit or {}).get("by_name", {}).get(name))
        tiers = ""
        for label, tier in p["tiers"].items():
            v = tier["values"]
            tiers += line(label + " input", f'{tier["n"]:,} calls')
            tiers += note(" · ".join(metric(k, v[k]) for k in ("API value", "Speed", "First token", "Input reused"))
                          + f' · {fmt(v["Reasoning tokens"])} reasoning tokens')
        cards.append('<div class="profile">' + nameplate + '<h4>Typical call (median)</h4>' + intro
                     + '<h4>As input grows</h4>' + tiers + '</div>')
    intro = note("Ranked by calls in active weekly quotas. Lifetime fills empty places. The summary box shows overall totals "
                 "and averages; the lines below show the middle (median) call so one huge turn doesn’t skew them. "
                 "Per message covers only that model’s linked work. A dash means unavailable.")
    intro += note("Breaks are gaps of five minutes or longer. Tool-heavy calls belong to runs with at least five tool actions. "
                  "Their value is the typical price per call.")
    intro += note("Solo estimates show the share of each quota if one model handled its pool’s calls so far at its usual price.")
    return card("Which models do I use most?", intro + '<div class="profiles">' + "".join(cards) + '</div>', "Top 3", "lav")


def context(data):
    if not data:
        return ""
    p = data["coverage"]
    body = note(f'{p["splits"]:,} of {p["n"]:,} calls reported a complete context breakdown. '
                'These are shares of estimated context across those calls. They can differ from billed tokens.')
    body += bars(p["context"], shares=True)
    if p["priced_splits"]:
        body += line("Outside messages", f'{p["support"]:,} tokens')
        body += note(f'At fresh input prices this amount would cost {amount(p["proxy"])} across '
                     f'{p["priced_splits"]:,} priced samples. We cannot tell how much was reused or billed. '
                     'This illustration adds nothing to your total.')
    for name, r in data["profiles"].items():
        if r["splits"]:
            fraction = r["context"]["Messages"] / sum(r["context"].values())
            body += line(name, f'{1-fraction:.1%} outside messages · {r["splits"]:,} samples')
    body += line("Token limit truncations", p["compressed"])
    return card("What takes up space besides my chat?", body, "Lifetime", "sun")


def comparison(rows, labels=("Earlier", "Now"), empty_note=None):
    if not rows:
        return note(empty_note or "Too few comparable calls across separate chats to measure a difference.")
    result = []
    for key in METRICS:
        if key not in rows:
            continue
        r = rows[key]
        old, new = r["old"], r["new"]
        delta = f"{new-old:+.1f} pts" if key == "Input reused" else f"{new/old-1:+.1%}" if old else "—"
        scale = max(old, new, .00001)
        bars = (f'<svg viewBox="0 0 220 16" width="100%" aria-hidden="true">'
                f'<rect y="1" width="{220*old/scale:.2f}" height="5" rx="2" fill="var(--lav)"/>'
                f'<rect y="9" width="{220*new/scale:.2f}" height="6" rx="2" fill="var(--blue)"/></svg>')
        qualification = ""
        badge_cls = "delta-steady" if r.get("steady") else ("delta-sensitive" if r.get("fragile") else "")
        if r.get("fragile"):
            qualification = '<span class="tag tag-sun">Depends on sample</span>'
        elif r.get("steady"):
            qualification = '<span class="tag">Steady</span>'
        if "coverage" in r and abs(r["coverage"][0]-r["coverage"][1]) >= .15:
            qualification += note("Measurement coverage changed from {:.0%} to {:.0%}.".format(*r["coverage"]))
        cls_attr = f' class="{badge_cls}"' if badge_cls else ""
        result.append('<div class="delta">'
                      f'<div class="reading"><span>{escape(key)}</span><b{cls_attr}>{escape(delta)}</b></div>'
                      + qualification
                      + f'<strong>{metric(key, old)} → {metric(key, new)}</strong>'
                      + bars
                      + note(f'{r["calls"][0]:,} → {r["calls"][1]:,} calls · {r["chats"][0]} → {r["chats"][1]} chats · '
                             f'{r["days"][0]} → {r["days"][1]} days · {r["agreeing"]}/{r["groups"]} groups moved this way')
                      + '</div>')
    first_lbl, second_lbl = labels
    return (f'<div class="legend"><span><span class="dot" style="background:var(--lav)"></span>{escape(first_lbl)}</span>'
            f'<span><span class="dot" style="background:var(--blue)"></span>{escape(second_lbl)}</span></div>'
            '<div class="deltas">' + "".join(result) + '</div>')


def changes(data):
    if not data:
        return ""
    intro = note("We compare the same model at the same point in two weekly quotas. "
                 "We group similar calls and check what happens when we leave out busy chats and days.")
    intro += note("Task difficulty and network conditions can still differ. These numbers cannot measure answer quality.")
    intro += caution(data, limit=None)
    if not data["history_ok"]:
        intro += note("The local scan was incomplete. Comparisons are paused.")
    elif data["alerts"]:
        intro += "".join(line(n, k + " " + d) for n, k, d in data["alerts"])
    else:
        intro += note("No repeated shift met the reporting rules. Some comparisons may have too few observations.")
    output = card("Does the same model feel different?", intro, "Matched work", "lav")
    experiments, versions = [], []
    ver_labels = (f'CLI {data["versions"][-2][0]}', f'CLI {data["versions"][-1][0]}') if len(data.get("versions", ())) >= 2 else ("Earlier", "Later")
    for name, info in data["investigations"].items():
        if "dates" in info:
            start, stop, current = info["dates"]
            a, b = info["counts"]
            detail = note(f'{start} to {stop} · {a:,} calls. From {current} through refresh · {b:,} calls.')
            switches = info["switches"]
            detail += line("Experiment switches within chats", f"{switches[0]} → {switches[1]}")
            empty_msg = (
                "No calls in the earlier cycle yet — comparison starts once two cycles have calls."
                if a == 0 else None
            )
            detail += comparison(info["weekly"], ("Earlier", "Now"), empty_note=empty_msg)
        else:
            detail = note("Waiting for a weekly reset and an earlier recorded cycle with enough local history.")
        output += card(name, detail, "Earlier → now")
        text = line(name, f'{len(info["sets"])} sets · {sum(info["changes"].values())} switches')
        if "pair" in info:
            i, j = info["pair"]
            text += note(f'Two most observed sets, ordered by first appearance. Set {i} → set {j}.')
            text += comparison(info["experiment"], (f"Set {i}", f"Set {j}"))
        experiments.append(text + study_card(info.get("study")))
        if "version" in info:
            a, b = info["version_counts"]
            versions.append(line(name, f'{a:,} → {b:,} calls') + comparison(info["version"], ver_labels))
    output += workload_changes(data)
    output += card("Did experiment assignments change?",
                   note(f'{data["sets"]:,} different sets of experiment IDs across {data["experiments"]:,} calls. '
                        "Switches count changes within one chat and model variant. Sets can overlap in time. "
                        "Their purpose is unknown. Different sets do not establish different model versions.")
                   + "".join(experiments), "Lifetime", "sun")
    if len(data["versions"]) >= 2 and data["history_ok"]:
        a, b = data["versions"][-2:]
        text = note("We only know CLI versions at refresh. These spans use first and last sightings, so exact upgrade time and version per call remain unknown.")
        text += "".join(line("CLI " + v, f"{stamp(start)} – {stamp(end)}") for v, start, end in (a, b))
        for (v, _, _), sample in zip((a, b), data["version_samples"]):
            text += note(f'CLI {v} · {sample["n"]:,} calls across {len(sample["models"])} models · retries {sample["retries"]:,} · '
                         f'{sample["errors"]:,} tool errors in {sample["tools"]:,} attempts · '
                         f'{sample["think"]:,} thinking times · {sample["coverage"]:,} context splits '
                         f'({fmt(sample["overhead"], ".1f", "%")} outside messages).')
        if len(data["version_samples"]) == 2:
            old, new = data["version_samples"]
            if old["n"] and new["n"]:
                for field, title in (("think", "Calls with thinking time"), ("coverage", "Calls with context breakdown")):
                    text += line(title, f'{old[field]/old["n"]:.1%} → {new[field]/new["n"]:.1%}')
            if old["tools"] and new["tools"]:
                text += line("Tool error rate", f'{old["errors"]/old["tools"]:.1%} → {new["errors"]/new["tools"]:.1%}')
            added = sorted(new["models"] - old["models"])
            if added:
                text += note("Only observed in the later sample · " + ", ".join(added))
        output += card("Around the last CLI update", text + "".join(versions), "Earlier → later")
    return output


def timeline(data, limit=None):
    if not data:
        return ""
    rows = sorted(set(data["timeline"]), reverse=True)[:limit]
    if not rows:
        return ""
    body = "".join(f'<div class="event"><small>{escape(ts)} · {escape(label)}</small>'
                   f'<div>{escape(text)}</div></div>' for ts, label, text in rows)
    return card("Recent changes" if limit else "All recorded changes", '<div class="events">' + body + '</div>', "Local time")


def evidence(data):
    if not data:
        return ""
    p = data["coverage"]
    body = note("Google supplies quota readings and resets. The CLI records calls and steps. "
                "Prices, inferred cycle starts, comparisons and forecasts are estimates. Missing fields stay unknown.")
    for label, count in [("Dated calls", data["timed"]), ("Experiment assignments", data["experiments"]),
                         ("Complete context splits", p["splits"]), *p["coverage"].items()]:
        body += line(label, f'{count:,} / {p["n"]:,}')
    body += note(f'{data["unassigned"]:,} steps lacked a clear quota pool. Only Day and Lifetime can include these steps.')
    body += '<h4>How calls are compared</h4>'
    body += note("Each group matches model variant, role, previous action, first / next nine / later responses, "
                 "first call or gap below / above five minutes, input bands at 50k, 100k and 200k, and reuse bands at 50% and 90%. "
                 "Speed also matches output sizes at 100, 500 and 2,000 tokens. Wait times match six-hour local time bands. Only dated responses without recorded failures qualify. Each group needs three readings per side.")
    body += note("We average group medians with equal weights across periods using each group’s smaller sample. "
                 "The smaller counts must add to at least ten, with two chats per side. Highlights need two days and three chats per side, "
                 "two groups and at least two thirds moving together, plus a 20% shift or five cache points. These are display rules.")
    body += '<h4>How executions ended</h4>' + bars(data["exits"])
    output = card("What could be measured?", body, "Lifetime")
    for name, info in data["investigations"].items():
        checks = ""
        for key, r in info.get("weekly", {}).items():
            checks += f"<h4>{escape(key)}</h4>"
            for title, n, v in r.get("checks", []):
                checks += line(title + (f" ({n:,} calls)" if n else ""), signed(key, v))
        if checks:
            output += card(name + " · Does the change hold up?",
                           note("We repeat the weekly comparison excluding the busiest chat or date from both periods, then try narrower input ranges and equal votes within groups. "
                                "We withhold highlights when a check loses enough data, reverses direction, shrinks by over half, or measurement coverage changes by 15 points.") + checks,
                           "Repeat checks", "sun")
        if not info["sets"]:
            continue
        rows = "".join(line(f"Set {i} · {n:,} calls", f"{first} – {last}")
                       for i, (first, last, n) in enumerate(info["sets"], 1))
        output += card(name, note("Experiment sets numbered by first observation for this model. Dates show first and last sightings.") + rows, "Assignments")
    return output + timeline(data)

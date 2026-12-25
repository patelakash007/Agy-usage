# AGENTS.md

Read this before working on `Agy-usage`.

## Context
- Built by a curious **non-coder on Android Termux** to get plain, direct, honest answers about real Antigravity CLI usage: quota pace, prompt caching, API-equivalent value, where spending goes, and whether limits or models changed.
- **How to work with the user:** Explain things plainly, directly, and simply (no jargon). Do **not** add over-cautious disclaimers, legalistic hedging, or unnecessary statistical guardrails the user didn't ask for. If something is ambiguous, **ask the user** rather than guessing or over-engineering.

## What the dashboard is for

Make a changing subscription understandable from the user's own records. On every manual refresh, help the user decide whether they can keep working, which model fits their pace, whether the plan is worth renewing, and whether something changed in the service or in their own usage.

### Design for a daily glance and a deeper look

- In ten seconds on a narrow phone, the user should see what matters today, which quota might run out first, when it resets, and what changed since the last comparable period.
- Lead with a question in the user's words, then a short answer, the numbers behind it, and a likely explanation when the evidence supports one. Keep detailed checks, raw logs, and sample counts in `history.csv`, `daily_history.csv`, `cap_history.csv`, `FINDINGS.md`, and `archive/` rather than cluttering the phone dashboard.
- Keep the layout steady. Use consistent labels, units and comparison periods. Avoid animation, sideways scrolling, repeated cards and raw logs. Use charts when they make a difference easier to see.
- Recompute answers from the available records. Never hardcode a story, a favourite model, or a conclusion from a sample report. Say “No meaningful change” when things are steady and “No earlier comparison yet” when history is missing.

### Questions to answer as the dashboard evolves

These are product goals. Check what the scanner actually measures before promising an answer.

1. **What did my plan buy me?** Compare API-equivalent usage with the amount paid for the same dates. Show the difference and value per rupee. Public prices let us estimate the user's benefit. Google's actual subsidy is unknown.
2. **How much can I still do?** Show live quota, reset times, pace, safe daily budget and estimated API value used and available for each pool. Compare normal and heavy days with each model's capacity in messages, calls and chats. Explain when a model would feel practically unlimited at this user's pace.
3. **Did my limits change?** Track both allowances and their ratio. A stable ratio can hide a change to both. Look for repeated changes in quota consumed for comparable work. Separate price revisions, resets, meter lag, incomplete scans and off-device activity.
4. **Why does this model feel slower today?** Compare time to first token, generation speed, total elapsed time, reasoning tokens, reply length, context size, cache reuse, calls and tools per message. Separate waiting for a response from the time spent completing the whole task.
5. **Where did my tokens and money go?** Show today and lifetime totals alongside quota periods. Split fresh input (cache misses), cached input, reasoning and visible output. Show each share of tokens and cost without counting any token twice. Include messages, conversations, calls, tools and helper agents.
6. **How well is caching working?** Show hit rates, changes over time, and compare recent caching against the user's own overall cache average (never against a 0%-cache baseline). Compare reuse after different breaks and model switches. Describe observed reuse by time gap without claiming to know Google's exact cache lifetime (TTL).
7. **Am I using Antigravity more?** Show typical, busiest, most expensive, quietest active and unused days. Explain changes in API value through amount of work, cost per call, model mix and caching. Compare today with the same time on earlier days where possible.
8. **How do my top three models work?** State how they rank. Compare speed, thinking, concision, cost, calls per message and helper use over time. For each model, show the share of its own tool actions spent reading files, running terminal commands, editing or writing, and doing other work. Show reply output separately. Only attribute actions that can be linked to that model.

### How to explain change

Compare like with like. Use the same model, similar work and equal elapsed time where possible. Show the old value, new value, dates and size of the change. Check whether longer chats or different tasks explain the shift. CLI updates and experiment changes can help date a shift but cannot prove its cause.

Keep monthly value tied to the subscription period. Show the dates actually covered and flag partial records. Separate measured usage from any estimate of potential plan value or utilisation. Never invent a live monthly quota or add overlapping 5-hour and weekly allowances together.

## What shouldn't change
- **Manual-only & lightweight:** Built for a phone running Termux — no background processes, no cron jobs, no heavy tools/frameworks, pure Python standard library, zero JavaScript, and offline HTML.
- **Private & fair:** Measure models with public API list prices (no hardcoded favorites or hidden multipliers). Never store prompts, replies, tool arguments, execution IDs, raw experiment IDs, or conversation text in reports or archives, and keep personal payment amounts out of `publish` (`agy-watch publish` rejects `--paid-inr` and `--total-paid-inr`).
- **Safe data & solid math:** Keep private `plans.csv`, `history.csv`, `daily_history.csv`, `cap_history.csv`, `archive/`, and personal notes in `FINDINGS.md` intact. Handle resets, Cloud Agents/other devices, and one-off glitches cleanly without corrupting history.
- **Keep tests passing:** Run `python3 -B -m unittest -v` before committing or pushing.

## Current setup (can change when asked)
- **Public dashboard:** `index.html` is the single live GitHub Pages dashboard, updated directly by `agy-watch publish` alongside sanitized `examples/` CSVs and `examples/FINDINGS.md`. Local `report.html` stays gitignored for private receipts.
- **Dashboard:** Mobile-first **Color Sketchbook × Neobrutalism** HTML (`check_usage.py:render_html`, `dashboard.py`, `report_views.py`, `answers.py`, `style.css`, `mascot.svg`) with 6 clean tabs (**Home**, **Quota**, **Value**, **Usage**, **Models**, **Changes**), a GitHub-style activity calendar, pure-CSS light/dark toggle, inline SVG charts, zero JavaScript, zero HTML tables, and zero collapsible `<details>` clutter (no `Advanced` or `All` HTML views).
- **Insights & tone:** Keep forecasts, safe daily budgets, spending breakdowns, caching estimates, model profiles, and change tracking direct, readable, and useful on a phone — don't bury answers under excessive caveats.
- **Dashboard basics:** Keep 5-hour and weekly warnings independent, start local days at 12 AM, base 5-hour/weekly windows on reported resets, track same-reset-time bonus refills and baseline buff/nerf checks (`--baseline`), keep local token estimates separate from live remaining quota, keep monthly plan estimates separate from live meters, and check narrow-phone layouts in both themes across the 6 tabs when editing UI.
- **Commands & speed:** `agy-watch` (`status`, `refresh`, `publish`, `open`). Refresh uses an incremental per-DB scan cache (`archive/scan_cache.json`, bypass with `--no-cache`) and fetches live quota in parallel. Local runtime CSVs/HTML stay gitignored; use `agy-watch refresh --no-log` when previewing UI tweaks locally, and only run `agy-watch publish` (which commits only `index.html` and `examples/` and pushes to GitHub Pages) when asked.
- **CLI & models:** Pricing lives in `MODEL_PRICES` (`check_usage.py`); unknown models flag cleanly without crashing. If asked to live-check caps, a single tiny `"OK"` prompt per model sequentially is enough (`agy usage --json` has float precision).

When the user asks to change the UI, simplify features, add visuals, or adapt to Antigravity CLI updates, do it cleanly while keeping the rules above intact.

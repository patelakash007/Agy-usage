# AGENTS.md

Read this before working on `Agy-usage`.

## Context
- Built by a curious **non-coder on Android Termux** to understand real Antigravity CLI usage: tokens, prompt caching, 5-hour & weekly quota, and API-equivalent value.
- **How to work with the user:** Explain things plainly, directly, and simply (avoid technical jargon). If a requirement is genuinely ambiguous, **ask the user** rather than guessing or over-engineering.

## What shouldn't change
- **Manual-only & lightweight:** Built for a phone running Termux — no background processes, no cron jobs, no heavy tools/frameworks, pure Python standard library, zero JavaScript, and offline HTML.
- **Honest & neutral:** Measure with public API list prices (don't hardcode hidden multipliers or favorite models). Never store chat prompts, replies, or conversation text.
- **Safe data & calm math:** Keep `history.csv`, `daily_history.csv`, `cap_history.csv`, `archive/`, and personal notes in `FINDINGS.md` intact. Keep Cloud Agent, reset, and repeated-shift quota logic calm and accurate.
- **Keep tests passing:** Run `python3 -B -m unittest -v` before committing or pushing.

## Current setup (can change when asked)
- **Dashboard:** Mobile-first **Color Sketchbook × Neobrutalism** decision-focused HTML (`check_usage.py:render_html`, `dashboard.py`, `report_views.py`, `style.css`, `mascot.svg`) with 5 core tabs (**Overview**, **Value**, **Activity**, **Models**, **Changes**) plus a separate **Advanced** diagnostics view, `All` view, pure-CSS light/dark theme toggle, crisp inline SVG charts, zero JavaScript, zero HTML tables, and zero collapsible `<details>` clutter.
- **Insights:** Keep all forecasts, safe daily budgets, spending-spike alerts, model-switching trade-offs, and limit stability/confidence assessments dynamic, evidence-based, model-neutral, and honest about observations vs. estimates (never invent conclusions when evidence is insufficient).
- **Evidence:** Keep message attribution limited to single-input executions and show other work separately. Focus on the three most used models in active weekly quotas. Show comparison samples and limitations without confidence scores. Never infer a deliberate model change from experiment IDs. Keep tool arguments, execution IDs and raw experiment IDs out of reports and archives.
- **Caching:** Compare current measured reuse with one evidence-based estimate of what better caching by Google could save. Never show a list of arbitrary hit-rate targets.
- **Dashboard checks:** Keep the five-hour and weekly warnings independent. Day starts at 12 AM local time. Use each pool’s reported reset to estimate its active 5-hour and weekly quota starts. Keep local estimates separate from live remaining quota. Compare only matching elapsed portions of observed cycles. Leave Monthly out. Weekly cost contributions should add up before rounding. Keep the period selector, model filter and detailed research views usable on phones. When checking layouts in Chromium, include a narrow phone, both themes and the All view.
- **Commands:** `agy-watch` (`status`, `refresh`, `publish`, `open`). Local runtime CSVs/HTML stay gitignored; use `agy-watch refresh --no-log` when previewing UI tweaks locally so you don't pollute saved history, and only run `agy-watch publish` (which commits only `examples/` and pushes to update GitHub Pages) when asked.
- **CLI & models:** Pricing lives in `MODEL_PRICES` (`check_usage.py`); unknown models flag calmly without crashing. If asked to live-check caps, a single tiny `"OK"` prompt per model sequentially is enough (`agy usage --json` has float precision).

When the user asks to change the UI, add visuals, or adapt to Antigravity CLI updates, do it cleanly while keeping the rules above intact.

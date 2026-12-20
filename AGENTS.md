# AGENTS.md

Read this before working on `Agy-usage`.

## Context
- Built by a curious **non-coder on Android Termux** to get plain, direct, honest answers about real Antigravity CLI usage: quota pace, prompt caching, API-equivalent value, where spending goes, and whether limits or models changed.
- **How to work with the user:** Explain things plainly, directly, and simply (no jargon). Do **not** add over-cautious disclaimers, legalistic hedging, or unnecessary statistical guardrails the user didn't ask for. If something is ambiguous, **ask the user** rather than guessing or over-engineering.

## What shouldn't change
- **Manual-only & lightweight:** Built for a phone running Termux — no background processes, no cron jobs, no heavy tools/frameworks, pure Python standard library, zero JavaScript, and offline HTML.
- **Private & fair:** Measure models with public API list prices (no hardcoded favorites or hidden multipliers). Never store prompts, replies, tool arguments, execution IDs, raw experiment IDs, or conversation text in reports or archives, and keep personal payment amounts out of `publish` (`agy-watch publish` rejects `--paid-inr` and `--total-paid-inr`).
- **Safe data & solid math:** Keep `history.csv`, `daily_history.csv`, `cap_history.csv`, `archive/`, and personal notes in `FINDINGS.md` intact. Handle resets, Cloud Agents/other devices, and one-off glitches cleanly without corrupting history.
- **Keep tests passing:** Run `python3 -B -m unittest -v` before committing or pushing.

## Current setup (can change when asked)
- **Dashboard:** Mobile-first **Color Sketchbook × Neobrutalism** HTML (`check_usage.py:render_html`, `dashboard.py`, `report_views.py`, `style.css`, `mascot.svg`) with 5 core tabs (**Overview**, **Value**, **Activity**, **Models**, **Changes**) plus **Advanced** and **All** views, pure-CSS light/dark toggle, inline SVG charts, zero JavaScript, zero HTML tables, and zero collapsible `<details>` clutter.
- **Insights & tone:** Keep forecasts, safe daily budgets, spending breakdowns, caching estimates, model profiles, and change tracking direct, readable, and useful on a phone — don't bury answers under excessive caveats.
- **Dashboard basics:** Keep 5-hour and weekly warnings independent, start local days at 12 AM, base 5-hour/weekly windows on reported resets, keep local token estimates separate from live remaining quota, leave Monthly out, and check narrow-phone layouts in both themes and the `All` view when editing UI.
- **Commands:** `agy-watch` (`status`, `refresh`, `publish`, `open`). Local runtime CSVs/HTML stay gitignored; use `agy-watch refresh --no-log` when previewing UI tweaks locally, and only run `agy-watch publish` (which commits only `examples/` and pushes to GitHub Pages) when asked.
- **CLI & models:** Pricing lives in `MODEL_PRICES` (`check_usage.py`); unknown models flag cleanly without crashing. If asked to live-check caps, a single tiny `"OK"` prompt per model sequentially is enough (`agy usage --json` has float precision).

When the user asks to change the UI, simplify features, add visuals, or adapt to Antigravity CLI updates, do it cleanly while keeping the rules above intact.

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
- **Dashboard:** Mobile-first Precision Telemetry HTML (`check_usage.py:render_html`, `dashboard.py`, `style.css`, `mascot.svg`) with an above-the-fold 4-tile KPI strip, live quota prioritized first, crisp inline SVG charts, single-row scrollable pure-CSS tabs + `All` view, automatic light + OLED dark mode + pure-CSS theme toggle (zero JavaScript), and flat `<details>` (no nesting).
- **Commands:** `agy-watch` (`status`, `refresh`, `publish`, `open`). Local runtime CSVs/HTML stay gitignored; use `agy-watch refresh --no-log` when previewing UI tweaks locally so you don't pollute saved history, and only run `agy-watch publish` (which commits only `examples/` and pushes to update GitHub Pages) when asked.
- **CLI & models:** Pricing lives in `MODEL_PRICES` (`check_usage.py`); unknown models flag calmly without crashing. If asked to live-check caps, a single tiny `"OK"` prompt per model sequentially is enough (`agy usage --json` has float precision).

When the user asks to change the UI, add visuals, or adapt to Antigravity CLI updates, do it cleanly while keeping the rules above intact.

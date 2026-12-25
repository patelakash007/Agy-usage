# AGENTS.md

Read this first before working on `Agy-usage`.

## Who & What This Repo Is For
- **Personal project, not production software.** Built by a curious **non-coder on Android Termux** to see real, honest Antigravity CLI (`agy`) usage without clutter or over-engineering.
- **Exact target setup:** Built **only** for **Android Termux**, **Antigravity CLI (`agy`)**, and viewing the dashboard in **Android Chrome via GitHub Pages** (`index.html`). Don't build for desktop platforms, enterprise edge cases, or extra viewers the user doesn't use.
- **Talk like a human:** Explain things in simple, plain, direct words — no coding jargon, no over-cautious disclaimers, and no unnecessary hedging. If something is unclear, ask the user.

## Dashboard Taste (What the User Loves)
- **Visuals over sentences:** The user loves **cards, comparisons, stats, insights, patterns, graphs, charts, visualizations, and personal usage breakdowns**. Whenever something can be shown as a card, chart, or visual comparison instead of an English sentence or paragraph, use the visual.
- **One live phone dashboard:** The user only opens the dashboard on **GitHub Pages (`index.html`) in Android Chrome**. Design for a quick glance on a narrow phone screen (light & dark mode, clean scannable cards). Local `report.html` is just for gitignored private receipts.
- **Keep raw stuff under the hood:** Detailed logs, raw data, and deep checks stay in `history.csv`, `daily_history.csv`, `cap_history.csv`, `FINDINGS.md`, and `archive/` — not cluttering the dashboard.

## How to Build Here
- **Lightweight for native Termux:** Stick to **Python standard library**, use parallel work and caching (`archive/scan_cache.json`) so refreshes stay light and snappy on a phone, and keep it manual-only (no background services or cron jobs).
- **Real numbers & fair math:** Always compute stats from the user's actual records using public API list prices (`MODEL_PRICES` in `check_usage.py`) with no hardcoded favorites. Flag unknown models cleanly instead of guessing or crashing.
- **Useful comparisons:** Compare prompt caching against the user's **own overall cache average** (never a 0%-cache baseline). Keep live remaining quota separate from local token estimates, and handle resets, same-reset-time bonus refills, baseline buff/nerf checks (`--baseline`), and Cloud Agents cleanly.
- **Live cap probes:** If asked to test live caps, a single tiny `"OK"` prompt per model sequentially is enough (`agy usage --json` has float precision).

## Hard Safety Rules (Non-Negotiable)
- **Privacy first:** Never store or publish prompts, replies, tool arguments, execution IDs, raw experiment IDs, or conversation text. Keep personal payment amounts (`plans.csv`, `--paid-inr`, `--total-paid-inr`) and personal notes in `FINDINGS.md` strictly private and out of `publish`.
- **Protect local records:** Never delete or corrupt gitignored private data (`plans.csv`, `history.csv`, `daily_history.csv`, `cap_history.csv`, `archive/`, `FINDINGS.md`).
- **Safe publishing:** Use `agy-watch refresh --no-log` for local checks. Only run `agy-watch publish` (updates `index.html` + `examples/` and pushes to GitHub Pages) when the user asks.
- **Keep tests green:** Run `python3 -B -m unittest -v` before committing or pushing.

## Quick Repo Map
- `agy-watch` — CLI wrapper (`status`, `refresh`, `publish`, `open`).
- `check_usage.py` — Local SQLite scanner (cached in `archive/scan_cache.json`), parallel live quota fetch (`agy usage --json`), `MODEL_PRICES`, and report builder.
- `records.py`, `insights.py`, `daily.py`, `observations.py` — History storage, resets/bonus refills, baseline buff/nerf checks, forecasts, cache & model analytics.
- `answers.py`, `report_views.py`, `dashboard.py`, `style.css`, `mascot.svg` — Cards, charts, activity calendar, and HTML layout.
- `index.html` + `examples/` — The single live GitHub Pages dashboard and sanitized public samples.

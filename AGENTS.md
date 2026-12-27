# AGENTS.md

Read this first before making any change to `Agy-usage`.

## Context & Audience
- Personal project for a **non-coder on Android Termux (`android-arm64`)**.
- The user’s entire workflow is **two things**: run `agy-publish`, then open the **GitHub Pages** dashboard (`index.html`) in Android Chrome.
- Keep replies **plain, short, and human** — avoid unnecessary jargon.

## Architecture (`v1.0.0`, Native Blood)
- **`agy-publish`** — the only user-facing command (symlinked to `~/.local/bin/agy-publish`). Runs `blood/agy_usage <root> <stage_dir>`, atomically moves the 5 allowlisted public files (`index.html`, `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`), commits on `main`, and pushes to GitHub Pages.
- **`blood/`** — 5 focused modules + `package.blood`:
  1. `csv.blood` (`.Early`) — single RFC-4180 CSV scanner, typed table parsers (`parse_daily_table`, `parse_history_table`, `parse_cap_table`), exact integer/USD parsers, UTF-8 & display formatters.
  2. `privacy.blood` (`.Early`) — explicit per-file CSV column allowlists (`42 / 15 / 8`), zero-clone single-pass matcher for all 16 blocked payment terms, and fail-closed `sanitize_public_*_strict` helpers.
  3. `analyze.blood` (`.Early`) — all exact integer math over parsed row vectors (`HistorySummary`, `DailySummary`, `CapSummary`, `DailyInsights`, `PeriodBridge`, `ResetSummary`, `ChartWindows`, `validate_plans_csv`).
  4. `dashboard.blood` — zero-JS **Sketchbook × Neobrutalism** mobile HTML renderer (`render_mobile_dashboard_full` + `render_daily_bar_chart_from_rows`) with 6 CSS radio tabs (`All`, `Home`, `Quota`, `Daily`, `Trend`, `Models`), pure-CSS `◐ Theme` toggle, and all 7 cards wired.
  5. `main.blood` — live `agy usage --json` probe (graceful offline fallback), metadata-only transcript count, deduplicated `history.csv` append, `FINDINGS.md` quick-status update, staged export, and unit tests.
- **Intentionally excluded:** no offline `report.html`, no `blood/wasm/`, no JavaScript, no extra CLI subcommands or flags.

## Rules (Non-Negotiable)
- **Exact fixed-point integer math** (USD scaled by `10000`, cache hit % scaled by `10`), half-up rounding — no floats.
- **Single CSV reader:** add new columns or parsing fixes in `blood/csv.blood`; do not duplicate CSV loops.
- **Ownership & lint:** mark small value-only structs `@derive(Copy)` (≤ 64 bytes); keep `blood lint` at **`ok: 0 lint findings`**.
- **Privacy & safety:** never read or publish prompts, replies, IDs, payment amounts (`plans.csv`), or `FINDINGS.md` content below `<!-- end quick status -->`. Never commit `blood/agy_usage` or gitignored personal files.
- **Keep `index.html` zero-JS** and mobile-friendly (`360px`–`390px`, light & dark mode).
- **Use `command -v clang`** instead of `which clang` on Termux.

## Verification Before Committing
```sh
export BLOOD_CC="$(command -v clang)"

cd blood
blood lint       # must print: ok: 0 lint findings
blood check      # must print: ok: check
blood test --engine vm
blood build --release --target android-arm64 -o agy_usage
cd ..

./scripts/check.sh   # must pass all checks
```

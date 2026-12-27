# AGENTS.md

Read this first before making any change to `Agy-usage`.

## Context & Audience
- Personal project for a **non-coder on Android Termux (`android-arm64`)**.
- The user’s entire workflow is **two things**: run `agy-publish`, then open the **GitHub Pages** dashboard (`index.html`) in Android Chrome.
- Keep replies **plain, short, and human** — avoid unnecessary jargon.

## Architecture (`v1.0.0`, 100% Native Blood)
- **`agy-publish`** — the only user-facing command (symlinked to `~/.local/bin/agy-publish`). Runs `blood/agy_usage <root> <stage_dir>`, atomically moves the 5 allowlisted public files (`index.html`, `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`), commits on `main`, and pushes to GitHub Pages.
- **`blood/`** — 5 focused modules + `package.blood` (compiled with `blood-android-arm64`):
  1. `csv.blood` (`.Early`) — single RFC-4180 CSV scanner, typed table parsers (`parse_daily_table`, `parse_history_table`, `parse_cap_table`), exact integer/USD parsers, UTF-8 & display formatters.
  2. `privacy.blood` (`.Early`) — explicit per-file CSV column allowlists (`42 / 15 / 8`), zero-clone single-pass matcher for all 16 blocked payment terms, fail-closed `sanitize_public_*_strict` helpers, `has_quick_status_marker`.
  3. `analyze.blood` (`.Early`) — all math over parsed row vectors (`HistorySummary`, `DailySummary`, `CapSummary`, `DailyInsights`, `PeriodBridge`, `ResetSummary`, `ChartWindows`, `validate_plans_csv`).
  4. `dashboard.blood` — pure static HTML mobile light/dark renderer (`render_mobile_dashboard_full` + `render_daily_bar_chart_from_rows` using `view_zero_bar`). All 7 cards must stay wired.
  5. `main.blood` — live `agy usage --json` probe (with graceful offline fallback), metadata-only transcript counter, deduplicated `history.csv` append, `FINDINGS.md` quick-status regeneration, staged export, and unit tests.
- **Intentionally excluded:** no offline `report.html`, no `blood/wasm/`, no extra CLI subcommands or flags, no duplicate `pages.yml` or `release.yml` workflows.

## Rules (Non-Negotiable)
- **Exact fixed-point integer math** (USD scaled by `10000`, cache hit % scaled by `10`), half-up rounding — no floats.
- **Single CSV reader:** add new columns or parsing fixes in `blood/csv.blood`; do not duplicate byte-by-byte CSV loops.
- **Ownership & lint:** mark small value-only structs `@derive(Copy)` (≤ 64 bytes); keep `blood lint` at **`ok: 0 lint findings`**.
- **Privacy & safety:** never read or publish prompts, replies, IDs, payment amounts (`plans.csv`), or `FINDINGS.md` content below `<!-- end quick status -->`. Never commit compiled binaries (`blood/agy_usage`, `*.o`, `.blood/`) or gitignored personal files.
- **Keep `index.html` zero-JS** and mobile-friendly (`360px`–`390px`, light & dark mode).

## Verification Before Committing
```sh
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

cd blood
blood-android-arm64 lint       # must print: ok: 0 lint findings
blood-android-arm64 check      # must print: ok: check
blood-android-arm64 test --engine vm
blood-android-arm64 build --release --target android-arm64 -o agy_usage
cd ..

./scripts/check.sh             # must pass all checks
```

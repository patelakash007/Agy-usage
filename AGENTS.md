# AGENTS.md

Read this first before making any change to `Agy-usage`.

## Context & Audience
- Personal project for a **non-coder on Android Termux (`android-arm64`)**.
- The user’s entire workflow is **two things**: run `agy-publish`, then open the **GitHub Pages** dashboard (`index.html`) in Android Chrome.
- Keep replies **plain, short, and human** — avoid unnecessary jargon.

## Architecture (`v1.0.0`, Native Blood)
- **`agy-publish`** — the only user-facing command (symlinked to `~/.local/bin/agy-publish`). Runs `blood/agy_usage <root> <stage_dir>`, atomically moves the 5 allowlisted public files (`index.html`, `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`), commits on `main`, and pushes to GitHub Pages.
- **`blood/`** — 7 focused modules + `package.blood`:
  1. `csv.blood` (`.Early`) — single RFC-4180 CSV scanner, typed table parsers (`parse_daily_table`, `parse_history_table`, `parse_cap_table`), exact integer/USD parsers, UTF-8 & display formatters.
  2. `privacy.blood` (`.Early`) — explicit per-file CSV column allowlists (`42 / 15 / 8`), zero-clone single-pass matcher for all 16 blocked payment terms, and fail-closed `sanitize_public_*_strict` helpers.
  3. `scanner.blood` (`.Early`) — read-only metadata scanner over `~/.gemini/antigravity-cli/conversations/*.db` via `sqlite3 :memory:`, pure Native Blood protobuf decoder for `steps.metadata` (`step_type` 14, 15, 23, 132), verified model-enum catalog, and exact integer micro-USD pricing. Never reads prompts, replies, tool arguments, or exports raw IDs.
  4. `analyze.blood` (`.Early`) — exact integer summaries over parsed CSV tables (`HistorySummary`, `DailySummary`, `CapSummary`, `DailyInsights`, `PeriodBridge`, `ResetSummary`, `ChartWindows`, `validate_plans_csv`).
  5. `insights.blood` (`.Early`) — deep analytics over scanned calls + CSV history: `daily_history.csv` merge, unbiased per-model & effort stats, single-model task costs, meter-aligned weekly comparisons, workload-adjusted behavior change detection, IST on-peak vs. off-peak latency/speed, 28-day heatmap, tool reliability, and practical subscription capacity.
  6. `dashboard.blood` — zero-JS **Daybreak Insights** visual mobile HTML renderer (`render_insights_dashboard`) with 5 bottom nav tabs (`Overview`, `Pace`, `Models`, `Rhythm`, `Signals`, plus `All` and light/dark toggle), inline SVG charts (weekly journey from Day 1, cache before/after, model mix donut, pace gauge, 2D speed-vs-cost map, 24h rhythm wave, 7-day pulse, Mon–Sun heatmap), plain-English takeaways, and raw tables tucked inside `<details>` expanders. No current remaining-quota balance is shown.
  7. `main.blood` — scans local DBs, probes live `agy usage --json` (graceful offline fallback), updates `daily_history.csv` + deduplicated `history.csv` + `FINDINGS.md` quick status, renders `index.html`, and writes strictly sanitized files to `<stage_dir>`.
- **Intentionally excluded:** no offline `report.html`, no `blood/wasm/`, no JavaScript, no remaining-quota balance UI, no extra CLI subcommands or flags.

## Rules (Non-Negotiable)
- **Exact fixed-point integer math** (USD scaled by `10000` / micro-USD `1000000`, cache hit % scaled by `10`), half-up rounding — no floats.
- **Single CSV reader:** add new columns or parsing fixes in `blood/csv.blood`; do not duplicate CSV loops.
- **Ownership & lint:** mark small value-only structs `@derive(Copy)` (≤ 64 bytes); keep `blood lint` at **`ok: 0 lint findings`**.
- **Privacy & safety:** never read or publish prompts, replies, tool arguments, raw IDs, payment amounts (`plans.csv`), or `FINDINGS.md` content below `<!-- end quick status -->`. Never commit `blood/agy_usage` or gitignored personal files.
- **Keep `index.html` zero-JS**, mobile-friendly (`360px`–`390px`, light & dark mode), and free of current remaining-quota displays.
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

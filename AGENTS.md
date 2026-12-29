# AGENTS.md

Read this first before making any change to `Agy-usage`.

## Context & Audience
- Personal project for a **non-coder on Android Termux (`android-arm64`)**.
- The user’s entire workflow is **two things**: run `agy-publish`, then open the **GitHub Pages** dashboard (`index.html`) in Android Chrome.
- Keep replies **plain, short, and human** — avoid unnecessary jargon.

## Architecture (`v1.0.0`, Native Blood)
- **`agy-publish`** — the only user-facing publish command (symlinked to `~/.local/bin/agy-publish`). Runs `blood/agy_usage <root> <stage_dir>`, atomically moves the 5 allowlisted public files (`index.html`, `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`), commits on `main`, and pushes to GitHub Pages.
- **`agy-launch.sh`** — optional shell wrapper sourced by `~/.bashrc` that shows a private terminal startup card (and runs an atomic local-only snapshot via `AGY_MODE=snap` when `history.csv` is older than 5 minutes) whenever launching interactive `agy`, `agy --hub`, `agy --remote-control`, or `agy --hub --remote-control`. Never modifies `~/.local/bin/agy` or pushes to GitHub.
- **`blood/`** — 10 folders + `package.blood`:
  1. `core/` (`.Early`) — shared formatters (`format.blood`), exact integer math (`math.blood`), and local time/day helpers (`time.blood`).
  2. `csv/` (`.Early`) — `reader.blood` (single RFC-4180 CSV scanner, exact integer/USD parsers) and `tables.blood` (typed table parsers).
  3. `privacy/` (`.Early`) — `blocked_terms.blood` (16 blocked payment terms), `allowlist.blood` (42 / 15 / 8 column allowlists), `sanitize_csv.blood`, and `sanitize_findings.blood` (fail-closed sanitizers).
  4. `scan/` (`.Early`) — `types.blood`, `protobuf.blood`, `steps.blood`, `sqlite.blood`, and `models.blood` (read-only Agy DB metadata scanner, protobuf decoder, verified model catalog with variant labels + reasoning effort, exact micro-USD pricing).
  5. `live/` (`.Early`) — `probe.blood` (`agy usage --json` probe), `json.blood` (hand-written JSON helpers), and `quota.blood` (`LiveQuota` / `QuotaSnapshot`).
  6. `analyze/` (`.Early`) — `types.blood`, `summaries.blood`, `trends.blood`, and `chart_windows.blood` (exact integer summaries over parsed CSV tables).
  7. `insights/` (`.Early`) — `types.blood`, `slices.blood`, `models.blood`, `meter.blood`, `behavior.blood`, `rhythm.blood`, `capacity.blood`, `tools.blood`, `weeks.blood`, `tasks.blood`, `coverage.blood`, and `bundle.blood` (deep analytics over scanned calls + CSV history; `capacity.blood` carries 5h/weekly/monthly value and utilization, and `behavior.blood` carries prompt-size and task-time changes).
  8. `store/` (`.Early`) — `daily.blood`, `history.blood`, `caps.blood`, `findings.blood`, and `plans.blood` (CSV merge, dedup history, cap-history limit checks, FINDINGS quick status, plans validation).
  9. `dashboard/` — `html.blood` (shared view helpers), `shell.blood` (CSS + shell), `page.blood` (entry renderer), `charts/` (`bubble_map.blood`, `trends.blood`, `shapes.blood`), and `tabs/` (`overview.blood`, `quota.blood`, `models.blood`, `rhythm.blood`, `signals.blood`, `unlimited.blood`). Zero-JS **Pencil / Neobrutalist** mobile HTML with 6 bottom nav tabs (`Overview`, `Quota`, `Models`, `Rhythm`, `Signals`, `Unlimited`, plus light/dark toggle), inline SVG charts, plain-English takeaways, and expandable details. Lists are capped at top 5; the model picker offers all observed variants. Model names always carry reasoning effort. The Practically Unlimited verdict uses 11 average criteria behind the scenes; low-usage variants show "Not enough data". No current remaining-quota balance is shown.
  10. `app/` — `io.blood` (scan/IO helpers) and `main.blood` (the single entry point: scan local DBs, probe live quota, update CSVs + FINDINGS, render `index.html`, write sanitized files to `<stage_dir>`).
- **Intentionally excluded:** no offline `report.html`, no `blood/wasm/`, no JavaScript, no remaining-quota balance UI, no extra CLI subcommands or flags.

### Where to edit
| You want to… | Edit |
|---|---|
| Add a new Agy model or price | `blood/scan/models.blood` |
| Change how a number, dollar amount or percentage looks | `blood/core/format.blood` |
| Fix a time-of-day, IST or week-boundary bug | `blood/core/time.blood` |
| Change one dashboard tab | `blood/dashboard/tabs/<tab>.blood` |
| Change a chart | `blood/dashboard/charts/` |
| Change colours or light/dark mode | `blood/dashboard/shell.blood` |
| Change what may be published | `blood/privacy/` only |
| Change task / session / coverage insights | `blood/insights/tasks.blood`, `blood/insights/coverage.blood` |
| Change the Unlimited tab / what-if | `blood/dashboard/tabs/unlimited.blood` |

## Rules (Non-Negotiable)
- **Exact fixed-point integer math** (USD scaled by `10000` / micro-USD `1000000`, cache hit % scaled by `10`), half-up rounding — no floats.
- **Model variants:** always show the reasoning effort (e.g. `Gemini 4 Neon (High)`), never the bare base model.
- **Single CSV reader:** add new columns or parsing fixes in `blood/csv/reader.blood`; do not duplicate CSV loops.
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
./scripts/golden.sh "$HOME/.cache/agy-usage/agy_usage.base" "$PWD/blood/agy_usage"   # optional: byte-identical check
```

# Agy-usage — Blood Engine (`v1.0.0`)

Pure native Android/Termux **Blood** implementation of `Agy-usage`.  
Runs directly on Android's `/system/bin/linker64` — **no `PRoot`, no `grun`, no glibc, zero external dependencies**.

---

## Module Architecture (12 Code Modules + `package.blood`)

```text
package.blood        Multi-batch manifest (v1.0.0)
pricing.blood        MODEL_PRICES (35 entries + exact slug override), cost & cache savings
stats.blood          Prompt bands, cache hit %, non-mutating median & percentile
plans.blood          Private plans.csv validator (ISO month/day bounds, never prints paid_inr)
insights.blood       Overall cache avg, pool split (half-up rounded), per-day/per-call averages
views.blood          HTML escaping, cards, figures, bars, light/dark mobile dashboard
charts.blood         Scaled 14-day API value bar chart
history_table.blood  Compact per-day terminal table (clean 1-decimal cache hit %)
live.blood           Live `agy usage --json` subprocess probe (`std.sys.argv_command`)
bridge.blood         Recent 7d vs prior 7d cost/token/cache comparison
resets.blood         Bonus refill detector & average Gemini 5h/weekly caps
scan.blood           Metadata-only transcript count via `std.sys.Fs.list` (zero shell)
main.blood           CSV analyzers (history, daily, caps), CLI dispatcher, 12 unit tests
```

Batch load order in `package.blood`:
`pricing` → `stats` → `plans` → `insights` → `views` → `live` → `history_table` → `charts` → `bridge` → `resets` → `scan` → `main`

---

## Design Conventions

- **Exact fixed-point integer math:**
  - USD amounts are scaled by `10,000` (`$1.00 = 10000`, `$0.0001 = 1`), with half-up rounding on the 5th decimal digit and carry handling.
  - Percentages are scaled by `10` (`93.4% = 934`) or rounded half-up whole percents (`(x * 100 + total / 2) / total`).
  - Prices in `pricing.blood` are stored in `$0.001` per 1M tokens (`$3.00/1M = 3000`).
- **CSV safety:** Quote-aware RFC 4180 field scanning; trailing-newline safe (final row always flushed).
- **Privacy:** `plans` reports only validation status, cycle count, transition count, and invalid row count — never `paid_inr`.
- **Lint cleanliness:** `blood lint` runs with **`ok: 0 lint findings`** (0 errors, 0 warnings, 0 advice; `CardArgs` & `FigPair` structs avoid swappable string args).

---

## CLI Reference

| Command | Description |
|---|---|
| `agy_usage all [dir]` | Compact one-screen summary of all records |
| `agy_usage summary [dir]` | `history.csv` stats including `avg`, `p50`, `p95`, `min`, `max` |
| `agy_usage daily [dir]` | `daily_history.csv` totals and cache savings |
| `agy_usage days [dir] [N]` | Last `N` days table (default `10`) with clean `hit%` |
| `agy_usage caps [dir]` | `cap_history.csv` window counts and pool spend |
| `agy_usage insights [dir]` | Personal overall cache hit avg, pool split, per-day/per-call averages |
| `agy_usage plans [dir]` | Validate private `plans.csv` (never prints payment amounts) |
| `agy_usage bridge [dir]` | Recent 7d vs prior 7d calls, tokens, API USD & cache hit % |
| `agy_usage resets [dir]` | Detect bonus refills and average Gemini 5h/weekly caps |
| `agy_usage scan [dir]` | Count local `antigravity-cli/conversations` files (metadata only) |
| `agy_usage price <model> <fresh> <cache> <out>` | Calculate exact API cost, cache savings, band & hit % |
| `agy_usage live` | Run `agy usage --json` via `std.sys.Process` |
| `agy_usage html [dir]` | Print standalone mobile HTML dashboard to stdout |
| `agy_usage dashboard [dir] <out.html>` | Write standalone mobile HTML dashboard to a file |

---

## Build, Lint & Test (Pure Native Termux)

```sh
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

blood-android-arm64 lint
blood-android-arm64 check
blood-android-arm64 test --engine vm
blood-android-arm64 build --release --target android-arm64 -o agy_usage
```

### Termux-Specific Flags
- **`--target android-arm64`** — required on `build` so Blood links for Android Bionic instead of Linux glibc.
- **`BLOOD_CC="$(which clang)"`** — points Blood at Termux's `clang`.
- **`BLOOD_STD_STORE=...`** — points Blood at the `std-store/` sealed by that exact compiler binary.
- **`--engine vm`** — runs unit tests inside Blood's built-in VM runner.

### Remaining Python Layer
Root-level Python scripts (`check_usage.py`, `records.py`, `observations.py`, `insights.py`, `answers.py`, `dashboard.py`, `daily.py`, `report_views.py`, `agy-watch`) remain intact for SQLite transcript scanning and GitHub Pages publishing (`agy-watch publish`).

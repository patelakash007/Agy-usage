# Agy-usage — Blood Engine (`v1.0.0`)

Native Android/Termux **Blood** implementation of `Agy-usage`.  
Runs directly on Android's `/system/bin/linker64` with zero external dependencies.

---

## Module Architecture (14 Code Modules + `package.blood` + `wasm/`)

```text
package.blood        Multi-batch manifest (v1.0.0)
pricing.blood        Public API list prices, cost & cache savings, UTF-8 helpers
stats.blood          Prompt bands, cache hit %, non-mutating median & percentile
plans.blood          Private plans.csv validator (ISO month/day bounds, never prints paid_inr)
insights.blood       Overall cache avg, pool split (half-up rounded), per-day/per-call averages
views.blood          UTF-8-safe HTML escaping, cards, figures, bars, light/dark mobile dashboard
charts.blood         Scaled 14-day API value HTML bar chart
history_table.blood  Compact per-day terminal table (clean 1-decimal cache hit %)
live.blood           Live `agy usage --json` subprocess probe (`std.sys.argv_command`)
bridge.blood         Recent 7d vs prior 7d cost/token/cache comparison
resets.blood         Bonus refill detector & average Gemini 5h/weekly caps
scan.blood           Metadata-only transcript count via `std.sys.Fs.list` (zero shell)
status.blood         Extracts quick status from FINDINGS.md up to `<!-- end quick status -->`
public_export.blood  Privacy-safe CSV & FINDINGS.md sanitizers for GitHub Pages (`examples/`)
main.blood           CSV analyzers (history, daily, caps), CLI dispatcher, 16 unit tests
wasm/                Native `wasm32-unknown` build (`agy_usage.wasm`, `index.html`, `main.blood`)
```

Batch load order in `package.blood`:
`pricing` → `stats` → `plans` → `insights` → `views` → `live` → `history_table` → `charts` → `bridge` → `resets` → `scan` → `status` → `public_export` → `main`

---

## Design Conventions

- **Exact fixed-point integer math:**
  - USD amounts are scaled by `10,000` (`$1.00 = 10000`, `$0.0001 = 1`), with half-up rounding on the 5th decimal digit and carry handling.
  - Percentages are scaled by `10` (`93.4% = 934`) or rounded half-up whole percents (`(x * 100 + total / 2) / total`).
  - Prices in `pricing.blood` are stored in `$0.001` per 1M tokens (`$3.00/1M = 3000`).
- **CSV safety:** Quote-aware RFC 4180 field scanning; trailing-newline safe (final row always flushed).
- **Privacy:** `plans` reports only validation status, cycle count, transition count, and invalid row count — never `paid_inr`. `public_export.blood` and `status.blood` fail closed when `<!-- end quick status -->` is missing and strip lines matching `paid_inr`, `paid-inr`, `paid inr`, `inr/usd`, `inr per usd`, `usd_per_inr`, `usd-per-inr`, `usd/inr`, `usd per inr`, `total_paid`, `total paid`, `paid_usd`, `paid-usd`, `rupee`, `rs.`, and `₹`.
- **Lint cleanliness:** `blood lint` runs with **`ok: 0 lint findings`** (0 errors, 0 warnings, 0 advice; `CardArgs` & `FigPair` structs avoid swappable string args).

---

## CLI Reference

| Command | Description |
|---|---|
| `agy_usage all [dir]` | Compact one-screen summary of all records |
| `agy_usage status [dir]` | Show quick status from `FINDINGS.md` |
| `agy_usage refresh [dir]` | Refresh scan, summary, bridge, resets, caps, plans & `report.html` |
| `agy_usage publish-export [dir]` | Export safe public `index.html` and sanitized `examples/` |
| `agy_usage summary [dir]` | `history.csv` stats including `avg`, `p50`, `p95`, `min`, `max` |
| `agy_usage daily [dir]` | `daily_history.csv` totals and cache savings |
| `agy_usage days [dir] [N]` | Last `N` days table (default `10`) with clean `hit%` |
| `agy_usage caps [dir]` | `cap_history.csv` window counts and pool spend |
| `agy_usage insights [dir]` | Personal overall cache hit avg, pool split, per-day/per-call averages |
| `agy_usage plans [dir]` | Validate private `plans.csv` (never prints payment amounts) |
| `agy_usage bridge [dir]` | Recent 7d vs prior 7d calls, tokens, API USD & cache hit % |
| `agy_usage resets [dir]` | Detect bonus refills and average Gemini 5h/weekly caps |
| `agy_usage scan` | Count `*.pb` and `*.db` files in `$HOME/.gemini/antigravity-cli/conversations` (metadata only) |
| `agy_usage price <model> <fresh> <cache> <out>` | Calculate exact API cost, cache savings, band & hit % |
| `agy_usage live` | Run `agy usage --json` via `std.sys.argv_command` |
| `agy_usage html [dir]` | Print standalone mobile HTML dashboard to stdout |
| `agy_usage dashboard [dir] <out.html>` | Write standalone mobile HTML dashboard to a file |
| `agy_usage open [dir]` | Open `report.html` via `termux-open` |
| `agy_usage public-findings [dir]` | Print sanitized public quick status to stdout |

---

## Build, Lint & Test

```sh
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

blood-android-arm64 lint
blood-android-arm64 check
blood-android-arm64 test --engine vm
blood-android-arm64 build --release --target android-arm64 -o agy_usage
```

### Build WebAssembly (`wasm/agy_usage.wasm`)

```sh
cd wasm
export BLOOD_WASM_LD="$(which wasm-ld)"
blood-android-arm64 build --target wasm32-unknown --emit cdylib -o agy_usage.wasm
```

*Note:* Blood `0.0.23` currently emits runtime exports (`memory`, `blood_alloc`, `blood_free`) for `wasm32-unknown --emit cdylib`; `wasm/index.html` checks WASM readiness and renders display stats in JS from `examples/daily_history.csv`.

### Build Flags on Termux
- **`--target android-arm64`** — links directly for Android Bionic.
- **`BLOOD_CC="$(which clang)"`** — points Blood at Termux's `clang`.
- **`BLOOD_STD_STORE=...`** — points Blood at the `std-store/` sealed by that compiler binary.
- **`BLOOD_WASM_LD="$(which wasm-ld)"`** — required only when rebuilding `wasm/agy_usage.wasm`.
- **`--engine vm`** — runs unit tests inside Blood's built-in VM runner.

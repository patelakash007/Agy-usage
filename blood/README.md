# Agy-usage — Pure Native Blood Port (`v0.4.0`)

Standalone, pure native Android/Termux **Blood** implementation of `Agy-usage`'s core analytics, pricing, validation, live quota probe, and mobile HTML dashboard.

## Modules (7 files, 0 lint warnings, 8/8 tests passing)
- `package.blood` — multi-batch Blood package manifest (`v0.4.0`)
- `pricing.blood` — full `MODEL_PRICES` table (35 entries + exact slug override), fixed-point `calc_cost_x10000`, `calc_cache_saved_x10000`, `pool_label`
- `stats.blood` — prompt bands (`Under 50k` .. `200k+`), `cache_hit_pct_x10`, `median_u64`, `percentile_u64`
- `plans.blood` — private `plans.csv` validator (ISO month/day bounds, transition flags; never prints `paid_inr`)
- `insights.blood` — personal overall cache hit average, pool split, per-day/per-call averages
- `views.blood` — HTML escaping, cards, bars, figures, and responsive light/dark mobile dashboard
- `live.blood` — live `agy usage --json` probe via `std.sys.Process`
- `main.blood` — quote-aware, trailing-newline-safe CSV parsers (`history.csv`, `daily_history.csv`, `cap_history.csv`), full CLI, and 8 unit tests

## CLI Commands
```sh
./blood/agy_usage all .                  # full compact summary
./blood/agy_usage summary .              # history.csv (+ p50 / p95)
./blood/agy_usage daily .                # daily_history.csv totals
./blood/agy_usage caps .                 # cap_history.csv pools
./blood/agy_usage insights .             # cache avg, pool split, averages
./blood/agy_usage plans .                # validate plans.csv (amounts private)
./blood/agy_usage price "Gemini 4 Neon" 1000000 1000000 1000000
./blood/agy_usage live                   # live `agy usage --json`
./blood/agy_usage html .                 # print mobile dashboard HTML
./blood/agy_usage dashboard . out.html   # write mobile dashboard HTML
```

## Build & Test (Pure Native Termux)
```sh
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

blood-android-arm64 lint
blood-android-arm64 check
blood-android-arm64 test --engine vm
blood-android-arm64 build --release --target android-arm64 -o agy_usage
```

## Remaining Legacy Python
Existing Python files (`check_usage.py`, `records.py`, `observations.py`, `insights.py`, `answers.py`, `dashboard.py`, `daily.py`, `report_views.py`, `agy-watch`) are kept intact on `blood-rewrite` for SQLite transcript scanning and the existing `agy-watch` workflow.

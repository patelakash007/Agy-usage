# Agy-usage — Blood Rewrite (`blood-rewrite` branch)

Pure native Android/Termux **Blood** port of `Agy-usage`'s core CSV analytics and HTML view helpers.

## What's Ported Here (Working Today)
- Exact fixed-point USD (`parse_usd_x10000_bytes`, `fmt_usd_x10000`) & comma formatting
- Quote-aware RFC 4180 parsers for:
  - `history.csv` (`summary`)
  - `daily_history.csv` (`daily`)
  - `cap_history.csv` (`caps`)
- HTML escaping & dashboard view primitives from `report_views.py` (`html`)
- `MemFs`-isolated unit tests (never touches real local records)

## Still in Python (Existing Files Kept Intact)
- Live `agy` SQLite transcript scanning (`check_usage.py`)
- Deep observations/insights & full interactive `index.html` (`insights.py`, `observations.py`, `answers.py`, `records.py`, `dashboard.py`)
- `agy-watch` wrapper

## Build, Test & Run (Pure Native Termux)
```sh
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

blood-android-arm64 check
blood-android-arm64 test --engine vm
blood-android-arm64 build --release --target android-arm64 -o agy_usage
./agy_usage summary ..
./agy_usage daily ..
./agy_usage caps ..
./agy_usage html ..
```

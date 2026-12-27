# AGENTS.md

Read this first before working on `Agy-usage`.

## Who & What This Repo Is For
- **Personal project** for a **non-coder on Android Termux (`android-arm64`)**.
- **Simple workflow:** One command (`agy-publish`) does everything under the hood and publishes `index.html` to **GitHub Pages** (viewed in Android Chrome, light & dark mode).
- **Talk like a human:** Plain, direct words — no unnecessary jargon or fluff.

## Architecture: Lean Native Blood (`v2.0.0`)
- **`blood/` is 5 focused files + `package.blood`:**
  - `csv.blood` — single RFC-4180 CSV reader + exact number/format helpers
  - `analyze.blood` — all analytics (summaries, insights, 7d bridge, refills, chart windows, plans validator)
  - `privacy.blood` — strict CSV column allowlists, zero-clone blocked-term matcher, `FINDINGS.md` marker check
  - `dashboard.blood` — full mobile light/dark HTML renderer (`render_mobile_dashboard_full`, pure static HTML)
  - `main.blood` — live `agy usage --json` probe, metadata-only transcript scan, dedup snapshot append, `FINDINGS.md` quick-status update, safe export into `<stage_dir>`
- **`agy-publish`** is the single POSIX shell entry point that runs `blood/agy_usage`, atomically moves `index.html` + `examples/*`, commits on `main`, and pushes to GitHub Pages.
- **No offline `report.html`, no `blood/wasm/`, no extra CLI subcommands.**

## Conventions & Required Checks
- Exact fixed-point integer math (USD scaled by `10000`, cache hit % scaled by `10`), half-up rounding.
- `@derive(Copy)` only on small structs (≤ 64 bytes).
- Keep `blood lint` at **`ok: 0 lint findings`**.
- Never commit compiled native binaries (`blood/agy_usage`, `*.o`, `.blood/`) or gitignored personal files (`plans.csv`, `history.csv`, `daily_history.csv`, `cap_history.csv`, `FINDINGS.md`, `archive/`).

```sh
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

cd blood
blood-android-arm64 lint       # must print: ok: 0 lint findings
blood-android-arm64 check      # must print: ok: check
blood-android-arm64 test --engine vm
blood-android-arm64 build --release --target android-arm64 -o agy_usage
cd ..
./scripts/check.sh
```

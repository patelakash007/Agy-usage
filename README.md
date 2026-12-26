# Agy-usage (`v1.0.0`)

A lightweight, privacy-first **Antigravity CLI (`agy`)** usage tracker and mobile dashboard built for **Android Termux**.

**100% pure native Blood (`android-arm64`) + WebAssembly (`blood/wasm/agy_usage.wasm`)** — zero Python, zero `PRoot`, zero `grun`, zero glibc, and zero external dependencies.

---

## Quick Start (Pure Native Blood)

```sh
# Build on Termux with the pure native Blood compiler
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

cd blood
blood-android-arm64 build --release --target android-arm64 -o agy_usage
cd ..

# Run everyday commands via ./agy-watch
./agy-watch status                       # quick status from local FINDINGS.md
./agy-watch refresh                      # refresh summary + scan + rebuild report.html
./agy-watch all                          # compact full summary
./agy-watch summary                      # history.csv (+ p50 / p95 5h tokens)
./agy-watch daily                        # daily_history.csv totals
./agy-watch days 7                       # last 7 days table
./agy-watch caps                         # cap_history.csv pool breakdown
./agy-watch insights                     # cache avg, pool split, per-day averages
./agy-watch plans                        # validate plans.csv (amounts kept private)
./agy-watch price "Gemini 4 Neon" 1000000 1000000 1000000
./agy-watch bridge                       # recent 7d vs prior 7d comparison
./agy-watch resets                       # bonus refills & average Gemini caps
./agy-watch scan                         # metadata-only local transcript count
./agy-watch live                         # live `agy usage --json` probe
./agy-watch dashboard out.html           # standalone mobile light/dark dashboard
./agy-watch open                         # open report.html on Android
./agy-watch publish                      # export safe index.html + examples/ & push (main only)
```

---

## What's Inside

### Pure Native Blood Engine ([`blood/`](blood/))
Zero external dependencies, exact fixed-point integer math (no float rounding drift), quote-aware and trailing-newline-safe CSV parsing, privacy-safe public exporters, and a standalone responsive light/dark mobile HTML dashboard with a 14-day visual bar chart.

- **`pricing.blood`** — public API list prices (`MODEL_PRICES` + exact slug override), cost & prompt-cache savings calculator
- **`stats.blood`** — prompt-size bands (`Under 50k` .. `200k+`), cache hit %, non-mutating `median_u64` & `percentile_u64`
- **`plans.blood`** — private `plans.csv` validator (ISO calendar bounds, transition flags; never prints payment amounts)
- **`insights.blood`** — personal overall cache hit average, pool shares (Gemini vs Claude & GPT), per-day/per-call averages
- **`views.blood`** — UTF-8-safe HTML escaping, cards, figures, bars, and mobile light/dark dashboard shell
- **`charts.blood`** — scaled 14-day API value bar chart renderer
- **`history_table.blood`** — compact per-day terminal table for narrow phone screens
- **`live.blood`** — safe `agy usage --json` probe via `std.sys.argv_command`
- **`bridge.blood`** — recent 7-day vs prior 7-day cost, token & cache hit comparison
- **`resets.blood`** — bonus/silent refill detector and average Gemini 5h/weekly caps
- **`scan.blood`** — metadata-only local transcript counter (`~/.gemini/antigravity-cli/conversations`, zero shell)
- **`status.blood`** — extracts quick status from `FINDINGS.md`, stopping strictly at `<!-- end quick status -->`
- **`public_export.blood`** — privacy-safe `examples/` CSV and `FINDINGS.md` sanitizers (strips payment lines and private tail)
- **`main.blood`** — CSV analyzers, CLI entry point (`refresh`, `publish-export`, analytics, dashboard), and 16 unit tests

### WebAssembly Module ([`blood/wasm/`](blood/wasm/))
- **`agy_usage.wasm`** (~2.4 KB) — compiled natively on Termux with `blood-android-arm64 --target wasm32-unknown --emit cdylib`
- **`index.html`** — browser demo loading `agy_usage.wasm` directly

See [`blood/README.md`](blood/README.md) for full module docs, build details, and testing commands.

---

## Measured Performance on Android Termux (`arm64-v8a`)

| Metric | Pure Native Blood |
|---|---:|
| `summary` on real `history.csv` (10 runs) | **9.1 ms** *(best 6.2 ms)* |
| `html` dashboard generation (both CSVs) | **8.5 ms** *(best 6.1 ms)* |
| 50 MB / 602K-line `bgrep` scan | **135.5 ms** *(best 111.0 ms)* |
| 298 MB / 300K-row CSV + sort + p50/p95/p99 | **1,263.9 ms** *(235.5 MB/s)* |
| Release binary size (`agy_usage`) | **~615 KB** |
| WebAssembly bundle (`agy_usage.wasm`) | **~2.4 KB** |

---

## Privacy & Safety
- **Never stores or publishes** prompts, replies, tool arguments, execution IDs, or conversation text.
- **Strictly private local files:** `plans.csv`, `history.csv`, `daily_history.csv`, `cap_history.csv`, `archive/`, and `FINDINGS.md` are gitignored and never printed with payment amounts by Blood or `agy-watch publish`.
- **Note on transcript scanning:** `./agy-watch scan` counts local conversation files by metadata only (zero content read). `./agy-watch refresh` refreshes summaries, bridge, resets, caps, plans status, and `report.html` from your local CSVs.

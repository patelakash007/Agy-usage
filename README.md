# Agy-usage (`v1.0.0`)

A lightweight, privacy-first **Antigravity CLI (`agy`)** usage tracker and mobile dashboard built for **Android Termux**.

Powered by a **pure native Blood (`android-arm64`)** CLI and analytics engine in [`blood/`](blood/), alongside the existing Python standard-library SQLite transcript scanner and GitHub Pages publisher (`agy-watch`).

---

## Quick Start (Pure Native Blood)

```sh
# Build on Termux with the pure native Blood compiler
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

cd blood
blood-android-arm64 build --release --target android-arm64 -o agy_usage
cd ..

# Run everyday commands
./blood/agy_usage all .                  # compact full summary
./blood/agy_usage summary .              # history.csv (+ p50 / p95 5h tokens)
./blood/agy_usage daily .                # daily_history.csv totals
./blood/agy_usage days . 7               # last 7 days table
./blood/agy_usage caps .                 # cap_history.csv pool breakdown
./blood/agy_usage insights .             # cache avg, pool split, per-day averages
./blood/agy_usage plans .                # validate plans.csv (amounts kept private)
./blood/agy_usage price "Gemini 4 Neon" 1000000 1000000 1000000
./blood/agy_usage bridge .               # recent 7d vs prior 7d comparison
./blood/agy_usage resets .               # bonus refills & average Gemini caps
./blood/agy_usage scan .                 # metadata-only local transcript count
./blood/agy_usage live                   # live `agy usage --json` probe
./blood/agy_usage dashboard . out.html   # standalone mobile light/dark dashboard
```

---

## What's Inside

### Pure Native Blood Engine ([`blood/`](blood/))
Zero external dependencies, exact fixed-point integer math (no float rounding drift), quote-aware and trailing-newline-safe CSV parsing, and a standalone responsive light/dark mobile HTML dashboard with a 14-day visual bar chart.

- **`pricing.blood`** — public API list prices (`MODEL_PRICES` + exact slug override), cost & prompt-cache savings calculator
- **`stats.blood`** — prompt-size bands (`Under 50k` .. `200k+`), cache hit %, non-mutating `median_u64` & `percentile_u64`
- **`plans.blood`** — private `plans.csv` validator (ISO calendar bounds, transition flags; never prints payment amounts)
- **`insights.blood`** — personal overall cache hit average, pool shares (Gemini vs Claude & GPT), per-day/per-call averages
- **`views.blood`** — HTML escaping, cards, figures, bars, and mobile light/dark dashboard shell
- **`charts.blood`** — scaled 14-day API value bar chart renderer
- **`history_table.blood`** — compact per-day terminal table for narrow phone screens
- **`live.blood`** — safe `agy usage --json` probe via `std.sys.Process`
- **`bridge.blood`** — recent 7-day vs prior 7-day cost, token & cache hit comparison
- **`resets.blood`** — bonus/silent refill detector and average Gemini 5h/weekly caps
- **`scan.blood`** — metadata-only local transcript counter (`~/.gemini/antigravity-cli/conversations`, zero shell)
- **`main.blood`** — CSV analyzers, CLI entry point (14 commands), and 12 unit tests

See [`blood/README.md`](blood/README.md) for full module docs, build details, and testing commands.

### Existing Python Pipeline (Transcript Scanning & GitHub Pages)
The root-level Python stdlib scripts remain intact for live SQLite transcript scanning and publishing `index.html` to GitHub Pages:

```sh
./agy-watch refresh --no-log   # local check without logging
./agy-watch publish            # update public snapshot & push GitHub Pages (main only)
python3 -B -m unittest -v      # run Python test suite (133 tests)
```

---

## Measured Performance on Android Termux (`arm64-v8a`)

| Metric | Pure Native Blood | Python 3.14 |
|---|---:|---:|
| `summary` on real `history.csv` (10 runs) | **9.1 ms** *(best 6.2 ms)* | 70.3 ms |
| `html` dashboard generation (both CSVs) | **8.5 ms** *(best 6.1 ms)* | — |
| 50 MB / 602K-line `bgrep` scan | **135.5 ms** *(best 111.0 ms)* | 29,949 ms |
| 298 MB / 300K-row CSV + sort + p50/p95/p99 | **1,263.9 ms** *(235.5 MB/s)* | 8,698.3 ms |
| Release binary size (`agy_usage`) | **~530 KB** | — |

---

## Privacy & Safety
- **Never stores or publishes** prompts, replies, tool arguments, execution IDs, or conversation text.
- **Strictly private local files:** `plans.csv`, `history.csv`, `daily_history.csv`, `cap_history.csv`, `archive/`, and `FINDINGS.md` are gitignored and never printed with payment amounts by Blood or `agy-watch publish`.

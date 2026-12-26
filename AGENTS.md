# AGENTS.md

Read this first before working on `Agy-usage`.

## Who & What This Repo Is For
- **Personal project, not production software.** Built by a curious **non-coder on Android Termux** to see real, honest Antigravity CLI (`agy`) usage without clutter or over-engineering.
- **Exact target setup:** **Android Termux (`aarch64` / `arm64-v8a`)**, **Antigravity CLI (`agy`)**, and viewing the dashboard in **Android Chrome via GitHub Pages** (`index.html`). Don't build for desktop platforms or enterprise edge cases the user doesn't use.
- **Talk like a human:** Use simple, plain, direct words — no unnecessary jargon, no over-cautious disclaimers, and no fluff. If something is unclear, ask.

## Primary Language: Blood (Pure Native Termux)
- **`blood/` is the primary native implementation** (`v1.0.0`, 12 code modules + `package.blood`, pure native `android-arm64`, zero `PRoot` / `grun` / glibc).
- Keep code modular, zero-dependency, and **exact fixed-point integer math** (USD scaled by `10000`, cache hit % scaled by `10`) — no float rounding drift.
- Round percentages half-up (`(x * 100 + total / 2) / total`), never truncate.
- All CSV parsers must be **quote-aware** and **trailing-newline safe** (flush the last row even without a final `\n`).
- Use explicit `@derive(Copy)` only on small structs (≤ 64 bytes) and keep larger structs move-only so `blood lint` stays at **0 warnings**.
- Write unit tests for every new helper or edge case, and prefer pure byte/string inputs so tests run cleanly under `blood test --engine vm`.

### Required Checks Before Committing Blood Changes
```sh
export BLOOD_STD_STORE=/path/to/native-std-store
export BLOOD_CC="$(which clang)"

cd blood
blood-android-arm64 lint       # must print: ok: 0 lint findings
blood-android-arm64 check      # must print ok: check
blood-android-arm64 test --engine vm
blood-android-arm64 build --release --target android-arm64 -o agy_usage
```

### Legacy Python Layer
- Root-level Python files (`check_usage.py`, `records.py`, `observations.py`, `insights.py`, `answers.py`, `dashboard.py`, `daily.py`, `report_views.py`, `agy-watch`) handle live SQLite transcript scanning and `agy-watch publish` for GitHub Pages.
- If you touch any Python file, run `python3 -B -m unittest -v` (all 133 tests must pass).

## Dashboard Taste (What the User Loves)
- **Visuals over sentences:** Cards, comparisons, stats, bars, charts, and personal breakdowns over paragraphs.
- **Mobile-first, light & dark mode:** Design for a quick glance on a narrow phone screen in Android Chrome.
- **Keep raw logs under the hood:** Deep data stays in `history.csv`, `daily_history.csv`, `cap_history.csv`, `FINDINGS.md`, and `archive/`.

## Hard Safety Rules (Non-Negotiable)
- **Privacy first:** Never store, print, or publish prompts, replies, tool arguments, execution IDs, raw experiment IDs, or conversation text. Keep personal payment amounts (`plans.csv`, `--paid-inr`, `--total-paid-inr`) and personal notes in `FINDINGS.md` strictly private — never exposed by `blood/` or `publish`.
- **Protect local records:** Never delete or corrupt gitignored private data (`plans.csv`, `history.csv`, `daily_history.csv`, `cap_history.csv`, `archive/`, `FINDINGS.md`).
- **Safe publishing:** Use `agy-watch refresh --no-log` for local checks. Only run `agy-watch publish` (from `main`) when the user asks.
- **Do not commit compiled binaries** (`blood/agy_usage`, `*.o`, `.blood/`).

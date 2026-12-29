# Agy-usage

A fast, privacy-first **Antigravity CLI (`agy`)** usage analytics tracker and mobile dashboard written in **Native Blood** (`v1.0.0`) for **Android Termux**, published straight to **GitHub Pages**.

Live dashboard: **https://patelakash007.github.io/Agy-usage/**

---

## Quick Start

Run one command from anywhere in Termux:

```sh
agy-publish
```

Then open **https://patelakash007.github.io/Agy-usage/** in Chrome.

That is the entire daily workflow. There are no flags, subcommands, or background daemons to manage.

---

## How `agy-publish` Works

Each time you run `agy-publish`, the native Blood app (`blood/agy_usage`) runs a 7-step pipeline:

1. **Scans local chat metadata (read-only).** Reads `~/.gemini/antigravity-cli/conversations/*.db` using SQLite + protobuf decoding to extract numbers only: model and reasoning effort, fresh input tokens, cache-read tokens, visible output, hidden thinking tokens, time-to-first-token, generation speed, total call time, and fixed tool categories. It never reads prompts, replies, or tool arguments.
2. **Merges daily totals.** Updates `daily_history.csv` with fresh daily counts while preserving any older higher totals (so pruning old chats never erases your history).
3. **Captures live quota.** Probes `agy usage --json` and appends a deduplicated high-precision snapshot (8-decimal quota fractions, 4-decimal USD totals, and unpriced call counts) to `history.csv`. If you are offline, it falls back cleanly to your saved CSVs.
4. **Measures implied plan limits.** Rebuilds `cap_history.csv` from consecutive compatible readings in `history.csv` to estimate 5-hour and weekly dollar limits for both pools—automatically skipping resets, price-schedule changes, partial scans, unpriced-model changes, and off-device usage drops.
5. **Updates your local summary.** Refreshes the quick-status section at the top of `FINDINGS.md` while keeping all personal notes below `<!-- end quick status -->` untouched.
6. **Builds the mobile dashboard.** Renders `index.html` using exact fixed-point integer math (zero floating-point rounding drift) and zero JavaScript—just HTML, CSS, and inline SVG charts with a light/dark mode toggle.
7. **Sanitizes and publishes.** Filters `examples/` through strict column allowlists and a 16-term payment blocker (fail-closed), stages the 5 public files (`index.html` + `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`), commits on `main`, and pushes to GitHub Pages.

---

## Inside the Dashboard

The dashboard is designed for mobile screens (`360px`–`390px`), works without JavaScript, supports light and dark themes, and never displays your current remaining quota balance. Tap any expandable section or **+** card to inspect the underlying numbers.

### 1. Overview
- **Lifetime Hero** — Total tokens, API-equivalent value, tasks, and lifetime cache hit rate since your first recorded day.
- **Today** — Tokens, calls, and API value so far today (IST), today's cache hit rate compared against your own lifetime average, and a same-time comparison against yesterday.
- **Top 3 Models** — Your most-used model variants (always with reasoning effort), call shares, and whether each is practically unlimited at your pace.
- **Quota Value** — Quick 7-day API-value check for both the Gemini and Claude & GPT pools.
- **Weekly Journey** — Inline SVG trend of weekly API value across recent weeks.
- **Lifetime Token Breakdown** — Cache reuse vs. fresh input vs. AI replies, plus visible reply vs. hidden thinking split.
- **Task Patterns** — Median task value, token volume, and call counts.
- **Behavior Watch** — Quick summary of whether any model variant shifted reasoning or latency over the last 7 days.
- **Cache Superpower** — Your lifetime average cache hit rate, today and last-7-day cache efficiency compared strictly against your own lifetime average, read-vs-written ratio, prompt sizes, and per-model cache bars.
- **Monthly Trend** — This month vs. last month and your peak day.
- **Lifetime Speed & Tools** — Median first-word wait, typing speed (tok/s), total reply time, and tool smoothness.

### 2. Quota
- **Pool usage** — 5-hour, 7-day, and monthly API value compared against estimated pool limits for Gemini and Claude & GPT.
- **Last 7 Days Pulse** — Daily bar chart of active and rest days over the past week.
- **Gemini Weekly Meter** & **Claude & GPT Pool** — Current meter-aligned weekly cycle vs. the prior cycle at the exact same elapsed hour mark, plus completed cycle history.
- **Model Share** — Top 5 variants by calls and API value.
- **5-Hour Session Intensity** — Latest 5-hour window vs. your typical 5h session, heaviest 1-in-20 burst, and all-time peak.
- **Plan Patterns** — Which pool is tighter, limit-hit counts, and completed cycles.
- **Forecast** — Pace-based projection for the current week and month (API-value pace, not a bill).
- **Plan to plan** — Same-day-number comparison across your two latest subscription periods.

### 3. Models
- **Where each shines** — Leaders for fastest first word, fastest generation speed, and lowest average API value per task.
- **Model Comparison** — Detailed stats for the 3 model variants you picked in the Unlimited tab.
- **Speed vs. Cost Map** — Inline SVG bubble chart (bubble size = calls; top-right = faster and cheaper).
- **Top 5 Variants** & **Model Timeline** — Per-variant summary cards and active date spans.
- **Model Behavior Watch** — Last 7 days vs. prior 7 days for the same model and effort, matching similar input sizes to separate real behavior shifts from workload changes.

### 4. Rhythm
- **24-Hour Rhythm** — Calls across 2-hour IST blocks and your night-time share (8 PM – 4 AM IST).
- **28-Day Activity** — Mon–Sun calendar heatmap with all-time active days, best streak, and busiest day.
- **Cache after a break** — Cache hit rate on the next call in the same chat across four idle-time bands (`<1 min`, `1–5 min`, `5–30 min`, `30+ min`) plus a separate band for switching model variants.
- **Reliability** — Failure-rate rings for AI calls, tool calls, and tasks, plus slowest tools and least reliable variants.
- **Habits** — Session counts, median session and break lengths, current streak, mixed-model task share, and reasoning-effort mix.
- **Response Speed (IST)** — First-word wait and typing speed across IST peak vs. off-peak bands, plus 1-in-20 slow tails and memory compactions.
- **Weekday vs Weekend**, **Prompt Size**, and **Weekly Trends** — Daily value split, prompt buckets (`<50K` to `200K+`), and 5-week trend summary.

### 5. Signals
- **Did limits change?** — Compares the median of the earlier 5 vs. latest 5 comparable cap checks per pool under the same price schedule, plus a **Possible refills** detector.
- **Tool actions** — Top 5 fixed tool categories with counts and failure totals.
- **Anomalies** — Unusually heavy days, unusual tasks, and newly observed models.
- **Plan Fit & Headroom** — 7-day demand vs. measured weekly capacity for both pools.
- **Data Coverage** — Local database count, scanned calls and tools, date range, unpriced calls, unknown models, missing timing, and compactions.

### 6. Unlimited
- **Practically Unlimited** — `YES` / `NO` / `?` verdict for your 3 selected variants across 11 pace, cost, cache, context, and speed criteria.
- **Compare 3 Models** — Pure-CSS model picker letting you choose any 3 observed model variants and inspect 23 stats side by side.
- **What could fit?** — Whole-task weekly capacity estimates under four scenarios: now, +25% quota, −20% task cost, and both combined.
- **Cache What-If** — Interactive 95%–99% cache hit targets for your top 3 variants by calls.

---

## How the Math & Comparisons Work

- **Exact fixed-point math:** All calculations use scaled integers (USD scaled by `10,000` and micro-USD by `1,000,000`, quota fractions by `100,000,000`, percentages by `10`) with half-up rounding—never floating-point arithmetic.
- **Cache vs. your lifetime average:** Today, 7-day, and per-variant cache efficiency is always measured against **your own lifetime average cache hit rate** (never against an artificial `0%` baseline). Dollar differences are computed per call at each model's exact token rate.
- **Today vs. yesterday (same time):** Compares scanned calls from midnight through the exact same second on both days in IST. Waits automatically if scanned totals disagree with saved daily totals.
- **Implied limit checks (`cap_history.csv`):** Pairs consecutive rows in `history.csv` that share the same reset windows, price schedule (`rate_id`), complete scan quality, and unchanged unpriced-call counts. Divides local phone spend by the exact 8-decimal quota drop to estimate 5-hour and weekly limits. **Did limits change?** compares the median of the earlier 5 vs. latest 5 checks under the active price schedule.
- **Possible refills:** Flags weekly remaining-quota rises above `0.2` percentage points when the weekly reset timestamp did not change (meter corrections can look similar).
- **Plan to plan:** Compares identical completed day numbers across your two most recent subscriptions in `plans.csv`, skipping today, partial boundary days, and transition days, and never exposing payment amounts or private dates.
- **Practically Unlimited & Where each shines:** Requires at least **50 calls**, **10 single-variant tasks**, known pricing, and valid timing. Low-data variants display `Not enough data`.
- **What could fit?:** Divides the weekly pool cap by each variant's mean single-variant task value using integer division after scaling. A 25% larger weekly limit and a 20% lower task cost each give `1.25×` capacity before rounding (`1.5625×` combined), assuming one variant uses the whole pool.

---

## Multi-Device & Cloud Remote Agents

Google's Antigravity quota meter (`agy usage --json`) is shared across all devices on your account—this phone, any laptop running `agy`, and Cloud Remote Agents—while local conversation `.db` files exist only on the device where each chat ran.

- If you use Antigravity on another device or a Cloud Remote Agent, your quota meter drops while phone spend stays flat or unusually small.
- `cap_history.csv` automatically detects and skips these off-device drops so they do not corrupt your phone-based limit measurements.

---

## Privacy by Design

Agy-usage is built to publish rich analytics safely without ever leaking private content:

- **Never read:** Prompt text, model replies, tool arguments, and file contents are never read from Antigravity's databases.
- **Never published:**
  - Local data files: `history.csv`, `daily_history.csv`, `cap_history.csv`, `plans.csv`, `FINDINGS.md`, `archive/`, and the compiled `blood/agy_usage` binary (all gitignored and blocked by `scripts/check.sh`).
  - Current remaining-quota balance is stripped from `examples/FINDINGS.md` and never rendered on `index.html`.
  - Personal notes below `<!-- end quick status -->` in `FINDINGS.md` are never copied to `examples/FINDINGS.md`.
  - Subscription payment data (`plans.csv` and 16 blocked payment/currency terms) are rejected fail-closed by both `blood/privacy/` and `scripts/check.sh`.
- **Strict column allowlists:** Public CSV exports in `examples/` project only explicitly allowlisted columns (`42` in `history.csv`, `15` in `daily_history.csv`, `8` in `cap_history.csv`). If any privacy check fails, publishing aborts before staging or committing.

---

## Tracked Models & Pools

Every model is tracked and displayed as **Base Model (Reasoning Effort)**—never as an ambiguous bare base name. The catalog in `blood/scan/models.blood` covers **30 internal enum IDs (29 variants)** across both Antigravity quota pools, including retired models kept for historical accuracy:

- **Gemini pool** *(reference limits: ~$30/5h, ~$120/week, 4:1)*: Gemini 4 Neon (Low/Medium/High/XHigh/Orchestrator), Gemini Helium (Low/Medium/High/XHigh), Gemini 4 Hydrogen (Low/Medium/High/XHigh/Orchestrator), Gemini 4 Carbon (Low/Medium/High/Orchestrator), plus historical Gemini 4 Argon, Gemini 3.8 Flash, and Gemini 3.5 Flash Lite.
- **Claude & GPT pool (`3p`)** *(reference limits: ~$2.22/5h, ~$4.45/week, 2:1)*: Claude Opus 5.5 (Low/Medium/High), Claude Sonnet 5.5 (Low/Medium/High), plus historical GPT-OSS 120B.
- **Future models:** Any newly released model ID not yet in the catalog is surfaced cleanly as `Unknown Model #<id>`, counted in **Data Coverage** and **Anomalies**, and excluded from dollar totals until priced.

---

## Architecture & Repository Layout

Agy-usage is written in **Native Blood** (`v1.0.0`): **10 batches** and **53 source files** (plus `package.blood`), compiled into a single `android-arm64` native binary.

```text
agy-publish                  Single entry-point script (resolves symlinks, stages & pushes)
blood/
  package.blood              Package manifest (v1.0.0, 10 batches)
  core/        (3 files)     Exact integer math, display formatters & IST/local time helpers
  csv/         (2 files)     Single RFC-4180 CSV reader & typed table parsers
  privacy/     (4 files)     Column allowlists, 16-term payment blocker & fail-closed sanitizers
  scan/        (5 files)     Read-only SQLite + protobuf metadata scanner & model pricing catalog
  live/        (3 files)     `agy usage --json` probe, JSON parser & quota snapshots
  analyze/     (4 files)     CSV summaries, rolling trends & chart windows
  insights/   (13 files)     Models, tasks, meter weeks, behavior, rhythm, capacity, tools, coverage & discoveries
  store/       (5 files)     Daily merge, history dedup, cap_history builder, FINDINGS updater & plans reader
  dashboard/  (12 files)     Zero-JS Pencil / Neobrutalist HTML renderer (shell, charts & 6 tabs)
  app/         (2 files)     File I/O helpers & single entry point (`main.blood`)
scripts/
  check.sh                   Unified verification suite (shell, forbidden files, privacy, CSVs, zero-JS HTML, Blood)
  golden.sh                  Deterministic byte-identical comparison harness for refactors
.githooks/pre-commit         Runs `scripts/check.sh --staged`
.github/workflows/ci.yml     Runs `scripts/check.sh` on push to `main` and pull requests
index.html                   Generated zero-JS GitHub Pages dashboard
examples/                    Sanitized public CSVs (`history`, `daily_history`, `cap_history`) & `FINDINGS.md`
```

### Kept Local (Never Committed)
`history.csv`, `daily_history.csv`, `cap_history.csv`, `plans.csv`, `FINDINGS.md`, `archive/`, and `blood/agy_usage`.

---

## Setup, Build & Verification on Termux

### Prerequisites
- Android Termux (`android-arm64`) with `clang`, `sqlite3`, `git`, and the `blood` compiler installed.
- Antigravity CLI (`agy`) installed for live quota snapshots *(optional—offline CSV refresh still works without it)*.

### Build & Test

```sh
export BLOOD_CC="$(command -v clang)"

cd blood
blood lint                                           # must report: ok: 0 lint findings
blood check                                          # must report: ok: check
blood test --engine vm                               # runs all inline Blood unit tests
blood build --release --target android-arm64 -o agy_usage
cd ..

# Full repository verification (shell, privacy, CSVs, zero-JS HTML, Blood)
./scripts/check.sh
```

### Optional Convenience & Safety Setup

```sh
# Run `agy-publish` from any directory
ln -sf "$PWD/agy-publish" "$HOME/.local/bin/agy-publish"

# Enable automatic pre-commit safety & privacy checks
git config core.hooksPath .githooks
```

---

## License

MIT — see [LICENSE](LICENSE).

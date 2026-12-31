# Agy-usage

A fast, privacy-first **Antigravity CLI (`agy`)** usage tracker and zero-JavaScript mobile dashboard built in **Native Blood** for **Android Termux**, published directly to **GitHub Pages**.

Live dashboard: **https://patelakash007.github.io/Agy-usage/**

---

## Daily Workflow

Run one command from anywhere in Termux:

```sh
agy-publish
```

Then open **https://patelakash007.github.io/Agy-usage/** in Android Chrome.

No flags, subcommands, or background daemons to manage.

---

## What `agy-publish` Does

Each run rebuilds `blood/agy_usage` automatically when Blood sources change, then invokes it end-to-end:

1. **Scans local chats (read-only metadata only).** Reads `~/.gemini/antigravity-cli/conversations/*.db` via SQLite + pure-Blood protobuf decoding to collect numeric metadata: model + reasoning effort, fresh input, cache read, visible output, hidden thinking, first-word latency, typing speed, total reply time, task run IDs, and fixed tool categories (including `MCP tools`). Never reads prompts, replies, or tool arguments.
2. **Merges daily totals.** Checks saved CSV quoting, row widths, and column order before writing anything. Damaged CSVs abort without changing saved or public files. Updates `daily_history.csv` while keeping any older higher counts intact so pruning old chats never erases history.
3. **Probes live quota.** Calls `agy usage --json` and appends a deduplicated reading (8-decimal quota fractions, 4-decimal USD, unpriced counts) to `history.csv`. Falls back cleanly to saved CSVs when offline.
4. **Measures plan limits.** Rebuilds `cap_history.csv` from compatible pairs in `history.csv` to estimate 5-hour and weekly API-equivalent limits for both pools—automatically skipping resets, price-schedule changes, partial scans, unpriced-model changes, and off-device/Cloud Remote Agent drops.
5. **Refreshes `FINDINGS.md`.** Updates the quick-status header (compact tokens like `1.22B` and live median limits) while keeping everything below `<!-- end quick status -->` untouched. If an existing notes file cannot be read, publishing stops before changing saved files.
6. **Renders `index.html`.** Generates a zero-JS, mobile-first HTML/CSS/SVG dashboard with exact fixed-point integer math and a light/dark mode toggle.
7. **Sanitizes & publishes.** Passes public files through strict column allowlists and a payment/secret/PII blocker (fail-closed), commits only the 5 public outputs (`index.html` + `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`) on `main`, and pushes to GitHub Pages.

---

## What the Dashboard Tracks

Built for mobile screens (`360px`–`390px`), zero JavaScript, light & dark modes, and **no current remaining-quota balance** on public pages.

- **Overview** shows lifetime tokens, API value, tasks and calls, token mix, the top three model variants by calls, and today's cache performance against the lifetime average.
- **Usage** separates each pool's weekly meter (**Wk**) from its five-hour speed breaker (**5h**). It includes month-to-date use (**Mo**), estimated token budgets, closed cycles and cap changes.
- **Behaviour** compares the current seven IST dates with the previous seven (**7d**). Choose an active model and reasoning effort. Speed, first-word wait and thinking use comparable input sizes and time bands when available. Small or unmatched samples carry **Est.**
- **Pattern** shows workload direction, daily means, activity by date and time, effort and input mix, cache reuse after breaks, sessions and reliability.
- **Model** opens with the three most-used variants by calls. Tap A, B or C to change one column. The comparisons cover cost, speed, output, thinking, cache, tools and estimated tasks per weekly cycle.

### Reading the estimates

Usage compares locally observed API value with median measured caps. It can go above 100% when observed costs exceed the estimate. A missing active five-hour reset switches that pool to a labelled rolling window. Monthly and lifetime budgets prorate the measured weekly caps over calendar days. Estimated token budgets use the lifetime blended API value per token.

The **Practically unlimited** estimate checks whether a pool's weekly cap can cover twice the lifetime average task pace using the variant's mean cost per task. It also requires at least four of six checks covering cache, input size, cost per call, thinking share, responsiveness and task time. Only the weekly cap affects the verdict. Mixed-model tasks are excluded from per-variant task costs and tool attribution.

**Cache TTL** is an observed reuse estimate. It shows the longest sampled break band retaining at least 80% of the under-one-minute hit rate, stopping at the first measured drop below that threshold. Each sampled band needs at least five observations. It cannot establish the server's actual expiry time. Cache and tool arrows compare the two seven-day periods.

---

## Formatting & Math Guarantees

- **Exact integer math only:** Scaled integers throughout (USD `×10,000`, micro-USD `×1,000,000`, quota `×10⁸`, cap ratio `×100,000`, percentages `×10`) with half-up rounding—zero floats.
- **Readable adaptive precision:** Billions to 2 decimals (`1.22B`), `M`/`K` to 1 decimal (`135.3M`, `48.4K`), hours `≥24h` as `4d 17h`, minutes `1–9m` as `1m 52s`, non-zero costs `<$0.05` to 3 decimals (`$0.007`), totals `≥$100` as whole dollars (`$446`), speeds `≥100 tok/s` and deltas `≥100%` as whole numbers, counts `≥10,000` compacted (`13.3K`), and low-sample items labeled **`Est.`**.
- **Cache vs. lifetime average:** Today, 7d, and per-model cache performance is always compared against your own lifetime average cache hit rate, computed per call at each model's exact token rate.
- **Models always include effort:** Tracked across **31 verified enum IDs (29 variants)** in `blood/scan/models.blood` across Gemini (`~$30/5h`, `~$120/wk`, 4:1) and Claude & GPT (`~$2.21/5h`, `~$4.42/wk`, 2:1). Unrecognized future model IDs surface cleanly as `Unknown Model #<id>` and stay excluded from dollar totals until priced.
- **Multi-device & Cloud aware:** Because Google shares quota across phones, laptops, and Cloud Remote Agents while `.db` files stay local, off-device meter drops are automatically skipped from `cap_history.csv`.

---

Database scans isolate each conversation and wait briefly for busy databases. Dates stay in IST even when the host timezone differs. A partial scan keeps saved totals and can raise daily counts from readable databases; cap estimates stay partial.

## Privacy by Design

- **Never read:** Prompts, replies, tool arguments, and file contents are never extracted from `.db` files.
- **Never published:** Local CSVs (`history.csv`, `daily_history.csv`, `cap_history.csv`, `plans.csv`), local `FINDINGS.md`, `archive/`, and `blood/agy_usage` are gitignored and blocked by `scripts/check.sh`.
- **Fail-closed sanitizers:** Public CSV exports in `examples/` enforce strict column allowlists (`42` / `15` / `8` columns). Publishing aborts if any retained field contains blocked payment, secret, or PII terms, no valid rows remain, any row/quote is malformed, or canonical columns are missing. `examples/FINDINGS.md` strips current quota lines, blocked lines, and personal notes below `<!-- end quick status -->`, aborting if the marker is missing or no publishable lines remain. `index.html` is validated fail-closed for blocked terms and banned HTML/UI tokens before staging. *(Note: `index.html` and `examples/FINDINGS.md` never show current remaining-quota balances, while `examples/history.csv` intentionally retains historical quota fractions for reproducible `cap_history.csv` checks and recovery.)*

---

## Repository Layout

Native Blood: **10 batches**, **52 source files**, compiled into one `android-arm64` binary.

```text
agy-publish                  Single publish command (stages & pushes only public files)
AGENTS.md                    Repo engineering rules & verification gate
DESIGN.md                    Five-tab dashboard design guide
blood/
  package.blood              Blood manifest (10 batches)
  core/        (3 files)     Exact integer math, adaptive formatters & IST time helpers
  csv/         (2 files)     Single RFC-4180 CSV parser & typed table loaders
  privacy/     (5 files)     Column allowlists, term blocker & fail-closed CSV/FINDINGS/HTML guards
  scan/        (5 files)     Read-only SQLite + protobuf metadata scanner & model catalog
  live/        (3 files)     `agy usage --json` probe, JSON extractor & quota snapshots
  analyze/     (4 files)     CSV summaries, rolling bridges & chart windows
  insights/   (14 files)     Models, tasks, meter weeks, behavior, rhythm, tools & discoveries
  store/       (5 files)     Daily merge, history dedup, cap builder, FINDINGS & plans
  dashboard/   (9 files)     Zero-JS HTML/CSS/SVG renderer & modular tab modules
  app/         (2 files)     I/O helpers & single entry point (`main.blood`)
scripts/
  check.sh                   Full check suite (shell, privacy, CSVs, zero-JS HTML, Blood)
  golden.sh                  Byte-identical baseline comparison harness
  test-scan.py               Native scanner, notes, and malformed saved-CSV regressions
index.html                   Generated zero-JS GitHub Pages dashboard
examples/                    Sanitized public CSVs & `FINDINGS.md`
```

---

## Build & Verify on Termux

Requires Termux (`android-arm64`) with `clang`, `sqlite3`, `git`, and `blood` (`agy` is optional for offline runs).

```sh
export BLOOD_CC="$(command -v clang)"

cd blood
blood lint                                            # ok: 0 lint findings
blood lint --dead --entry agy_usage.main              # 0 dead
blood check                                           # ok: check
blood test --engine vm                                # all unit tests
blood build --release --target android-arm64 -o agy_usage
cd ..

./scripts/check.sh                                    # full repo verification
```

Optional shortcuts:

```sh
ln -sf "$PWD/agy-publish" "$HOME/.local/bin/agy-publish"   # run agy-publish anywhere
git config core.hooksPath .githooks                        # enable pre-commit checks
```

---

## License

MIT — see [LICENSE](LICENSE).

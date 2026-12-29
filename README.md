# Agy-usage

A fast, privacy-first **Antigravity CLI (`agy`)** usage tracker and zero-JavaScript mobile dashboard built in **Native Blood** (`v1.0.0`) for **Android Termux**, published directly to **GitHub Pages**.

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

Each run invokes the native Blood binary (`blood/agy_usage`) end-to-end:

1. **Scans local chats (read-only metadata only).** Reads `~/.gemini/antigravity-cli/conversations/*.db` via SQLite + pure-Blood protobuf decoding to collect numeric metadata: model + reasoning effort, fresh input, cache read, visible output, hidden thinking, first-word latency, typing speed, total reply time, task run IDs, and fixed tool categories (including `MCP tools`). Never reads prompts, replies, or tool arguments.
2. **Merges daily totals.** Updates `daily_history.csv` while keeping any older higher counts intact so pruning old chats never erases history.
3. **Probes live quota.** Calls `agy usage --json` and appends a deduplicated reading (8-decimal quota fractions, 4-decimal USD, unpriced counts) to `history.csv`. Falls back cleanly to saved CSVs when offline.
4. **Measures plan limits.** Rebuilds `cap_history.csv` from compatible pairs in `history.csv` to estimate 5-hour and weekly API-equivalent limits for both pools—automatically skipping resets, price-schedule changes, partial scans, unpriced-model changes, and off-device/Cloud Remote Agent drops.
5. **Refreshes `FINDINGS.md`.** Updates the quick-status header (compact tokens like `1.22B` and live median limits) while keeping everything below `<!-- end quick status -->` untouched.
6. **Renders `index.html`.** Generates a zero-JS, mobile-first HTML/CSS/SVG dashboard with exact fixed-point integer math and a light/dark mode toggle.
7. **Sanitizes & publishes.** Passes public files through strict column allowlists and a 16-term payment blocker (fail-closed), commits only the 5 public outputs (`index.html` + `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`) on `main`, and pushes to GitHub Pages.

---

## What the Dashboard Tracks

Built for mobile screens (`360px`–`390px`), zero JavaScript, light & dark modes, and **no current remaining-quota balance** on public pages.

- **Overview:** Lifetime tokens (`1.22B`), API value, tasks, calls, cache hit rate (always compared against your own lifetime average—never `vs 0%`), today vs. yesterday at the exact same time in IST, top 3 models, token & reply breakdown, task patterns, weekly/monthly trends, speed, and tool actions.
- **Quota:** Pool usage across 5h, 7d, and month for Gemini and Claude & GPT; meter-aligned weekly cycles with `days + hours` elapsed (`4d 17h`), cycle history, 5-hour burst intensity, model share, pace forecast, and plan-to-plan comparisons.
- **Models:** Leaders for first word, speed, and cost/task; side-by-side 3-model comparison; 2D Speed vs. Cost bubble map; active model timeline; and same-size-adjusted **Model Behavior Watch** (last 7d vs. prior 7d).
- **Rhythm:** 24-hour IST rhythm wave, 28-day heatmap & streaks, cache-after-a-break decay curve (`<1m` to `30m+` and variant switches), call/tool/task reliability rings, slowest tools, least reliable models, session habits, IST peak vs. off-peak latency, weekday vs. weekend, prompt sizes, and 5-week trends.
- **Signals:** **Did limits change?** (earlier 5 vs. latest 5 comparable cap checks), possible refills, top tool actions, unusual days/tasks/new models, plan headroom, and **Data Coverage** (`100% Clean` health check + `Memory cleanups`).
- **Unlimited:** **Practically Unlimited** verdicts (`YES` / `NO` / `Est.`), pure-CSS 3-model picker across all observed variants, **What could fit?** weekly capacity trials, and **Cache What-If** (`95%`–`99%`, showing `Already there` when a model already exceeds the target).

> Looking ahead: see **[DESIGN.md](DESIGN.md)** for the target 5-tab mobile redesign blueprint.

---

## Formatting & Math Guarantees

- **Exact integer math only:** Scaled integers throughout (USD `×10,000`, micro-USD `×1,000,000`, quota `×10⁸`, cap ratio `×100,000`, percentages `×10`) with half-up rounding—zero floats.
- **Readable adaptive precision:** Billions to 2 decimals (`1.22B`), `M`/`K` to 1 decimal (`135.3M`, `48.4K`), hours `≥24h` as `4d 17h`, minutes `1–9m` as `1m 52s`, non-zero costs `<$0.05` to 3 decimals (`$0.007`), totals `≥$100` as whole dollars (`$446`), speeds `≥100 tok/s` and deltas `≥100%` as whole numbers, counts `≥10,000` compacted (`13.3K`), and low-sample items labeled **`Est.`**.
- **Cache vs. lifetime average:** Today, 7d, and per-model cache performance is always compared against your own lifetime average cache hit rate, computed per call at each model's exact token rate.
- **Models always include effort:** Tracked across **30 verified enum IDs (29 variants)** in `blood/scan/models.blood` across Gemini (`~$30/5h`, `~$120/wk`, 4:1) and Claude & GPT (`~$2.21/5h`, `~$4.42/wk`, 2:1). Unrecognized future model IDs surface cleanly as `Unknown Model #<id>` and stay excluded from dollar totals until priced.
- **Multi-device & Cloud aware:** Because Google shares quota across phones, laptops, and Cloud Remote Agents while `.db` files stay local, off-device meter drops are automatically skipped from `cap_history.csv`.

---

## Privacy by Design

- **Never read:** Prompts, replies, tool arguments, and file contents are never extracted from `.db` files.
- **Never published:** Local CSVs (`history.csv`, `daily_history.csv`, `cap_history.csv`, `plans.csv`), local `FINDINGS.md`, `archive/`, and `blood/agy_usage` are gitignored and blocked by `scripts/check.sh`.
- **Fail-closed sanitizers:** Public exports in `examples/` enforce strict column allowlists (`42` / `15` / `8` columns), strip `Quota left:` and personal notes below `<!-- end quick status -->`, and abort publishing if any of the 16 blocked payment terms appear.

---

## Repository Layout

Native Blood (`v1.0.0`): **10 batches**, **53 source files**, compiled into one `android-arm64` binary.

```text
agy-publish                  Single publish command (stages & pushes only public files)
AGENTS.md                    Repo engineering rules & verification gate
DESIGN.md                    Target 5-tab dashboard redesign blueprint
blood/
  package.blood              Blood manifest (v1.0.0, 10 batches)
  core/        (3 files)     Exact integer math, adaptive formatters & IST time helpers
  csv/         (2 files)     Single RFC-4180 CSV parser & typed table loaders
  privacy/     (4 files)     Column allowlists, 16-term blocker & fail-closed sanitizers
  scan/        (5 files)     Read-only SQLite + protobuf metadata scanner & model catalog
  live/        (3 files)     `agy usage --json` probe, JSON extractor & quota snapshots
  analyze/     (4 files)     CSV summaries, rolling bridges & chart windows
  insights/   (13 files)     Models, tasks, meter weeks, behavior, rhythm, tools & discoveries
  store/       (5 files)     Daily merge, history dedup, cap builder, FINDINGS & plans
  dashboard/  (12 files)     Zero-JS HTML/CSS/SVG renderer & modular tab modules
  app/         (2 files)     I/O helpers & single entry point (`main.blood`)
scripts/
  check.sh                   Full check suite (shell, privacy, CSVs, zero-JS HTML, Blood)
  golden.sh                  Byte-identical baseline comparison harness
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

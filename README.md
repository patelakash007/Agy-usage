# Agy-usage

A tiny, fast **Antigravity CLI (`agy`)** usage analytics tracker and mobile dashboard written in **Native Blood** (`v1.0.0`) for **Android Termux**, published straight to **GitHub Pages**.

---

## Use It

Run one command from anywhere in Termux:

```sh
agy-publish
```

Then open your **GitHub Pages** dashboard in Chrome:
**https://patelakash007.github.io/Agy-usage/**

That’s the whole workflow. Under the hood, `agy-publish` does everything for you:

1. Scans local Antigravity conversation databases (`~/.gemini/antigravity-cli/conversations/*.db`) read-only for numeric metadata only — exact model & effort, tokens, cache hits, thinking split, time-to-first-token, generation speed, and fixed tool categories *(never reads prompts, replies, or tool arguments)*.
2. Merges fresh daily totals into `daily_history.csv` *(preserving any older higher counts)* and probes live `agy usage --json` to keep `history.csv` meter reset timestamps up to date *(falls back gracefully if offline)*.
3. Uses fixed-point integer math for token composition, 5h/weekly/monthly API-equivalent value, unbiased Top 3 model-variant stats (with reasoning effort), meter-aligned weekly comparisons, workload-adjusted behavior change signals, IST on-peak vs. off-peak speed, 28-day heatmap, and practical subscription capacity.
4. Updates the top summary of `FINDINGS.md` *(keeps any notes below `<!-- end quick status -->` untouched)*.
5. Builds the zero-JS **Pencil / Neobrutalist** visual mobile dashboard with 6 bottom tabs (**Overview · Quota · Models · Rhythm · Signals · Unlimited**), inline SVG charts, stat-chip grids, ring gauges, card-based stack legends, bars, sparklines, heatmaps, bubble maps, timelines, light & dark themes, collapsible details, and **no current remaining-quota balance**:
   - **Overview** — Lifetime-first hero (tokens, API value, tasks, cache), today vs. yesterday through the same IST cutoff, Task Patterns, Token Breakdown, Top 3 Models (variant names with reasoning effort, a short Practically Unlimited verdict, and what would make each one unlimited), Quota Value (5h/weekly/monthly), Behavior Watch, Cache Superpower, Weekly Journey (last 5 weeks), Monthly Trend, and Lifetime Speed & Tools
   - **Quota** — 5h/weekly/monthly API-equivalent value and utilization for Gemini and Claude & GPT, model share by calls and API value, Gemini weekly meter, Claude & GPT pool, 5-hour session intensity, last 7 days pulse, matched subscription days, plan patterns, and forecast
   - **Models** — Fastest first word, fastest generation and lowest average task cost, Model Comparison cards, Speed vs. Cost map (numbered bubbles + cards), Top 5 Variants cards, Model Timeline, and Model Behavior Watch (reasoning, workload, first word, typing speed, task time, cache)
   - **Rhythm** — 24-hour IST activity wave (*Midnight Builder*, etc.), habits, Mon–Sun aligned 28-day heatmap, same-chat cache reuse after breaks and model switches, weekday vs weekend, prompt sizes, response speed (IST), reliability, and weekly trends
   - **Signals** — Anomalies (top 5), estimated limit changes and possible weekly refills, tool actions (top 5), plan fit & headroom, and data coverage
   - **Unlimited** — Practically Unlimited YES/NO cards (the 11 average criteria stay behind the scenes; low-usage models show "Not enough data"), a zero-JS 3-model picker with all observed variants and card-based comparisons, weekly task estimates for larger limits or lower costs, and a Cache What-If selector (95–99%) showing new cost, savings, tasks/week fit, and verdict for the top 3 models
6. Strictly sanitizes `examples/` (column allowlists + blocked payment terms) and pushes `index.html` + `examples/` to GitHub Pages.

---

## Reading the comparisons

- **By this time** compares scanned calls from midnight through the same second on both days in India. The comparison waits if either full scan disagrees with saved daily counts or tokens.
- **Plan to plan** matches the same day numbers of the latest two started subscriptions. It uses recorded full days, skips today, timed boundaries and transition days, and omits payment data and private plan dates.
- **Where each shines** compares observed median first-word time, median generation speed and mean API value per task. Variants need at least 50 calls, 10 single-variant tasks, prices and timing. Their workloads can differ. Task time spans the first call through the last measured response.
- **Cache after a break** measures the share of input tokens reused on the next call in a chat. The four gap bands keep the variant fixed. Switches get their own group across all gaps. These observations cannot establish the cache expiry time.
- **Did limits change?** compares median estimates from two sets of five saved checks per pool under one price schedule. Possible refills are weekly rises over 0.2 percentage points without a change in reset time. Meter corrections can look similar.
- **What could fit?** estimates whole tasks using each selected variant’s average API value per single-variant task. A 25% higher weekly limit and a 20% lower cost per task each give the same 1.25× capacity before rounding. Together they give 1.5625×. These scenarios assume one variant uses the entire pool.

## Repository Structure

```text
agy-publish                 Single entry-point command (resolves symlinks)
blood/
  package.blood             Package manifest (v1.0.0, 10 batches)
  core/                     Formatters, exact integer math & time helpers
  csv/                      Single RFC-4180 CSV reader & typed table parsers
  privacy/                  Column allowlists, blocked-term matcher & sanitizers
  scan/                     Read-only Agy DB metadata scanner & protobuf decoder
  live/                     Live quota probe, JSON helpers & quota snapshots
  analyze/                  CSV summaries, windows & plans.csv validator
  insights/                 Models, tasks, meter weeks, behavior, rhythm, capacity & coverage
  store/                    Daily merge, history dedup, FINDINGS quick status & plans
  dashboard/                Pencil / Neobrutalist zero-JS HTML renderer (6 visual tabs, light & dark)
  app/                      Entry point, scan/IO helpers
scripts/check.sh            Shell, privacy, CSV, zero-JS HTML & Blood verification suite
scripts/golden.sh           Local byte-identical comparison helper
.githooks/pre-commit        Runs scripts/check.sh --staged
.github/workflows/ci.yml    Runs scripts/check.sh on push and pull requests
index.html                  Live GitHub Pages dashboard (generated by Blood)
examples/                   Sanitized sample CSVs & summary
```

### Kept Local (Never Committed)
`history.csv`, `daily_history.csv`, `cap_history.csv`, `plans.csv`, `FINDINGS.md`, `archive/`, and the compiled `blood/agy_usage` binary.

---

## Build & Verify on Termux

```sh
export BLOOD_CC="$(command -v clang)"

cd blood
blood lint       # ok: 0 lint findings
blood check      # ok: check
blood test --engine vm
blood build --release --target android-arm64 -o agy_usage
cd ..

# Optional: run agy-publish from anywhere
ln -sf "$PWD/agy-publish" "$HOME/.local/bin/agy-publish"

# Optional: enable pre-commit safety checks
git config core.hooksPath .githooks

# Full repo check
./scripts/check.sh
```

---

## License

MIT — see [LICENSE](LICENSE).

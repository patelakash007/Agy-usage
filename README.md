# Agy-usage

A zero-dependency, offline-first usage, quota, cache, and API-value tracker for **Antigravity CLI** (`agy`), with a mobile-first **Sketchbook × Neobrutalism** dashboard. Open one self-contained HTML file to see your remaining quota, your next reset and how to pace your usage. The five views, Advanced diagnostics, responsive SVG charts and light/dark toggle work without JavaScript.

- **Pure Python standard library** — zero `pip` installs, zero tokens spent, runs on Android Termux, Linux, and macOS.
- **Manual only** — nothing runs in the background; runs only when you call `agy-watch refresh`.
- **Privacy-safe** — reads local Antigravity SQLite usage counts and `agy usage --json`; never stores prompts, replies, or conversation text.
- **Model-neutral & honest** — measures every model against public API list prices without hardcoded favorites or hidden multiplier assumptions.

---

## Live Demo & Public Samples

> **Live interactive demo:** [patelakash007.github.io/Agy-usage](https://patelakash007.github.io/Agy-usage/)
>
> Browse real public sample outputs from Android Termux in [`examples/`](examples/):
> [`examples/report.html`](examples/report.html) · [`examples/FINDINGS.md`](examples/FINDINGS.md) · [`examples/history.csv`](examples/history.csv) · [`examples/daily_history.csv`](examples/daily_history.csv) · [`examples/cap_history.csv`](examples/cap_history.csv)

---

## Quick Start

```bash
git clone https://github.com/patelakash007/Agy-usage.git ~/Agy-usage
cd ~/Agy-usage
chmod +x agy-watch check_usage.py

# Optional: add shortcut to PATH
mkdir -p ~/.local/bin
ln -sf ~/Agy-usage/agy-watch ~/.local/bin/agy-watch
```

### Everyday Commands

| Command | What it does |
| --- | --- |
| `./agy-watch` or `./agy-watch status` | Shows your latest saved summary and quota without going online |
| `./agy-watch refresh` | Checks live quota, scans local Antigravity SQLite logs, and updates `report.html`, `FINDINGS.md`, and CSVs |
| `./agy-watch publish` | Runs `refresh`, copies the fresh snapshot into `examples/`, commits only `examples/`, and pushes to update GitHub Pages |
| `./agy-watch open` | Opens `report.html` in your browser (`termux-open` on Android, `open` on macOS, `xdg-open` on Linux) |

Optional refresh flags:
- `./agy-watch refresh --paid-inr 489` — compare your 30-day API value pace against your personal INR bill (default `₹85/USD`; override with `--inr-per-usd`).
- `./agy-watch refresh --no-log` — regenerate `report.html` without appending a new row to `history.csv`.
- `./agy-watch refresh --changelog` — also display the latest Antigravity CLI changelog headings.

---

## Dashboard

1. **Overview** shows the live percentages and resets at the last manual refresh. Check the most urgent warning, your target for each pool and a short explanation of local usage.
2. **Usage** shows daily consumption including today so far. Weekly comparisons use two equal rolling seven-day periods, including quiet days. Call counts and costs per call help explain the change.
3. **Models** shows estimated API cost, workload fit and pricing. List prices cover fresh input, cached input and output per million tokens.
4. **Performance** compares cache reuse after model or effort changes, wait for the first token, generation speed, work per message and steps without recorded errors.
5. **Limits** shows reference allowances, observed medians, estimated remaining value and confidence in the saved checks. Compare your estimated 30-day API value with the reference plan or your optional personal bill.

**Advanced** in the header opens check notes, saved notices, timings by model, estimation methods, plus the readings behind the limit estimates. Choose any tab to return.

### Reading the estimates

- **Quota** comes from the CLI. Each pool has its own 5-hour and weekly meters. Dollars express estimated value at public API rates. They do not represent an invoice.
- **Forecasts** extend each meter’s observed rate of decrease across devices. They need at least two drops totaling one percentage point over at least 15 minutes for a 5-hour meter or 24 hours for a weekly meter. Resets, increases, incomplete readings and price changes break the comparison. A change in pace can change the result.
- **Daily targets** divide remaining weekly value by the fractional days until reset, rounded down to cents. For a final partial day the report shows the remaining amount, capped by the 5-hour balance when it resets at or after the weekly meter. The 5-hour meter can still stop a burst of work. Targets pause for pools with unpriced models or a repeated limit shift.
- **Spikes** compare the busiest of the latest seven calendar days to the preceding seven, requiring four active baseline days. Spend must at least double the median and exceed it by at least three median absolute deviations and one cent.
- **Model fit** estimates the cost of running the recent call count and busiest 5-hour burst at each model’s average cost, with at least ten calls and a full week of history. A potential saving reprices the same fresh, cached and output tokens between two models in the same pool with at least ten timed main-chat calls each. Quality, cache reuse and the calls needed for a task may differ.
- **Limit confidence** describes agreement with the reference at current prices. High needs at least five checks with 80% matching and the last three matching. Moderate needs at least three checks with 60% matching and the last two matching. A repeated shift warrants review even in a small sample.

Run `agy-watch status` for your latest saved summary or `agy usage` for a live check.

## Cloud Agents, Resets & Single Glitches

- **Use Antigravity and Cloud Agents normally** — no need to pause off-device work or track resets manually.
- **Resets** cleanly start a fresh comparison window without losing history.
- **Cloud Agents / other devices** drain live quota without writing phone logs; the tracker isolates those drops (even split across multiple small checks) so they don't skew your next normal comparison.
- **Unexpected mid-window quota increases** are treated calmly as early resets or adjustments, never as limit cuts.
- **Repeated shifts** (two or more consecutive comparable checks drifting in the same direction) trigger a review warning rather than reacting to a single noisy reading.

---

## Project Layout

- `check_usage.py` — Local Antigravity SQLite scanner, `agy usage --json` reader, and report orchestrator.
- `records.py` — Atomic file/CSV persistence, daily-total preservation, comparable interval math, Cloud Agent guard, verdict engine, and `FINDINGS.md` generator.
- `insights.py` — Weekly cost drivers, model-fit headroom analysis, and cache reuse diagnostics.
- `dashboard.py`, `style.css`, `mascot.svg` — Self-contained offline dashboard HTML, CSS, and crisp inline SVG chart renderers.
- `agy-watch` — Cross-platform CLI wrapper.
- `test_check_usage.py`, `test_records.py`, `test_dashboard.py` — Offline unit & regression test suite.
- `AGENTS.md` — Playbook and quality bar for AI assistants working on this repo.
- `index.html`, `examples/` — Real public sample dashboard, findings, and CSVs (hosted on GitHub Pages).

---

## Running Tests

```bash
python3 -B -m unittest -v
```

No live quota calls or network access required.

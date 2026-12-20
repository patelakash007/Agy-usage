# Agy-usage

A zero-dependency, offline-first, decision-focused usage and quota tracker for **Antigravity CLI** (`agy`), with a mobile-first **Color Sketchbook × Neobrutalism** HTML dashboard (5 core tabs + separate **Advanced** diagnostics view + `All` view, live quota dials & exhaustion forecasts, safe daily budgets, crisp inline SVG charts, automatic light/dark mode with a pure-CSS theme toggle, zero JavaScript, zero tables, zero collapsibles).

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

## What the Dashboard Shows (5 Tabs + `Advanced` & `All` Views)

1. **Overview** shows the latest quota readings, reset times, spending pace and forecasts. The workload check compares your busiest five hours and last seven days with each pool’s full allowances.
2. **Usage** shows daily totals, unusual spikes and a weekly comparison. The signed bars show how much each factor added to or subtracted from the estimated API value.
3. **Models** compares token, call and chat capacity. It also shows prices, token breakdowns, model usage and estimates for switching some work to another model.
4. **Performance** shows the cost of longer inputs, cache reuse after breaks or model switches, potential gains from better caching, generation speed, time to first token and tool reliability.
5. **Limits** tracks evidence for changes to the allowances, confidence in each reading, weekly headroom and subscription value at the current pace.

Choose **Advanced** in the header for individual allowance readings, saved notices, rolling peaks, anonymous chat sizes, speed and context trends, subagent usage, the complete model archive and daily history. **All** shows every section together.

Run `agy-watch status` for your latest saved summary or `agy usage` for a live check.

### How to read the estimates

**Does your workload fit?** After seven days of history, Overview compares the busiest five hours inside the last week and the entire week with their respective references. A share of 85% or more is marked near the limit. This is a visual cue for planning. Actual remaining quota comes from the CLI. Local windows can cross resets and exclude work done by Cloud Agents.

**Why did API value change?** Usage starts with the previous seven days and changes one factor at a time. It first applies the new call count, then the new model mix. Within each model it adjusts input size at the earlier cache rate, then cache reuse at the new input size, then thinking and reply tokens. New or dropped models contribute to the mix. The order affects how shared changes are split. The chart requires two full weeks with at least 10 timed, priced calls per week in that pool. Its unrounded contributions must add up to the total change.

**How much does longer context cost?** Performance groups priced calls by total input, including cached tokens. Each bar splits average API value into fresh input, cached input and output including thinking. Groups with at least 10 calls also show what 10 similar calls would use as a share of the five-hour reference. Models and tasks differ across groups, so these averages cannot predict the savings from restarting a particular chat.

### Other comparisons

- **Models** opens on a full week. Choose **5 hours** or **30 days** to change the estimate for both pools. The first three models in each pool have the most recorded calls. Use the checkbox to see every eligible model. Each model card also breaks down recorded tokens into fresh input, cached input, thinking and reply.
- **Token and call capacity** scales retained usage by the pool’s reference allowance divided by its API value. Estimates require at least 10 calls with known prices and omit groups with unknown prices. The 30-day figure scales a week by 30/7. Both quota windows can still constrain usage. Cached input counts each time it is read, so higher token totals can reflect repeated context.
- **Chat capacity** uses the median API value of at least three multi-turn main chats that each used only that model. Helper runs are excluded from the chat estimate. Token and call estimates include helpers, whose workloads may differ from yours.
- **Performance** compares current caching with one optimistic estimate of better reuse by Google. For the last seven days, it looks at consecutive dated calls in the same chat and pool after a complete cache miss or a model change. Extra reuse cannot exceed either the fresh input or the previous input length less tokens already cached. Each call keeps its own prices and output. Input lengths cannot establish identical content, so this is an upper bound for those calls. With no candidate overlap, only the current reading appears.
- **Limits** compares two full seven-day periods with at least 10 priced calls each. It holds the allowance constant and compares average API value per call. A change in task size, model or caching can affect this estimate independently of any change to the quota.
- **Advanced** compares main chats and subagents by API value, token volume, input reuse and value per call. The logs cannot establish how much the same task would have cost without helpers.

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
- `insights.py` — Quota exhaustion forecasts, safe daily budgets, spending-spike detection, weekly cost drivers, model-switching trade-offs, workload suitability, and performance/cache analytics.
- `dashboard.py`, `style.css`, `mascot.svg` — Self-contained offline Color Sketchbook × Neobrutalism HTML, CSS, and inline SVG chart renderers.
- `agy-watch` — Cross-platform CLI wrapper.
- `test_check_usage.py`, `test_records.py` — Offline unit & regression test suite.
- `AGENTS.md` — Playbook and quality bar for AI assistants working on this repo.
- `index.html`, `examples/` — Real public sample dashboard, findings, and CSVs (hosted on GitHub Pages).

---

## Running Tests

```bash
python3 -B -m unittest -v
```

No live quota calls or network access required.

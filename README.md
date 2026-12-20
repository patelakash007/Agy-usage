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
- `./agy-watch refresh --paid-inr 489` — show your subscription payment alongside the lifetime API value converted to INR (default `₹85/USD`; override with `--inr-per-usd`).
- `./agy-watch refresh --no-log --total-paid-inr 978` — replace 978 with the total you paid across **all retained usage** to estimate public API value per rupee. A single bill alone gives no ratio. Actual savings are unknown. Both payment options display amounts in the report, so omit them from `publish` to keep payments private.
- `./agy-watch refresh --no-log` — regenerate `report.html` without appending a new row to `history.csv`.
- `./agy-watch refresh --changelog` — also display the latest Antigravity CLI changelog headings.

---

## What the Dashboard Shows (5 Tabs + `Advanced` & `All` Views)

1. **Overview** shows what stands out today, your current quota readings, reset times, forecasts and safe daily budgets. The workload check compares local usage with each pool’s active allowances.
2. **Value** shows what your usage would cost at public API prices. Compare the cost of fresh input, cache reads, reasoning and replies. Estimate how many messages, calls and chats fit in each quota. The current message estimate divides the smaller remaining allowance by the typical API value of a linked message for that pool.
3. **Activity** shows what happened after you sent a message. Choose Day, 5-hour quota, Weekly quota or Lifetime. Explore linked model calls, tools, delegated work, errors, checkpoints and spending changes. Calls with retries or in interrupted runs count once in their combined value. Some of that work may have been useful.
4. **Models** ranks the three most used models by calls in active weekly quotas. Lifetime usage fills any empty positions. Each profile shows long-term costs, response times, reasoning and what happens as input grows.
5. **Changes** compares similar work across weekly quotas, looks at experiment assignments and CLI updates, and tracks allowance checks. An observed change cannot establish what Google intended or whether answers got better.

Choose **Advanced** for sample sizes, calculation rules, the timeline, recorded experiment sets, individual quota checks, anonymous chat sizes, every model and the daily ledger. **All** shows every section together.

### What the evidence means

- **Messages and calls.** One message can trigger many calls and tools. A direct link requires one main-chat input in the same recorded execution. Both the message and the work must fall in the selected period. Other activity stays in the totals. Helper costs are shown separately. A quota view omits steps without a clear pool.
- **Timing.** Tool runtime runs from recorded start to completion. The time between creation and start is separate. Thinking duration is available for only some responses. Missing measurements are shown as gaps. Timing intervals can overlap.
- **Similar work.** The tracker matches model and variant, assistant role, preceding action, chat stage, input size, break length and cache conditions. It drops the cache condition when measuring reuse. Speed comparisons also group replies by length. Time to first token uses six-hour local time bands. Task difficulty and semantic similarity remain unknown. It never needs your prompt text.
- **Comparisons.** Each group needs at least three observations per side. The tracker averages group medians using the smaller sample size as the weight for both sides. It needs a combined weight of ten and at least two chats per side. Highlights require at least three chats and two dates per side, two groups moving together, agreement across at least two thirds of groups and a shift of at least 20% or five percentage points for reuse. These thresholds control display only.
- **Repeat checks.** We recompute comparisons without the busiest chats and dates, with narrower input ranges and with one vote per chat within each group. Small shifts (under 10%, or under 2.5 percentage points for reuse) are marked steady unless measurement coverage shifted by 15 points or removing a busy chat or day reveals a large hidden shift. Larger shifts lose their highlight and show `Depends on sample` if any check lacks data, reverses or erases the difference, or cuts it by more than half, or if coverage shifted by 15 points or more. Advanced shows the weekly checks.
- **Experiment switches.** For the switch seen in the most distinct chats, we compare up to five calls on each side of the first such switch per chat. Each measure needs three chats. Where possible, we check the next five calls and what happens if the original assignment returns. Tasks can change at the same time. These observations cannot establish what an experiment did.
- **Experiments and versions.** Experiment numbers represent distinct sets ordered by first sighting for each model. The two most frequently observed sets are compared. They can overlap in time. The CLI version is known only at refresh. Version comparisons use the spans between first and last sightings of the latest two versions and skip the gap between them.
- **Change history.** Logged refreshes with a valid scan preserve aggregate observations in `archive/changes.json`. Repeated identical notices are suppressed. Previews with `--no-log` leave the file alone. Execution IDs, raw experiment IDs, prompts, replies, tool arguments and file contents are excluded from the change history and report.

Run `agy-watch status` for your latest saved summary or `agy usage` for a live check.

### How to read the estimates

**What does each period count?**

- **Day** counts calls from 12 AM on your device through the latest refresh. Each date in the daily charts starts at local midnight.
- **5-hour quota** and **Weekly quota** follow the resets reported by Google for each pool. The dashboard estimates the start by counting back five hours or seven days from that reset. It counts dated calls from that start through the refresh. The same call can count toward both limits. Keep the two amounts separate.
- **Lifetime** covers all retained local records, including calls without reliable timestamps.

The percentage left comes from Google. Local API value estimates what your recorded calls would cost at public prices. Cloud Agent activity and missing records can make these figures differ. If the reset is missing, stale or too far away, the dashboard leaves that cycle’s usage unavailable. A full pool with no reset is marked idle. Older CSV fields keep their original definitions for continuity.

**Why did API value change?** Activity compares the current weekly quota with the most recent earlier non-overlapping cycle recorded for that pool. For example, two days into this cycle, it uses only the first two days of the earlier cycle. Manual readings can skip cycles. The comparison waits until local history reaches the earlier start. Activity changes one factor at a time. It first applies the new call count, then the new model mix. Within each model it adjusts input size at the earlier cache rate, then cache reuse at the new input size, then thinking and reply tokens. New or dropped models contribute to the mix. The order affects how shared changes are split. The chart requires at least 10 timed, priced calls in each matched period for that pool. Its unrounded contributions must add up to the total change.

**How much does longer context cost?** Models groups priced calls by total input, including cached tokens. Each bar splits average API value into fresh input, cached input and output including thinking. Groups with at least 10 calls also show what 10 similar calls would use as a share of the five-hour reference. Models and tasks differ across groups, so these averages cannot predict the savings from restarting a particular chat.

### Other comparisons

- **Value** estimates capacity for one full **Weekly quota** or **5-hour quota**. The first three models in each pool have the most recorded calls. Use the checkbox to see every eligible model. Each model card also breaks down recorded tokens into fresh input, cached input, thinking and reply.
- **Token and call capacity** scales retained usage by the pool’s reference allowance divided by its API value. Estimates require at least 10 calls with known prices and omit groups with unknown prices. Both quota windows can still constrain usage. Cached input counts each time it is read, so higher token totals can reflect repeated context.
- **Message capacity** uses at least ten directly linked, priced messages in a single pool. Model estimates require that all direct calls use that model. Estimates exclude helper costs and use the median message value.
- **Chat capacity** uses the median API value of at least three multi-turn main chats that each used only that model. Helper runs are excluded from the chat estimate. Token and call estimates include helpers, whose workloads may differ from yours.
- **Value** compares current caching with one optimistic estimate of better reuse by Google. For each active weekly quota, it looks at consecutive dated calls in the same chat and pool after a complete cache miss or a model change. Extra reuse cannot exceed either the fresh input or the previous input length less tokens already cached. Each call keeps its own prices and output. Input lengths cannot establish identical content, so this is an upper bound for those calls. With no candidate overlap, only the current reading appears.
- **Changes** compares the matched portions of two weekly quota cycles with at least 10 priced calls each. It holds the allowance constant and compares average API value per call. A change in task size, model or caching can affect this estimate independently of any change to the quota.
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
- `observations.py` — Message attribution, workload matching, experiment sets, version spans and aggregate change history.
- `dashboard.py`, `report_views.py`, `style.css`, `mascot.svg` — Self-contained offline Color Sketchbook × Neobrutalism HTML, CSS, and inline SVG chart renderers.
- `agy-watch` — Cross-platform CLI wrapper.
- `test_check_usage.py`, `test_records.py`, `test_observations.py` — Offline unit & regression test suite.
- `AGENTS.md` — Playbook and quality bar for AI assistants working on this repo.
- `index.html`, `examples/` — Real public sample dashboard, findings, and CSVs (hosted on GitHub Pages).

---

## Running Tests

```bash
python3 -B -m unittest -v
```

No live quota calls or network access required.

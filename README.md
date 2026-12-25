# Agy-usage

A simple, private, offline-first usage and quota dashboard for **Antigravity CLI** (`agy`), built by a curious non-coder on Android Termux to get straight answers to four everyday questions:

- **Will my quota last?** See your live 5-hour and weekly limits, exact reset times, pace forecasts, and safe daily budgets.
- **Am I getting my money's worth?** Compare your real usage against public API list prices (and optionally what you paid in INR) and see how many messages, calls, and chats fit in a quota.
- **Where is my budget going?** See what happens after you send a message — fresh input, prompt caching (compared against your own overall average), hidden thinking, replies, tools, and helper agents.
- **Did anything change?** Track weekly shifts, CLI updates, model behavior, and quota limits over time.

Built as a mobile-first **Color Sketchbook × Neobrutalism** HTML dashboard (6 clean tabs: **Home**, **Quota**, **Value**, **Usage**, **Models**, **Changes**, pure-CSS light/dark toggle, crisp inline SVG charts, GitHub-style activity calendar, zero JavaScript, zero tables, zero collapsibles).

- **Pure Python standard library** — zero `pip` installs, zero tokens spent, runs on Android Termux, Linux, and macOS. Windows isn't supported (file locking uses `fcntl`).
- **Manual only** — nothing runs in the background; runs only when you call `agy-watch refresh`.
- **Privacy-safe** — reads local Antigravity SQLite usage counts and `agy usage --json`; never stores prompts, replies, tool arguments, or conversation text.
- **Model-neutral** — measures every model against public API list prices with no hardcoded favorites or hidden multipliers.

---

## Live Demo & Public Samples

> **Live interactive dashboard:** [patelakash007.github.io/Agy-usage](https://patelakash007.github.io/Agy-usage/) (`index.html`)
>
> **Plain-language project guide:** [What the dashboard shows](README.md#what-the-dashboard-shows) — what Agy-usage measures and how to read its answers.
>
> Public aggregate data samples from Android Termux live in [`examples/`](examples/):
> [`examples/FINDINGS.md`](examples/FINDINGS.md) · [`examples/history.csv`](examples/history.csv) · [`examples/daily_history.csv`](examples/daily_history.csv) · [`examples/cap_history.csv`](examples/cap_history.csv)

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
| `./agy-watch refresh` | Checks live quota, scans local Antigravity logs, and updates `report.html`, `FINDINGS.md`, and CSVs |
| `./agy-watch publish` | Runs `refresh`, updates the single live dashboard (`index.html`) and public aggregate samples in `examples/`, commits only those public files, and pushes `main` to update GitHub Pages. It leaves local notes out of public findings and refuses payment flags (`--paid-inr`, `--total-paid-inr`), `--no-log`, and any branch other than `main` |
| `./agy-watch open` | Opens `report.html` in your browser (`termux-open` on Android, `open` on macOS, `xdg-open` on Linux) |

Optional refresh flags:
- `./agy-watch refresh --paid-inr 489` — show your subscription payment alongside lifetime API value in INR (default `₹85/USD`; override with `--inr-per-usd`).
- `./agy-watch refresh --no-log --total-paid-inr 978` — pass the total you paid across your retained history to show API value per rupee. *(Leave payment flags off `publish` so your payment amounts stay private.)*
- `./agy-watch refresh --no-log` — regenerate `report.html` without adding a new row to `history.csv`.
- `./agy-watch refresh --changelog` — also show the latest Antigravity CLI changelog headings.
- `./agy-watch refresh --baseline 2026-12-25` — compare new comparable cap checks from that date onward against your earlier baseline to spot quota buffs or nerfs (and track same-reset-time bonus quota refills automatically).
- `./agy-watch refresh --no-cache` — force a full rescan of all local conversation DBs instead of reusing the incremental scan cache.

---

## What the Dashboard Shows

1. **Home** — What needs attention, how much quota remains, and how today compares with yesterday at the same time.
2. **Quota** — Separate 5-hour and weekly forecasts, reset times, budgets, historical limits and their ratio, same-reset-time bonus refills, and buff/nerf checks against your baseline. If the CLI returns only some meters, the report shows those readings and pauses forecasts, logging of quota readings and publication.
3. **Value** — API-equivalent receipts, recent caching compared against your own overall average, input reuse after breaks and switches, and how token shares compare with costs.
4. **Usage** — Select Day, 5-hour quota, Weekly quota, Month or Plan, and Lifetime. Compare calls, messages, tools, tokens and costs, view your GitHub-style activity calendar and streaks, and see the busiest and quietest days in your records.
5. **Models** — The top three by active weekly calls, with lifetime rankings filling gaps. Compare daily speed, wait time, reasoning, reply length, cache reuse, tool mix and how your workload fits each model.
6. **Changes** — Compare similar work across weekly quotas, see CLI updates, and review allowance and bonus-refill changes.

Detailed logs and raw history stay cleanly in `history.csv`, `daily_history.csv`, `cap_history.csv`, `FINDINGS.md`, and `archive/` for deeper checks without cluttering the phone dashboard.

---

## How Periods & Quota Checks Work

- **Day** runs from 12 AM local time through your latest refresh.
- **5-hour quota** and **Weekly quota** follow the reset times reported by Google for each pool (Gemini and Claude & GPT), counting back 5 hours or 7 days from each reset.
- **Lifetime** covers all retained local records on your device.
- **Resets & Cloud Agents:** Quota resets start fresh windows automatically without losing history, and off-device / Cloud Agent usage is isolated so it doesn't skew your local checks.

---

## Reading the daily changes

Home explains the biggest contributors to the change in API value since yesterday at the same local time. The two largest effects can offset each other. The full change also includes call count, model mix, input size, cache reuse, reasoning and replies.

Models has separate controls for Today, Trends, Tools and Capacity when data is available. A slower generation rate can coexist with a similar total time per message. The report measures these separately. Printing shows every model panel.

## Private subscription history

By default the report shows this calendar month. For exact billing periods, create `plans.csv` alongside `agy-watch`. Each row uses inclusive local dates. Leave the payment blank to show usage only. These dates and amounts are examples.

```csv
start,end,paid_inr,transition
2026-01-10,2026-02-09,500,yes
2026-02-10,2026-03-09,,no
```

The optional `transition` column accepts `yes` to set the final day aside if the expiry time is unknown. That day stays in daily and lifetime usage and has a separate receipt. Leave it blank or use `no` to count the entire final day. When you know the cutoff time on a switch day, `start` or `end` also accepts a local timestamp such as `2026-02-09 03:00` (with `transition` set to `no`); any calls in a gap between paid plans appear in a separate between-plans card. Existing three-column files still work.

Changes compares consecutive plans on matching days since purchase, skipping missing days before the first local record and matching the cutoff time for a day in progress. It compares API value and the three most-used shared models by later call count. Different work can change these measurements.

Run `./agy-watch refresh --no-log` to preview. Value shows a receipt for each period. Usage shows the active plan, or the current calendar month if no plan covers today. Dates must not overlap. The private file is ignored by Git and skipped during publish.

Potential value scales each pool’s historical weekly reference by the number of days divided by seven. Google does not provide a monthly meter here. The comparison uses retained, dated phone records and current list prices. It cannot measure Google’s actual subsidy.

## Publishing with a missing meter

`./agy-watch publish` requires all quota meters. With `./agy-watch publish --preview-if-incomplete`, a partial reading updates only `examples/preview.html`, leaving the complete demo and its CSVs intact. With complete meters both commands update the regular demo. Neither publishes an offline or unrecognised reading. Publishing renders a separate public copy so the local report keeps its private receipts.

## Project Layout

- `check_usage.py` — Local Antigravity SQLite scanner (with incremental per-DB cache in `archive/scan_cache.json`), parallel `agy usage --json` reader, and report orchestrator.
- `records.py` — Safe CSV persistence, comparable quota checks, bonus-refill and baseline buff/nerf detection, Cloud Agent guard, and `FINDINGS.md` generator.
- `insights.py` — Quota forecasts, safe daily budgets, spending drivers, model comparisons, and cache analytics.
- `daily.py`, `answers.py` — Daily comparisons, model trends, tool shares, workload estimates and subscription receipts.
- `observations.py` — Message linking, workload matching, experiment/version tracking, and change history (`archive/changes.json`).
- `dashboard.py`, `report_views.py`, `style.css`, `mascot.svg` — Offline HTML, CSS, and inline SVG chart renderers.
- `agy-watch` — Cross-platform CLI wrapper.
- `test_check_usage.py`, `test_records.py`, `test_observations.py`, `test_daily.py` — Offline unit & regression test suite, including a fake-database scan of the real Antigravity schema.
- `AGENTS.md` — Playbook for AI assistants working on this repo.
- `index.html`, `examples/` — Single live GitHub Pages dashboard (`index.html`) plus sanitized public findings and CSVs (`examples/`).

---

## Running Tests

```bash
python3 -B -m unittest -v
```

No live quota calls or network access required.

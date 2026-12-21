# Agy-usage

A simple, private, offline-first usage and quota dashboard for **Antigravity CLI** (`agy`), built by a curious non-coder on Android Termux to get straight answers to four everyday questions:

- **Will my quota last?** See your live 5-hour and weekly limits, exact reset times, pace forecasts, and safe daily budgets.
- **Am I getting my money's worth?** Compare your real usage against public API list prices (and optionally what you paid in INR) and see how many messages, calls, and chats fit in a quota.
- **Where is my budget going?** See what happens after you send a message — fresh input, prompt caching savings, hidden thinking, replies, tools, and helper agents.
- **Did anything change?** Track weekly shifts, CLI updates, model behavior, and quota limits over time.

Built as a mobile-first **Color Sketchbook × Neobrutalism** HTML dashboard (5 core tabs + **Advanced** + **All**, pure-CSS light/dark toggle, crisp inline SVG charts, zero JavaScript, zero tables, zero collapsibles).

- **Pure Python standard library** — zero `pip` installs, zero tokens spent, runs on Android Termux, Linux, and macOS. Windows isn't supported (file locking uses `fcntl`).
- **Manual only** — nothing runs in the background; runs only when you call `agy-watch refresh`.
- **Privacy-safe** — reads local Antigravity SQLite usage counts and `agy usage --json`; never stores prompts, replies, tool arguments, or conversation text.
- **Model-neutral** — measures every model against public API list prices with no hardcoded favorites or hidden multipliers.

---

## Live Demo & Public Samples

> **Live interactive demo:** [patelakash007.github.io/Agy-usage](https://patelakash007.github.io/Agy-usage/)
>
> **Plain-language project guide:** [explainer.html](explainer.html) — what Agy-usage measures, how it works, and what the dashboard shows.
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
| `./agy-watch refresh` | Checks live quota, scans local Antigravity logs, and updates `report.html`, `FINDINGS.md`, and CSVs |
| `./agy-watch publish` | Runs `refresh`, copies the fresh snapshot into `examples/`, commits only `examples/`, and pushes `main` to update GitHub Pages. It refuses payment flags (`--paid-inr`, `--total-paid-inr`), `--no-log`, and any branch other than `main` |
| `./agy-watch open` | Opens `report.html` in your browser (`termux-open` on Android, `open` on macOS, `xdg-open` on Linux) |

Optional refresh flags:
- `./agy-watch refresh --paid-inr 489` — show your subscription payment alongside lifetime API value in INR (default `₹85/USD`; override with `--inr-per-usd`).
- `./agy-watch refresh --no-log --total-paid-inr 978` — pass the total you paid across your retained history to show API value per rupee. *(Leave payment flags off `publish` so your payment amounts stay private.)*
- `./agy-watch refresh --no-log` — regenerate `report.html` without adding a new row to `history.csv`.
- `./agy-watch refresh --changelog` — also show the latest Antigravity CLI changelog headings.

---

## What the Dashboard Shows (5 Tabs + `Advanced` & `All`)

1. **Overview** — What stands out today, live remaining 5-hour and weekly quota, reset times, exhaustion forecasts, safe daily budgets, and how local usage lines up with each quota pool.
2. **Value** — What your usage would cost at public API prices, how much prompt caching saved you (plus what better caching could save), token cost breakdown (fresh input, cache reads, thinking, replies), and how many messages, calls, and chats fit in a quota.
3. **Activity** — What happened after you sent a message across **Day**, **5-hour quota**, **Weekly quota**, or **Lifetime**: model calls, tools, helper subagents, errors, and why weekly spend went up or down.
4. **Models** — Profiles for your three most-used models in active weekly quotas: costs, speed, thinking usage, and how cost scales as chats get longer.
5. **Changes** — Compares similar work across weekly quotas, tracks CLI updates and experiment sets, and logs allowance checks over time.

Open **Advanced** for full details (sample sizes, timeline, experiment sets, individual quota checks, anonymous chat sizes, every model, and the daily ledger), or **All** to view every section on one page.

---

## How Periods & Quota Checks Work

- **Day** runs from 12 AM local time through your latest refresh.
- **5-hour quota** and **Weekly quota** follow the reset times reported by Google for each pool (Gemini and Claude & GPT), counting back 5 hours or 7 days from each reset.
- **Lifetime** covers all retained local records on your device.
- **Resets & Cloud Agents:** Quota resets start fresh windows automatically without losing history, and off-device / Cloud Agent usage is isolated so it doesn't skew your local checks.

---

## Project Layout

- `check_usage.py` — Local Antigravity SQLite scanner, `agy usage --json` reader, and report orchestrator.
- `records.py` — Safe CSV persistence, comparable quota checks, Cloud Agent guard, and `FINDINGS.md` generator.
- `insights.py` — Quota forecasts, safe daily budgets, spending drivers, model comparisons, and cache analytics.
- `observations.py` — Message linking, workload matching, experiment/version tracking, and change history (`archive/changes.json`).
- `dashboard.py`, `report_views.py`, `style.css`, `mascot.svg` — Offline HTML, CSS, and inline SVG chart renderers.
- `agy-watch` — Cross-platform CLI wrapper.
- `test_check_usage.py`, `test_records.py`, `test_observations.py` — Offline unit & regression test suite, including a fake-database scan of the real Antigravity schema.
- `AGENTS.md` — Playbook for AI assistants working on this repo.
- `index.html`, `examples/` — Public sample dashboard, findings, and CSVs (hosted on GitHub Pages).

---

## Running Tests

```bash
python3 -B -m unittest -v
```

No live quota calls or network access required.

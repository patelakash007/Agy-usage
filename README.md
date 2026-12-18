# Agy-usage

A zero-dependency, offline-first usage, quota, cache, and API-value tracker for **Antigravity CLI** (`agy`), with a mobile-first **Precision Telemetry** HTML dashboard (above-the-fold KPI strip, live quota first, crisp inline SVG charts, single-row scrollable pure-CSS tabs + `All` view, automatic light + OLED dark mode with a pure-CSS theme toggle, zero JavaScript).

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

## What the Dashboard Shows (7 Tabs + `All` View)

1. **Overview** — One-screen health check: live status banner, **4-tile at-a-glance KPI strip** (lowest live quota, last 7 days, 30-day pace, input cache hit), **live quota left** first (`%` remaining + reset timers), last 7 days API value + daily paired bars, 30-day pace & cache savings, **all-time tokens processed** (cached / fresh / thinking / reply mix), recent peak pace vs. limits, most-used model snapshot, plus expandable peaks and cumulative value charts.
2. **Week** — Prior 7 days vs. last 7 days side-by-side (highlighting single-chat spikes in yellow), same-model week-over-week metrics, plus all-time 24-hour rhythm, Mon–Sun rhythm, and main chats vs. subagents split.
3. **Models** — How many typical, heavy, and marathon chats fit in your 5h & weekly limits, anonymous top-5 biggest chats, model spend donut, thinking vs. visible output split, single-model workload simulation, and full per-model table.
4. **Cache** — Cache hit donut, higher-cache what-if scenarios, where fresh input came from, chat context depth, token volume vs. real cost split, daily spend + cache trend chart, and cost per 1M tokens over time.
5. **Speed** — Median start wait (TTFT), output speed (`tok/s`), full turn time, model speed race, daily speed/TTFT trend, and how chat context size affects start wait.
6. **Tools** — Tools per AI turn, turns & tools per message, step reliability, step breakdown bar, tool intensity by model, and daily tools/turn trend.
7. **Limits** — What your plan gives in observed API-equivalent allowance (5h, weekly, 30-day), subsidisation & monthly headroom, pool verification charts with typical medians, and grouped saved notices.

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
- `dashboard.py`, `style.css`, `mascot.svg` — Self-contained offline Precision Telemetry HTML, CSS, and crisp inline SVG chart renderers.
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

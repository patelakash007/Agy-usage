# Agy-usage

A zero-dependency, offline-first usage, quota, cache, and API-value tracker for **Antigravity CLI** (`agy`), with a mobile-first **Neobrutalism Bento** HTML dashboard (pure-CSS tabs + `All` view, automatic light + dark mode, zero JavaScript).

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

1. **01 · Overview** — Calm top limit-status verdict (live quota is checked behind the scenes whenever you run `agy-watch refresh`; use `agy-watch status` in your terminal for live `%` left), 4 Bento headline cards (API-equivalent value, 30-day pace, verified limits `$30/5h · $120/wk` Gemini / `~$2.22/5h · ~$4.45/wk` Claude & GPT, and input cache stretch), and a **cumulative API value vs. `$20/mo` plan curve** (with break-even dot and peak value tag).
2. **02 · Week** — Visual side-by-side **7-day vs. prior-7-day** comparison cards (spend bars, `%` delta badge, calls, avg/call, cache shift), a collapsible model-shifts table, a **day/night color-coded 24-hour rhythm chart**, a **Mon–Sun average day-of-week chart**, and a **Main chats vs. subagents** spend split.
3. **03 · Models** — **"How many chats fit in one limit?"** tiles (typical, heavy, and biggest Gemini chats per 5h & weekly cap), an anonymous **Top 5 biggest chats** leaderboard (zero chat titles saved), a **model spend-share donut + ranked bars**, **thinking vs. visible output `%` bars**, pace headroom bars with a **`100%` weekly limit marker line**, and 2 consolidated collapsible model tables.
4. **04 · Cache** — **Cache-hit donut gauge** + **realistic Cache Upside ladder** (current average vs. `96%`, `98%`, and future `99%` caching), a **where uncached input comes from** breakdown bar, a **chat depth (context size)** breakdown, tokens `%` vs. real cost `%` bars, a **no-scroll dual Daily Spend + Cache `%` trend chart** with compact daily summary + single `Daily totals` table, and a **Cost per 1M tokens efficiency chart**.
5. **05 · Speed** — Median **TTFT (wait to start)**, **streaming speed (`tok/s`)**, and **full turn time**, a **Model speed race** comparing every model side by side, a **Speed & wait time over time** dual-axis trend chart (tracked on your top model so model switches don't fake changes), and a **Context size vs. start time** breakdown (plus cached vs. cold TTFT).
6. **06 · Tools** — **Tools per AI turn**, **agentic work per message** (prompts → AI turns → tool actions), **step reliability `%`** and median tool duration, **Tool calls per turn by model**, and a **Tool intensity over time** chart to spot if future models become more tool-efficient.
7. **07 · Limits** — Bold Neobrutalism **5-hour and weekly limit history charts** with shaded `±15%` stability bands and reference pills, saved notices, and plain-English reading notes.

---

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
- `dashboard.py`, `style.css`, `mascot.svg` — Self-contained offline Neobrutalism HTML, CSS, and inline SVG chart renderers.
- `agy-watch` — Cross-platform CLI wrapper.
- `test_check_usage.py`, `test_records.py` — Offline unit & regression test suite (`39` tests).
- `AGENTS.md` — Playbook and quality bar for AI assistants working on this repo.
- `index.html`, `examples/` — Real public sample dashboard, findings, and CSVs (hosted on GitHub Pages).

---

## Running Tests

```bash
python3 -B -m unittest -v
```

No live quota calls or network access required.

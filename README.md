# Agy-usage

A zero-dependency, offline-first usage, quota, cache, and API-value tracker for **Antigravity CLI** (`agy`), with a mobile-first **Neobrutalism** HTML dashboard (automatic light + dark mode).

- **Pure Python standard library** — zero `pip` installs, zero tokens spent, runs on Android Termux, Linux, and macOS.
- **Manual only** — nothing runs in the background; runs only when you call `agy-watch refresh`.
- **Privacy-safe** — reads local Antigravity SQLite usage counts and `agy usage --json`; never stores prompts, replies, or conversation text.
- **Model-neutral & honest** — measures every model against public API list prices without hardcoded favorites or hidden multiplier assumptions.

---

## Preview (Mobile Light & Dark Mode)

<p align="center">
  <img src="examples/preview-light.png" alt="Antigravity Neobrutalism Dashboard — Light Mode" width="320" />
  &nbsp;&nbsp;
  <img src="examples/preview-dark.png" alt="Antigravity Neobrutalism Dashboard — Dark Mode" width="320" />
</p>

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

## What the Dashboard Shows (5 Sections)

1. **01 · Quota left** — Live 5-hour and weekly remaining quota for Gemini (`$30/5h · $120/wk`) and Claude & GPT (`~$2.22/5h · ~$4.45/wk`), calm top status verdict, and recent 5h / 7d / 30d pace cards.
2. **02 · What changed and why?** — Plain-English 7-day vs. prior-7-day cost breakdown (call volume, avg cost/call, cache shift), notable model shifts, and a **24-hour local activity rhythm chart** (peak hour + daytime vs. late-night split).
3. **03 · Will my usual pace fit?** — Headroom bars for your most-used models against your real weekly pace and busiest 5-hour bursts, a **model spend-share bar**, **thinking vs. visible output `%` bars**, and collapsible full model tables.
4. **04 · Value and cache** — Lifetime tokens, **SVG cache-hit donut gauge** + without-cache vs. paid cost bars, tokens `%` vs. cost `%` comparison, `0–100%` cache scenarios, break/switch cache reuse stats, **16-day daily pace bar chart** (with daily cache `%`), and a **cumulative API value vs. `$20/mo` plan SVG curve**.
5. **05 · Limit history** — 5-hour and weekly implied limit trend charts across comparable phone-only intervals, recent checks, and saved notices.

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
- `test_check_usage.py`, `test_records.py` — Offline unit & regression test suite (`32` tests).
- `AGENTS.md` — Playbook and quality bar for AI assistants working on this repo.
- `index.html`, `examples/` — Real public sample dashboard, findings, CSVs, and phone screenshots (hosted on GitHub Pages).

---

## Running Tests

```bash
python3 -B -m unittest -v
```

No live quota calls or network access required.

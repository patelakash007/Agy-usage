# Agy-usage

A zero-dependency, offline-first usage, quota, cache, and API-value tracker for **Antigravity CLI** (`agy`), with a mobile-first **Sketchbook Neobrutalism Bento** HTML dashboard (colorful hand-drawn cards & pencil-sketched charts, pure-CSS tabs + `All` view, automatic light + dark mode, zero JavaScript).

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

1. **Overview** explains what drove the last seven days of API value. Paired bars compare seven 24-hour periods ending at the refresh time with the previous week. The report highlights concentrated usage, the effect of a single chat, and changes in your most-used model. Compare your busiest five hours within the week and your seven-day total with each pool's reference limits. Rolling periods can cross resets, so live quota can differ. The 30-day pace and lifetime cache savings are estimates at API prices. Expand the history panels for all-time peaks and cumulative value.
2. **Week** compares the last seven days with the previous seven. A yellow segment highlights a main chat that contributed at least a quarter of a meaningful change (at least 3% and one cent). The comparison removes that same chat from both weeks and leaves helper activity in the remaining totals. Compare each model's speed, wait, tool use, cost and tokens alongside your daily and hourly patterns.
3. **Models** shows where your API value went, thinking versus visible output, and how your pace might fit each model. The anonymous top five show elapsed time including breaks, total value and the most expensive rolling five hours in each chat's main pool.
4. **Cache** shows when fresh input appeared and how much caching might change API value. After switches and zero-cache follow-ups, the reuse estimate counts at most the previous input size minus existing cache hits, capped at the current fresh input. Token counts can't prove the text matched. The 96%, 98% and 99% scenarios are hypothetical. Daily charts compare spending, cache hits and cost per million tokens.
5. **Speed** compares median wait before the first token, output tokens per second and full turn time. Speed and full turn time require a valid generation duration and at least 20 output tokens. The race ranks up to eight frequently used models. The trend and context charts focus on one model when enough data is available.
6. **Tools** shows actions per turn, work per message, recorded step errors and tool duration. Task complexity affects these numbers. The Week tab compares timing and tool use only when each week has at least ten qualifying samples for that metric.
7. **Limits** shows what your plan gives in observed API-equivalent value across 5-hour, weekly and 30-day allowances (`~$533/mo` combined), compares plan price against your 30-day pace and monthly ceiling (including subsidisation and allowance headroom), and verifies each pool's saved estimates against reference limits with match counts, typical medians and grouped notices.

Run `agy-watch status` for the last saved quota or `agy usage` for the live reading.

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
- `dashboard.py`, `style.css`, `mascot.svg` — Self-contained offline Refined Neobrutalism HTML, CSS, and inline SVG chart renderers.
- `agy-watch` — Cross-platform CLI wrapper.
- `test_check_usage.py`, `test_records.py` — Offline unit & regression test suite (`53` tests).
- `AGENTS.md` — Playbook and quality bar for AI assistants working on this repo.
- `index.html`, `examples/` — Real public sample dashboard, findings, and CSVs (hosted on GitHub Pages).

---

## Running Tests

```bash
python3 -B -m unittest -v
```

No live quota calls or network access required.

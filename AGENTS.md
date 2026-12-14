# AGENTS.md — Playbook for AI Assistants Working on `Agy-usage`

Read this file before changing any code, copy, or design in this repository.

---

## 1. Story, Owner & Quality Bar

- **Who built this:** A curious **non-coder on Android Termux** who uses Antigravity CLI (and other AI coding assistants) directly to build, refresh, test, and evolve this tracker.
- **Why it exists:** Built out of genuine curiosity to see and understand real numbers — tokens, prompt caching, 5-hour & weekly quota math, API-equivalent value vs. subscription cost, and whether limits or hidden model weights quietly change over time.
- **Core mindset:** *"Prove it with real local data, don't guess."*
- **How to talk to the user:** Plain, friendly English. Explain *what* changed and *why* it matters in everyday words — avoid jargon dumps or dense formulas.
- **Visual-first bar:** The owner genuinely enjoys **rich, bold Neobrutalist visuals** — gauges, donut rings, stacked bars, SVG curves, percentages, and pill badges — for insights and analysis. Whenever adding or improving an insight, prefer a crisp mobile-friendly visual + a short plain-English takeaway over walls of text or raw tables.
- **Keep it focused ("don't overdo it"):** No background daemons, no per-chat cost trackers, no confidence ratings, no external dependencies, and no bloated complexity.

---

## 2. Hard Non-Negotiable Rules

1. **Manual only:** Never add cron jobs, background monitors, or auto-refresh loops. Everything runs only when the user runs `agy-watch refresh` (or asks an AI to run it).
2. **Zero external dependencies & offline HTML:** Pure Python 3 standard library only. All CSS, SVG mascots, and inline SVG charts must stay embedded in `report.html` with zero CDN/external font/script requests.
3. **Privacy-first:** Never store prompts, model replies, conversation titles, or chat transcripts anywhere in CSVs, `FINDINGS.md`, `report.html`, or `examples/`.
4. **100% model-neutral:** Never hardcode favorite/preferred models or bias charts/summaries toward any model. Always rank models automatically from actual observed usage (spend/calls).
5. **Public API list prices only (never hardcode traps):**
   - Measure every model using official public API list prices (`MODEL_PRICES` in `check_usage.py`).
   - Do **not** hardcode undocumented server-side multipliers ("traps" such as an observed 3× drain or cache-write surcharge) or temporary promos into the math — those can change anytime, and keeping the official API ruler honest exposes changes automatically.
   - When Antigravity introduces a new model, flag it calmly as unpriced; when the user asks, look up its official public API price and add it cleanly.
6. **Preserve user history & personal notes:**
   - Never overwrite or discard saved `history.csv`, `daily_history.csv`, `cap_history.csv`, or `archive/` records.
   - Always preserve personal notes below `<!-- end automatic summary -->` in `FINDINGS.md`.
   - Keep `daily_history.csv` monotonic (retain earlier, more complete daily totals if old chats are deleted).
7. **Calm quota math (Cloud Agents, resets & single glitches):**
   - The user uses Cloud Agents and other devices normally without pausing anything.
   - Off-device meter drops (zero or disproportionately tiny local phone spend, whether in one jump or split across several small checks) reset the comparison anchor (`records._off_device` + `records.intervals`) so they never skew the next normal phone comparison — while still allowing genuine delayed meter catch-up and real limit cuts to accumulate.
   - Mid-window quota increases inside the same reset window are treated calmly as early resets or adjustments, never as limit cuts.
   - Only **repeated same-direction shifts** (`>= 2` consecutive comparable intervals) trigger a review warning (`warn`); isolated mismatches stay calm (`info`).
   - Never double-count unkeyed calls (calls without a response ID) between `gen_metadata` and `steps.metadata` in `scan_all_calls()`.

---

## 3. UI & Design Rules (Neobrutalism, Mobile-First)

- **Preserve the 5-section layout:**
  `01 Quota left` → `02 What changed and why?` → `03 Will my usual pace fit?` → `04 Value and cache` → `05 Limit history`
- **Flat structure:** Never nest `<details>` inside `<details>` (`max_nesting <= 1`).
- **Neobrutalism aesthetic:** Bold `2px–2.5px` `--line` borders, crisp offset shadows, segmented quota bars, inline SVG charts with `viewBox` (responsive from `320px` to `1080px`), and automatic light + dark mode (`@media (prefers-color-scheme: dark)`).
- **Color rule:** Colors denote **sections and metric categories**, never preference for or against specific models.
- **Phone-first QA:** After any CSS/HTML/chart edit, visually check narrow phone widths (`320px` and `390px`) in both light and dark mode — make sure big numbers never wrap mid-number and the sticky nav never lets scrolled cards bleed behind it.

---

## 4. Token-Efficient Model Retesting (When Asked)

If the user ever asks to recheck live quota caps or hidden model weights:
- **Never run long multi-turn benchmarks** unless explicitly requested.
- Because `agy usage --json` reports 16-digit float precision, **1 single short `"OK"` prompt run sequentially per model** (sleeping ~6–8s before the first quota read to avoid parent-turn flush bleed) measures exact 5h & weekly caps using `<1%` of Gemini 5h quota total.

---

## 5. Repo Structure & Public GitHub Pages Demo

| File | Responsibility |
| --- | --- |
| `check_usage.py` | Local Antigravity SQLite scanner, `agy usage --json` live reader, window comparison notes, and report orchestrator |
| `records.py` | Atomic writes, `daily_history.csv` preservation, comparable `intervals()` + `_off_device()` guard, `verdict()`, `trend_html()`, `FINDINGS.md` |
| `insights.py` | Plain-English weekly drivers, model-fit headroom analysis, and cache reuse diagnostics |
| `dashboard.py`, `style.css`, `mascot.svg` | Offline Neobrutalism HTML layout, responsive CSS, rocket SVG, and inline SVG/CSS charts |
| `agy-watch` | Cross-platform shell shortcut (`status`, `refresh`, `open`) for Android Termux, Linux, and macOS |
| `test_check_usage.py`, `test_records.py` | Offline unit & regression test suite (`32` tests) |
| `index.html`, `examples/` | Public live showcase (`report.html`, `FINDINGS.md`, CSVs, light/dark phone PNGs) served at `https://patelakash007.github.io/Agy-usage/` |

- **Local runtime files (gitignored):** `/history.csv`, `/daily_history.csv`, `/cap_history.csv`, `/report.html`, `/FINDINGS.md`, and `/archive/` stay local on the user's device so cloning starts clean for others.
- **Updating the live demo (`examples/`):** Run `agy-watch publish` (refreshes local data, copies only the 5 snapshot files into `examples/`, commits with `--only` so uncommitted code edits are never pushed by accident, and pushes to GitHub Pages). Always verify zero secrets or chat text before publishing.

---

## 6. Verification Checklist Before Committing

```bash
# 1. Syntax & offline unit tests (0 tokens used, must pass 100%)
python3 -B -m py_compile check_usage.py records.py insights.py dashboard.py
python3 -B -m unittest -v

# 2. Verify saved cap_history.csv compatibility (when touching interval math)
python3 -B -c '
import csv, records
hist = list(csv.DictReader(open("history.csv")))
saved = list(csv.DictReader(open("cap_history.csv")))
assert [{k: str(v) for k, v in p.items()} for p in records.comparisons(hist)] == saved
print("OK:", len(saved), "saved comparisons identical")
'

# 3. Verify zero nested <details> in report.html
python3 -B -c '
import pathlib, re
txt = pathlib.Path("report.html").read_text()
d = m = 0
for x in re.finditer(r"<(/?)details\b", txt):
    d += -1 if x.group(1) else 1
    m = max(m, d)
assert m <= 1, f"Nested details detected: depth={m}"
print("OK: max details depth =", m)
'
```

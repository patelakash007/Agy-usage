# AGENTS.md — Playbook for AI Assistants Working on `Agy-usage`

Read this file before changing any code, copy, or design in this repository.

---

## 1. Who This Project Is For & Core Intent

- The owner is a **non-coder using Android Termux** who wants clear, honest, plain-English answers about **Antigravity CLI (`agy`)** usage:
  1. How much quota is left (5-hour and weekly) and when it resets?
  2. What changed this week and why?
  3. Will my usual pace fit my most-used models?
  4. How much API-equivalent value and cache stretch am I getting vs. `$20/mo` (or an INR bill)?
  5. Have real subscription limits changed over time?
- **Communication & UI tone:** Plain English, calm, direct, mobile-first. Never overwhelm the user with dense math, raw formulas, or false-alarm warnings.
- **No feature bloat ("don't overdo it"):** Keep the tracker lightweight, focused, and easy to maintain. Do **not** add background daemons, per-chat cost trackers, confidence scores, or external dependencies.

---

## 2. Hard Non-Negotiable Rules

1. **Manual only:** Never add cron jobs, background monitors, or auto-refresh loops. Everything runs only when the user runs `agy-watch refresh` (or `check_usage.py`).
2. **Zero external dependencies & offline HTML:** Pure Python 3 standard library only (`check_usage.py`, `records.py`, `insights.py`, `dashboard.py`). All CSS, SVG mascots, and charts must stay embedded in `report.html` with zero CDN/external font/script requests.
3. **Privacy-first:** Never store prompts, model replies, conversation titles, or individual chat transcripts in CSVs, `FINDINGS.md`, `report.html`, or `examples/`.
4. **100% model-neutral:** Never hardcode favorite/preferred models or bias charts/summaries toward any specific model. Always auto-select top models from actual observed usage (spend/calls).
5. **Measure with official public API prices only:**
   - Do **not** hardcode undocumented server-side multipliers ("traps" like `gemini-4-carbon`'s observed 3× drain or `3P` cache-write fees) or temporary promo boosts into the pricing math.
   - Public API list prices are the fixed ruler so the tracker exposes changes automatically whenever hidden weights appear, disappear, or shift.
   - Treat observed per-model quirks as dated empirical observations, never permanent billing rules.
6. **Preserve user data & personal notes:**
   - Never overwrite or discard saved `history.csv`, `daily_history.csv`, `cap_history.csv`, or `archive/` records.
   - Always preserve personal notes below `<!-- end automatic summary -->` in `FINDINGS.md`.
   - Always keep `daily_history.csv` monotonic (retain earlier, more complete daily totals if old local chats are cleaned up).
7. **Calm quota math (Cloud Agents, resets & single glitches):**
   - Users use Cloud Agents / other devices freely without pausing anything.
   - Off-device meter drops (zero or disproportionately tiny local phone spend, whether in one jump or split across several small checks) must reset the comparison anchor (`records._off_device` + `records.intervals`) so they never contaminate the next normal phone comparison — while still allowing genuine delayed meter catch-up and real limit cuts to accumulate.
   - Mid-window quota increases inside the same reset window are treated calmly as early resets or adjustments, never as limit cuts.
   - Only **repeated same-direction shifts** (`>= 2` consecutive comparable intervals) escalate to a review warning (`warn`); isolated mismatches stay calm (`info`).
   - Prevent double-counting unkeyed calls (calls without a response ID) between `gen_metadata` and `steps.metadata` in `scan_all_calls()`.

---

## 3. UI & Design Rules (Neobrutalism, Mobile-First)

- **Preserve the 5-section layout:**
  `01 Quota left` → `02 What changed and why?` → `03 Will my usual pace fit?` → `04 Value and cache` → `05 Limit history`
- **Flat structure:** Never nest `<details>` inside `<details>` (`max_nesting <= 1`).
- **Neobrutalism aesthetic:** Bold `2px–2.5px` `--line` borders, crisp offset shadows, segmented quota bars, inline SVG charts with `viewBox` (responsive from `320px` to `1080px`), and automatic light + dark mode (`@media (prefers-color-scheme: dark)`).
- **Color rule:** Colors represent **sections and metric categories**, never bias for or against specific models.
- **Phone-first QA:** If you edit `dashboard.py`, `style.css`, or `check_usage.py` HTML output, verify layout on narrow phone screens (`320px` and `390px`) in both light and dark mode so big numbers never wrap awkwardly and sticky nav never overlaps content.

---

## 4. File Ownership & Repo Structure

| File | Responsibility |
| --- | --- |
| `check_usage.py` | Local Antigravity SQLite scanner, `agy usage --json` live reader, window comparison notes, and report orchestration |
| `records.py` | Atomic writes, `daily_history.csv` preservation, comparable `intervals()` + `_off_device()` guard, `verdict()`, `trend_html()`, `FINDINGS.md` |
| `insights.py` | Plain-English weekly drivers, model-fit headroom analysis, and cache reuse diagnostics |
| `dashboard.py`, `style.css`, `mascot.svg` | Offline Neobrutalism HTML layout, responsive CSS, rocket SVG, and inline SVG/CSS charts |
| `agy-watch` | Cross-platform shell shortcut (`status`, `refresh`, `open`) for Android Termux, Linux, and macOS |
| `test_check_usage.py`, `test_records.py` | Offline unit & regression test suite |
| `examples/` | Public demo snapshot (`report.html`, `FINDINGS.md`, CSVs, light/dark phone PNGs) served via GitHub Pages (`index.html`) |

**Local runtime data (gitignored):** `/history.csv`, `/daily_history.csv`, `/cap_history.csv`, `/report.html`, `/FINDINGS.md`, and `/archive/` live locally on the user's device and stay out of Git so daily `agy-watch refresh` runs never dirty the working tree.

---

## 5. Verification Checklist Before Committing

Run these checks inside `~/Agy-usage` after any edit:

```bash
# 1. Syntax & offline test suite (must pass 100%, 0 tokens used)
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

Before pushing to GitHub:
- Confirm `git status` contains no personal secrets, tokens, emails, or chat logs.
- If updating the public GitHub Pages showcase, refresh `examples/report.html` (and related sample files) intentionally — never commit root runtime CSVs.

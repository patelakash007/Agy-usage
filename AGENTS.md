# AGENTS.md

Read this before changing anything in `Agy-usage`.

## Audience & Communication
- Personal project for a **non-coder on Android Termux (`android-arm64`)**.
- The user's entire workflow is **two steps**: run `agy-publish`, then open the **GitHub Pages** dashboard (`index.html`) in Android Chrome.
- Keep replies **plain, short, and human**—avoid unnecessary jargon.

---

## Runtime Pipeline
- **`agy-publish`** (symlinked at `~/.local/bin/agy-publish`) is the single user-facing command.
  1. Verifies `blood/agy_usage` exists and the repo is on `main`.
  2. Exports `AGY_NOW` and runs `blood/agy_usage <repo_root> <stage_dir>`.
  3. `blood/agy_usage` reads local CSVs, scans `~/.gemini/antigravity-cli/conversations/*.db` read-only (metadata only), updates `daily_history.csv`, probes `agy usage --json` (falling back gracefully if offline), appends a deduplicated row to `history.csv`, rebuilds `cap_history.csv`, refreshes `FINDINGS.md` above `<!-- end quick status -->`, renders `index.html`, and writes strictly sanitized public outputs into `<stage_dir>`.
  4. `agy-publish` moves only the 5 public files (`index.html`, `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`), commits them on `main`, and pushes to GitHub Pages.

---

## Architecture (`v1.0.0`, Native Blood)

`blood/` contains `package.blood` plus **53 source files across 10 batches**:

1. **`core/` (`.Early`, 3 files)** — `format.blood` (money, compact numbers, percentages, durations, fractions), `math.blood` (exact fixed-point arithmetic & rounding), `time.blood` (local/IST dates, day windows, week boundaries).
2. **`csv/` (`.Early`, 2 files)** — `reader.blood` (the single RFC-4180 CSV parser and exact scaled-integer parsers), `tables.blood` (typed row structs & parsers for `history.csv`, `daily_history.csv`, `cap_history.csv`).
3. **`privacy/` (`.Early`, 4 files)** — `blocked_terms.blood` (16 blocked payment terms), `allowlist.blood` (42 / 15 / 8 public CSV column allowlists), `sanitize_csv.blood`, `sanitize_findings.blood` (strict fail-closed sanitizers; strips `Quota left:` and everything from `<!-- end quick status -->` downward).
4. **`scan/` (`.Early`, 5 files)** — `types.blood`, `protobuf.blood`, `steps.blood`, `sqlite.blood`, `models.blood` (read-only SQLite + protobuf metadata scanner, 30 verified model enum IDs / 29 variants with reasoning effort, exact micro-USD token pricing).
5. **`live/` (`.Early`, 3 files)** — `probe.blood` (`agy usage --json` + `agy --version` runner), `json.blood` (hand-written JSON extractor), `quota.blood` (`LiveQuota` / `QuotaSnapshot` with 8-decimal `x1e8` fractions).
6. **`analyze/` (`.Early`, 4 files)** — `types.blood`, `summaries.blood`, `trends.blood`, `chart_windows.blood` (exact integer summaries and rolling period bridges over parsed CSV tables).
7. **`insights/` (`.Early`, 13 files)** — `types.blood`, `slices.blood`, `models.blood`, `meter.blood`, `behavior.blood`, `rhythm.blood`, `capacity.blood`, `tools.blood`, `weeks.blood`, `tasks.blood`, `coverage.blood`, `discoveries.blood` (same-time today vs. yesterday, exact per-call cache vs. lifetime average, cache-after-breaks, limit-change comparisons, refills, plan-to-plan), and `bundle.blood`.
8. **`store/` (`.Early`, 5 files)** — `daily.blood` (merge scan into `daily_history.csv` preserving older higher counts), `history.blood` (dedup append to `history.csv` with 8-decimal quota fractions, 4-decimal USD, and unpriced counts), `caps.blood` (exact fixed-point `cap_history.csv` builder with off-device, reset, rate-id, partial-scan, and unpriced-count guards), `findings.blood` (`FINDINGS.md` quick-status updater preserving personal notes below `<!-- end quick status -->`), and `plans.blood` (`plans.csv` day-window loader).
9. **`dashboard/` (12 files)** — `html.blood` (shared UI primitives), `shell.blood` (Pencil / Neobrutalist CSS + 6-tab bottom nav + light/dark toggle), `page.blood` (dashboard entry renderer), `charts/` (`bubble_map.blood`, `trends.blood`), and `tabs/` (`overview.blood`, `quota.blood`, `models.blood`, `rhythm.blood`, `signals.blood`, `unlimited.blood`, `discoveries.blood`).
10. **`app/` (2 files)** — `io.blood` (file/timestamp helpers) and `main.blood` (single entry point; supports test-only `AGY_NOW` and `AGY_NOW_SEC` clock overrides).

### Intentionally Excluded
- No JavaScript (`<script>` is forbidden in `index.html`) and no `<table>` layouts.
- No offline `report.html`, no `blood/wasm/`, no extra CLI flags/subcommands, and no shell wrapper around `agy`.
- No current remaining-quota balance anywhere on `index.html` or `examples/FINDINGS.md`.
- No `vs 0%`, `Before cache`, or vs-zero-cache `"Cache saved"` displays anywhere in the dashboard, `FINDINGS.md`, or `agy-publish` output.

---

## Where to Edit

| Task | File(s) |
|---|---|
| Add a new Agy model enum ID or update API prices | `blood/scan/models.blood` (and update `rate_id` in `blood/store/history.blood` if pricing schedule changes) |
| Change number, dollar, percentage, or duration formatting | `blood/core/format.blood` |
| Fix IST, day-window, or week-boundary logic | `blood/core/time.blood` |
| Parse a new CSV column or fix CSV parsing | `blood/csv/reader.blood` and `blood/csv/tables.blood` |
| Change limit-change / `cap_history.csv` calculation | `blood/store/caps.blood` and `blood/insights/discoveries.blood` |
| Change cache vs. lifetime average, today vs. yesterday, or plan-to-plan | `blood/insights/discoveries.blood` and `blood/dashboard/tabs/discoveries.blood` |
| Change `FINDINGS.md` quick status | `blood/store/findings.blood` |
| Change one dashboard tab | `blood/dashboard/tabs/<tab>.blood` |
| Change an SVG chart | `blood/dashboard/charts/` |
| Change styling, layout, or light/dark theme | `blood/dashboard/shell.blood` |
| Change task, session, behavior, capacity, or coverage analytics | `blood/insights/{tasks,rhythm,behavior,capacity,coverage}.blood` |
| Change what may be published publicly | `blood/privacy/` only (keep `scripts/check.sh` allowlists/terms in sync) |

---

## Non-Negotiable Rules

1. **Exact fixed-point integer math only (no floats):** USD scaled by `10000` (micro-USD `1000000`), quota fractions by `100000000` (`x1e8`), cap ratios by `100000`, percentages by `10`, with half-up rounding.
2. **Model variants always carry reasoning effort:** Always display `Gemini 4 Neon (High)`—never the bare base model.
3. **Cache comparisons are strictly vs. lifetime average:** Never show `vs 0%`, `Before cache`, or vs-zero `"Cache saved"` figures in `index.html`, `FINDINGS.md`, or CLI output. *(The `cache_saved` column in `daily_history.csv` remains solely for CSV schema compatibility.)*
4. **Single CSV reader & single privacy boundary:** Never duplicate RFC-4180 parsing outside `blood/csv/reader.blood`; keep all public export filtering in `blood/privacy/`.
5. **Blood ownership & lint hygiene:** Mark small value-only structs `@derive(Copy)` (≤ 64 bytes). Keep `blood lint` at **`ok: 0 lint findings`**.
6. **Privacy & git safety:** Never read or publish prompts, replies, tool arguments, raw chat IDs, payment amounts (`plans.csv`), or `FINDINGS.md` lines below `<!-- end quick status -->`. Never commit `blood/agy_usage`, `*.o`, `.blood/`, or local CSV/private files.
7. **Zero-JS mobile dashboard:** Keep `index.html` zero-JS, table-free, mobile-friendly (`360px`–`390px`, light & dark), capped to top-5 lists (except the Unlimited model picker, which offers all observed variants), and free of current remaining-quota displays.
8. **Termux environment:** Use `command -v clang` (not `which clang`, which is absent on Termux). Never overwrite `~/.local/bin/agy`.

---

## Verification Gate (Required Before Committing)

```sh
export BLOOD_CC="$(command -v clang)"

cd blood
blood lint       # must print: ok: 0 lint findings
blood check      # must print: ok: check
blood test --engine vm
blood build --release --target android-arm64 -o agy_usage
cd ..

./scripts/check.sh   # shell, forbidden files, 16 privacy terms, CSV schemas, zero-JS HTML, Blood checks
```

Optional deterministic comparison when refactoring (requires a saved baseline binary outside the repo):

```sh
./scripts/golden.sh "$HOME/.cache/agy-usage/agy_usage.base" "$PWD/blood/agy_usage"
```

CI (`.github/workflows/ci.yml`) runs `./scripts/check.sh` on every push to `main` and every pull request. Local pre-commit checks can be enabled with `git config core.hooksPath .githooks`.

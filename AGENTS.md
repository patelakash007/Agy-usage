# AGENTS.md

Read this before changing anything in `Agy-usage`.
Before editing any dashboard UI or tab layout, also read `DESIGN.md`.

## Audience & Communication
- Personal project for a **non-coder on Android Termux (`android-arm64`)**.
- The user's entire workflow is **two steps**: run `agy-publish`, then open the **GitHub Pages** dashboard (`index.html`) in Android Chrome.
- Keep replies **plain, short, and human**—avoid unnecessary jargon.

---

## Runtime Pipeline
- **`agy-publish`** (symlinked at `~/.local/bin/agy-publish`) is the single user-facing command.
  1. Verifies `blood/agy_usage` exists (building it atomically if missing or older than Blood sources) and the repo is on `main`.
  2. Exports `AGY_NOW` and runs `blood/agy_usage <repo_root> <stage_dir>`.
  3. `blood/agy_usage` reads local CSVs, scans `~/.gemini/antigravity-cli/conversations/*.db` read-only (metadata only), updates `daily_history.csv`, probes `agy usage --json` (falling back gracefully if offline), appends a deduplicated row to `history.csv`, rebuilds `cap_history.csv`, refreshes `FINDINGS.md` above `<!-- end quick status -->`, renders `index.html`, and writes strictly sanitized public outputs into `<stage_dir>`.
  4. `agy-publish` moves only the 5 public files (`index.html`, `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`), commits them on `main`, and pushes to GitHub Pages.

---

## Architecture (Native Blood)

`blood/` contains `package.blood` plus **52 source files across 10 batches**:

1. **`core/` (`.Early`, 3 files)** — `format.blood` (adaptive money, compact tokens/counts, percentages, durations, hours, fractions), `math.blood` (exact fixed-point arithmetic & rounding), `time.blood` (host-independent IST dates, day windows, week boundaries).
2. **`csv/` (`.Early`, 2 files)** — `reader.blood` (the single RFC-4180 CSV parser, saved-input quote/column/schema preflight, and exact scaled-integer parsers), `tables.blood` (typed row structs & parsers for `history.csv`, `daily_history.csv`, `cap_history.csv`).
3. **`privacy/` (`.Early`, 5 files)** — `blocked_terms.blood` (payment, secret, session, and PII blocker), `allowlist.blood` (42 / 15 / 8 public CSV column allowlists & canonical headers), `sanitize_csv.blood`, `sanitize_findings.blood`, `sanitize_html.blood` (strict fail-closed CSV/FINDINGS/HTML guards; strips current quota lines, banned cache phrases, and everything from `<!-- end quick status -->` downward, and blocks any leaked or banned token in `index.html`).
4. **`scan/` (`.Early`, 5 files)** — `types.blood`, `protobuf.blood`, `steps.blood`, `sqlite.blood`, `models.blood` (per-database read-only SQLite processes with busy timeout and isolated failures; protobuf metadata scanner, 31 verified model enum IDs / 29 variants with reasoning effort, exact micro-USD token pricing, 512B tool tail slice).
5. **`live/` (`.Early`, 3 files)** — `probe.blood` (`agy usage --json` + `agy --version` runner), `json.blood` (hand-written JSON extractor), `quota.blood` (`LiveQuota` / `QuotaSnapshot` with 8-decimal `x1e8` fractions).
6. **`analyze/` (`.Early`, 4 files)** — `types.blood`, `summaries.blood`, `trends.blood`, `chart_windows.blood` (exact integer summaries and rolling period bridges over parsed CSV tables).
7. **`insights/` (`.Early`, 14 files)** — `types.blood`, `slices.blood`, `models.blood`, `meter.blood`, `behavior.blood`, `rhythm.blood`, `capacity.blood`, `comparison.blood` (per-variant task windows, observed cache TTL, and weekly-only Practically Unlimited fit), `tools.blood`, `weeks.blood`, `tasks.blood`, `coverage.blood`, `discoveries.blood` (exact per-call cache vs. lifetime average, cache-after-breaks, limit-change comparisons, refills), and `bundle.blood`.
8. **`store/` (`.Early`, 5 files)** — `daily.blood` (merge scan into `daily_history.csv` preserving older higher counts), `history.blood` (dedup append to `history.csv` with 8-decimal quota fractions, 4-decimal USD, and unpriced counts), `caps.blood` (exact fixed-point `cap_history.csv` builder with off-device, reset, rate-id, partial-scan, and unpriced-count guards), `findings.blood` (`FINDINGS.md` quick-status updater with live median caps and compact tokens, preserving private notes below `<!-- end quick status -->`), and `plans.blood` (`plans.csv` period validator).
9. **`dashboard/` (9 files)** — `html.blood`, `shell.blood`, `page.blood`, `charts/graphics.blood`, and five modular tab files in `tabs/` (`overview.blood`, `usage.blood`, `behaviour.blood`, `pattern.blood`, `model.blood`).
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
| Add a new Agy model enum ID or update API prices | `blood/scan/models.blood` (and update `current_rate_id()` in `blood/store/daily.blood` if pricing schedule changes) |
| Map a new CLI tool name or adjust step tail scanning | `blood/scan/steps.blood` and `blood/scan/sqlite.blood` |
| Change number, dollar, percentage, or duration formatting | `blood/core/format.blood` |
| Fix IST, day-window, or week-boundary logic | `blood/core/time.blood` |
| Parse a new CSV column or fix CSV parsing | `blood/csv/reader.blood` and `blood/csv/tables.blood` |
| Change limit-change / `cap_history.csv` calculation | `blood/store/caps.blood` and `blood/insights/discoveries.blood` |
| Change cache vs. lifetime average, cache-after-breaks, or refills | `blood/insights/discoveries.blood` and `blood/dashboard/tabs/overview.blood` |
| Change per-variant comparison, Cache TTL, or Practically Unlimited verdict | `blood/insights/comparison.blood` and `blood/dashboard/tabs/model.blood` |
| Change `FINDINGS.md` quick status | `blood/store/findings.blood` |
| Change one dashboard tab | `blood/dashboard/tabs/<tab>.blood` (follow `DESIGN.md`) |
| Change an SVG chart | `blood/dashboard/charts/` |
| Change styling, layout, or light/dark theme | `blood/dashboard/shell.blood` (follow `DESIGN.md`) |
| Change task, session, behavior, capacity, or coverage analytics | `blood/insights/{tasks,rhythm,behavior,capacity,coverage}.blood` |
| Change what may be published publicly | `blood/privacy/` only (keep `scripts/check.sh` allowlists/terms in sync) |

---

## Non-Negotiable Rules

1. **Exact fixed-point integer math only (no floats):** USD scaled by `10000` (micro-USD `1000000`), quota fractions by `100000000` (`x1e8`), cap ratios by `100000`, percentages by `10`, with half-up rounding.
2. **Model variants always carry reasoning effort:** Always display `Gemini 4 Neon (High)`—never the bare base model.
3. **Cache comparisons are strictly vs. lifetime average:** Never show `vs 0%`, `Before cache`, or vs-zero `"Cache saved"` figures in `index.html`, `FINDINGS.md`, or CLI output. *(The `cache_saved` column in `daily_history.csv` remains solely for CSV schema compatibility.)*
4. **Formatting & time-window rules:**
   - **Time windows (never conflate):** `All` = lifetime; `7d` = rolling 7 days (prior 7d vs current 7d); `Wk` = real Google weekly meter cycle (**never** call `7d` "weekly"); `5h` = speed breaker (real limit is weekly only); `Mo` = monthly.
   - **Precision & brevity:** Billions to 2 decimals (`1.22B`), `M`/`K` to 1 decimal (`135.3M`, `48.4K`), hours `≥24h` as days+hours (`4d 17h`), minutes `1–9m` with seconds (`1m 52s`), non-zero costs `<$0.05` to 3 decimals (`$0.007`), totals `≥$100` as whole dollars (`$446`), speeds `≥100 tok/s` and deltas `≥100%` as whole numbers, counts `≥10,000` compacted (`13.3K`), low-sample/derived items labeled **`Est.`**, and **`Memory cleanups`** everywhere (never `Compactions`).
5. **Scanner future-proofing:** Keep the `step_type=132` metadata tail slice wide (`≥512` bytes in `blood/scan/sqlite.blood`) so CLI metadata additions never truncate finish timestamps (`f8`) or task run IDs (`f12`). Map new CLI tool names in `blood/scan/steps.blood` so observed tools do not fall into `Other`.
6. **Dashboard design rules (see `DESIGN.md`):** Keep `index.html` zero-JS, mobile-first (`360px`–`390px`), **light & dark mode**, **crisp inline SVGs**, **smooth CSS animations**, **always modular per tab** (`blood/dashboard/tabs/`, `charts/`, `shell.blood`, `html.blood`), 100% live via `agy-publish`, and free of current remaining-quota displays. Keep the UI joyful, colourful, minimal, and skimmable — **no tables, no sentences, no raw data dumps, no collapsibles, no long lists**.
7. **100% native Blood & modular architecture:** Keep the entire application **100% native Blood** (no Python/Node/JS runtime added to `agy-publish`; only the thin POSIX shell runner + `sqlite3`). Keep the repo strictly modular—small, focused files grouped cleanly by concern so any piece can be tested and edited independently.
8. **Single CSV reader & single privacy boundary:** Keep all table CSV parsing in `blood/csv/reader.blood` and all public export filtering in `blood/privacy/` *(where `sanitize_csv.blood` intentionally keeps its own raw-span quote scanner to fail-close on malformed quotes and preserve exact byte spans)*. Validate original saved CSV quoting, row widths, and canonical column order before typed parsing or any writes; malformed inputs must leave local and staged files untouched.
9. **Blood ownership & lint hygiene:** Mark small value-only structs `@derive(Copy)` (≤ 64 bytes). Keep `blood lint` at **`ok: 0 lint findings`** and `blood lint --dead --entry agy_usage.main` at **`0 dead`**.
10. **Privacy & git safety:** Never read or publish prompts, replies, tool arguments, raw chat IDs, payment amounts (`plans.csv`), or `FINDINGS.md` lines below `<!-- end quick status -->`. Never commit `blood/agy_usage`, `*.o`, `.blood/`, or local CSV/private files.
11. **Termux & repo hygiene:** Use `command -v clang` (not `which clang`). Never overwrite `~/.local/bin/agy`. Keep this personal dashboard repo free of version strings, Git tags, and GitHub Releases (`main` is the single live branch for GitHub Pages).
12. **Real bugs only — no over-engineering:** Focus reviews and fixes on actual working behavior, fixed-point math, calculation accuracy, live data logic, and privacy/data-loss safety. Ignore 1-in-a-million theoretical edge cases and cosmetic churn. If nothing real is broken, say **"No real bugs found"** plainly—never invent issues just to look thorough. Keep code minimal, simple, and direct.
13. **Never lose CSVs (safe recovery):** Never wipe, truncate, or drop rows from `history.csv`, `daily_history.csv`, `cap_history.csv`, `plans.csv`, or private `FINDINGS.md` notes; always back up before any manual repair. If local data is missing or corrupted, reconstruct it safely from GitHub `examples/*.csv` plus read-only SQL/Python scanning of `~/.gemini/antigravity-cli/conversations/*.db` (metadata only—never prompts/replies), preserving higher historical totals. *(Note: `plans.csv` and private `FINDINGS.md` notes are local-only and cannot be recovered from GitHub.)*
14. **Verify against live data & real screens:** Unit tests alone are not enough for analytics or UI changes—cross-check key output numbers against live local data and inspect mobile screenshots (`390px`, light & dark) after UI edits.
15. **Read-only reviews stay read-only:** When asked to review or audit, do not modify repo files or expose private local files (`plans.csv`, private `FINDINGS.md` notes, or chat text).
16. **Keep docs in sync:** Whenever tabs, file layout, pricing/rate IDs, or rules change, update `AGENTS.md`, `DESIGN.md`, and `README.md` in the same commit.

---

## Verification Gate (Required Before Committing)

```sh
export BLOOD_CC="$(command -v clang)"

cd blood
blood lint                                            # must print: ok: 0 lint findings
blood lint --dead --entry agy_usage.main              # must print: 0 dead
blood check                                           # must print: ok: check
blood test --engine vm
blood build --release --target android-arm64 -o agy_usage
cd ..

./scripts/check.sh   # shell, forbidden files, privacy terms, CSV schemas, zero-JS HTML, Blood checks
python3 scripts/test-scan.py blood/agy_usage  # isolated synthetic DB regression; CI runs this too
```

CI (`.github/workflows/ci.yml`) installs the verified Blood compiler and runs `./scripts/check.sh` on every push to `main` and every pull request. Local pre-commit checks can be enabled with `git config core.hooksPath .githooks`.

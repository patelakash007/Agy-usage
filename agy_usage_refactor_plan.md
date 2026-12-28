# Agy-usage refactor — one-go plan

**Starting point:** `main` at `60bf859`, working tree clean. The source is 7,970 lines across 8 files (7 modules + `package.blood`). The two largest are `insights.blood` (2,436 lines) and `dashboard.blood` (1,859 lines).

**Goal:** reorganise into 10 folders and about 51 files, with **zero change in behaviour**. `agy-publish`, the dashboard, the CSVs and the privacy rules all stay exactly the same.

**Execution style:** do the whole move locally in one pass, then run every check at the end. No per-folder commits or per-folder gates. The safety net is a branch, a backup, a frozen golden comparison, and one final gate. Nothing is pushed until everything is green.

---

## What changes, what doesn't

**Changes**
- File layout: 7 modules → 10 folders / ~51 files.
- `package.blood`: 7 batches → 10 batches.
- Visibility: add `pub` to functions, structs and fields that are now used from another file.
- Docs: `AGENTS.md`, `README.md` (if it lists modules), `scripts/check.sh` comment.
- One test-only hook: `AGY_NOW_SEC` in `blood/main.blood`, so the golden test can freeze the internal clock. It is inert unless set; `agy-publish` never sets it.
- One new local helper: `scripts/golden.sh`.

**Does not change**
- The dashboard's look, cards, numbers, tabs or zero-JS behaviour.
- The public files: `index.html` and `examples/{history.csv,daily_history.csv,cap_history.csv,FINDINGS.md}`.
- `agy-publish`, the CLI, the scanner, the privacy rules, the CSVs, or the data.
- No prompts, replies, tool arguments, raw IDs, payment amounts, or remaining quota.

---

## Safety net

1. **Branch + backup.** Create `backup/pre-refactor` at the starting commit, then work on `refactor/folders`. `main` stays untouched.
2. **Base binary.** Build today's binary and save it **outside the repo** (for example `$HOME/.cache/agy-usage/agy_usage.base`). `blood/.gitignore` ignores `agy_usage`, not `agy_usage.base`, so do not leave it in the repo.
3. **Frozen clock.** `AGY_NOW` only sets the timestamp text; the calculations still read the real clock. Add a test-only `AGY_NOW_SEC` override in `main()`:

   ```blood
   let ts = current_timestamp_local()
   let now_wall = std.sys.Clock.wall()
   let env_now_sec: str = (try std.os.env("AGY_NOW_SEC")).ok() ?? ""
   let now_sec = if env_now_sec.trim().len() > 0 {
       (try std.num.parse_u64(env_now_sec.trim())).ok() ?? (now_wall.ns / 1000000000).to_u64()
   } else {
       (now_wall.ns / 1000000000).to_u64()
   }
   ```

   Build the base binary **after** this hook. Commit the hook as the first small commit on the branch, so the base binary and the refactor share it.
4. **Golden harness.** `scripts/golden.sh <base-bin> <new-bin>`:
   - Makes a fresh temp repo copy for each binary. It copies the root CSVs, `FINDINGS.md`, and `plans.csv` if present.
   - Copies the whole `~/.gemini/antigravity-cli/conversations/` directory (`.db` and `.pb`) into a temp `HOME`.
   - Creates a temp `bin` directory containing only a symlink to `sqlite3` — no `agy` — so the live probe uses its offline fallback.
   - Sets `HOME`, `PATH`, `TZ=Asia/Kolkata`, `LC_ALL=C`, `AGY_NOW="2026-12-28 12:00:00"`, `AGY_NOW_SEC=1798439400`.
   - Runs each binary on its own fresh copy, then compares the **whole stage directory** and the root `history.csv`, `daily_history.csv`, and `FINDINGS.md`.
   - Has a `--twice` check that runs the base binary twice with a 65-second sleep between runs. Both outputs must be byte-identical, proving the clock is frozen.
   - Never touches the real repo, the real CSVs, or the real `blood/agy_usage`.
5. **Final gate.** All checks must pass before any commit is pushed. If the gate fails, fix it or reset the branch to `backup/pre-refactor`. Nothing is lost.

---

## Execution steps (one pass)

### 1. Preflight

```sh
cd /data/data/com.termux/files/home/Agy-usage
git status --short          # must be empty
git rev-parse HEAD          # record the starting commit
git branch backup/pre-refactor
git switch -c refactor/folders
```

### 2. Add the clock hook and build the base binary

- Add `AGY_NOW_SEC` to `blood/main.blood` as shown above.
- Commit it on the branch: `Add test-only AGY_NOW_SEC clock override`.
- Build the base binary to a path outside the repo:

  ```sh
  mkdir -p "$HOME/.cache/agy-usage"
  cd blood
  export BLOOD_CC="$(command -v clang)"
  blood build --release --target android-arm64 -o "$HOME/.cache/agy-usage/agy_usage.base"
  ```

### 3. Create the golden harness and prove it is frozen

- Add `scripts/golden.sh`.
- Run it on the base binary twice:

  ```sh
  ./scripts/golden.sh --twice "$HOME/.cache/agy-usage/agy_usage.base"
  ```

- It must print `identical`. If it does not, stop and find the remaining moving part before moving any code.

### 4. Move the code (the big step)

Create the 10 folders and ~51 files, move every function, struct and inline `test` unchanged, and update `package.blood`. Delete the old top-level `.blood` files once they are empty.

**Move rules**
- Copy the code as it is: no renames, no logic edits, no reformatting.
- Add `pub` to functions, structs and fields when another file uses them. Expect these structs to become public: `LocalDayTime`, `LiveUsageResult`, `LiveQuota`, `QuotaSnapshot`, `JsonQuery`, `ScanResult`, `FileSpec`, `HistoryRowInput`, `HistoryAppendResult`, `FindingsInput`, `FindingsResult`, `ShellHeader`.
- Inline `test` blocks move with the code they test.
- Update `package.blood` in the same pass.
- Keep the tool presentation helpers in the dashboard: `tool_smooth_x10`, `tool_stack_segments`, `top_tool_cats_by_median`, `top_models_by_tool_fail`. Only `build_tool_categories` moves to `insights/tools.blood`. This avoids a cycle because `tool_stack_segments` returns `StackSeg`, which stays in the dashboard.
- Keep `capacity_verdict_rank` and `worse_capacity_verdict` in the dashboard too; only `build_pool_capacity` moves to `insights/capacity.blood`.
- Update `AGENTS.md` (10 folders, remove the stale "All" tab mention), `README.md` if it lists modules, and the `blood/privacy.blood` comment in `scripts/check.sh`.

### 5. Run the final gate

```sh
export BLOOD_CC="$(command -v clang)"
cd blood
blood lint
blood check
blood test --engine vm
blood build --release --target android-arm64 -o agy_usage
cd ..
./scripts/check.sh
./scripts/golden.sh "$HOME/.cache/agy-usage/agy_usage.base" "$PWD/blood/agy_usage"
```

Expected:
- `blood lint` → `ok: 0 lint findings`
- `blood check` → `ok: check`
- `blood test --engine vm` → 19 passed
- `blood build` → `ok: built ...`
- `scripts/check.sh` → all checks passed
- `scripts/golden.sh` → `identical`

If anything fails: fix it and re-run the whole gate. Do not commit or push until all of it passes.

### 6. Commit, merge, publish

- Commit the refactor on `refactor/folders` (one commit, or a few logical ones).
- Merge into `main`. Use a fast-forward if `main` has not moved; otherwise use a normal merge. If you published while the refactor was running, `main` has moved, so a fast-forward is not possible.
- Rebuild `blood/agy_usage`, run `agy-publish`, and check the live dashboard.
- Delete the base binary and the temp directories.

---

## Exact mapping (old → new)

| New file | Comes from |
|---|---|
| **core/format** | csv: `fmt_commas`, `fmt_usd_x10000`, `fmt_dollars_x10000`, `fmt_frac_x10000`, `utf8_char_len` · analyze: `fmt_pct_x10` · insights: `fmt_x10000_plain`, `fmt_pct_x10_plain` · dashboard: `fmt_compact_u64`, `fmt_money_ui`, `fmt_money_short`, `fmt_ms_human`, `fmt_tps_x10`, `fmt_x10_plain`, `fmt_minutes`, `plural_word`, `delta_text` · main: `fmt_quota_pct_x10000`, `frac_x10000_to_pct_x10` |
| **core/math** | analyze: `cache_hit_pct_x10`, `median_u64`, `percentile_u64` · insights: `pct_x10_ratio`, `call_tps_x10` |
| **core/time** | scanner: `LocalDayTime`, `local_day_hour_wday` · analyze: `day_key_compact`, `day_key_str`, `month_short`, `strip_leading_zero` · insights: `fmt_epoch_short`, `epoch_to_local_day`, `date_weekday_mon0` · dashboard: `day_label`, `days_in_month` |
| **csv/reader** | `CsvField`, `csv_skip_header`, `csv_skip_blank_rows`, `csv_next_field`, `csv_field_str`, `csv_parse_u64`, `csv_parse_usd_x10000` + tests |
| **csv/tables** | `DailyRow`, `HistoryRow`, `CapRow`, `parse_daily_table`, `parse_history_table`, `parse_cap_table` + tests |
| **privacy/blocked_terms** | `fold_ascii_byte`, `match_ci_at`, `is_blocked_public_span`, `is_blocked_public_line` |
| **privacy/allowlist** | `history_allowlist`, `daily_allowlist`, `cap_allowlist`, `allowlist_for_kind`, header trim/find helpers |
| **privacy/sanitize_csv** | `ExportSanitizeResult`, `export_ok`, `export_err`, `sanitize_public_csv_strict` |
| **privacy/sanitize_findings** | `sanitize_public_findings_strict` (the 5 privacy tests go with the code they test) |
| **scan/types** | `AgyUsageBlob`, `AgyCallSample`, `AgyToolSample`, `AgyScanData`, `empty_agy_scan` |
| **scan/protobuf** | `PbVarint`, `hex_nibble`, `hex_to_bytes`, `pb_read_varint`, `pb_skip_field`, `pb_ts_ms`, `pb_parse_usage` |
| **scan/steps** | `parse_step_line`, `tool_category`, `pb_extract_tool_name`, `scan_tail_ts_ms`, `scan_tail_run_str`, `task_number` |
| **scan/sqlite** | `stream_sqlite_scan`, `scan_agy_conversations` |
| **scan/models** | `AgyModelInfo`, `agy_model_by_enum`, `token_micro_usd`, `micro_to_x10000` |
| **live/probe** | `LiveUsageResult`, `exit_code_u64`, `run_live_usage`, `probe_agy_version` |
| **live/json** | `JsonQuery`, `find_json_object_bounds`, `json_extract_number_x10000`, `json_extract_string`, `find_bucket_object` |
| **live/quota** | `LiveQuota`, `empty_live_quota`, `parse_live_quota_json`, `QuotaSnapshot` + empty/clone/from_live/latest/same helpers |
| **analyze/types** | `HistorySummary`, `DailySummary`, `CapSummary`, `DailyInsights`, `PeriodBridge`, `ResetSummary`, `DailyTokens`, `ChartWindows`, `PlanSummary` |
| **analyze/summaries** | `summarize_history_rows`, `summarize_daily_rows`, `summarize_daily_tokens`, `summarize_cap_rows` |
| **analyze/trends** | `compute_daily_insights_from_rows`, `compute_weekly_bridge_from_rows`, `detect_bonus_resets_from_rows` |
| **analyze/chart_windows** | `compute_chart_windows` |
| **insights/types** | all 18 public structs (`ModelStat` … `AgyInsightsBundle`) |
| **insights/slices** | `empty_period_slice`, `prompt_stratum`, `slice_calls`, `reconcile_slice_with_daily`, `slice_calls_by_epoch` |
| **insights/models** | `ModelAccum`, `new_model_accum`, `TaskCostRec`, `capacity_verdict_model`, `build_model_stats`, `build_new_models` |
| **insights/meter** | `slice_meter_window`, `empty_meter_cycle`, `build_meter_weeks` |
| **insights/behavior** | `build_behavior_changes` |
| **insights/rhythm** | `build_peak_bands`, `build_rhythm_pattern` |
| **insights/capacity** | `build_pool_capacity` |
| **insights/tools** | `build_tool_categories` |
| **insights/weeks** | `build_anchor_weeks`, `build_week_model_shares`, `build_week_trends` |
| **insights/tasks** | `TaskAccum`, `build_task_insights`, `build_anomaly_days`, `empty_task_insights` |
| **insights/coverage** | `build_data_coverage`, `build_session_stats`, `empty_data_coverage`, `empty_session_stats` |
| **insights/bundle** | `build_story_summary`, `build_agy_insights` |
| **store/daily** | insights: `DayAgg`, `empty_day_agg`, `merge_scan_into_daily_csv` |
| **store/history** | main: `HistoryRowInput`, `HistoryAppendResult`, `append_dedup_history_row` |
| **store/findings** | main: `FindingsInput`, `FindingsResult`, `regenerate_findings_md` |
| **store/plans** | analyze: `is_digit_b`, `valid_iso_date`, `eq_ci_ascii`, `validate_plans_csv` · main: `format_plans_status` |
| **dashboard/html** | `CardArgs`, `FigPair`, `StackSeg`, `html_escape`, all `view_*`, `tag_card`, `period_range`, `short_model_name`, `capacity_verdict_rank`, `worse_capacity_verdict`, `tool_smooth_x10`, `tool_stack_segments`, `top_tool_cats_by_median`, `top_models_by_tool_fail` |
| **dashboard/shell** | `dashboard_css`, `ShellHeader`, `dashboard_shell` |
| **dashboard/charts/bubble_map** | `svg_model_bubble_map` |
| **dashboard/charts/trends** | `svg_weekly_journey`, `svg_rhythm_24h`, `svg_recent_7d_bars` |
| **dashboard/charts/shapes** | `svg_cache_comparison`, `svg_donut_mix`, `svg_pace_gauge` |
| **dashboard/tabs/overview** | `render_overview_cards` |
| **dashboard/tabs/pace** | `render_pace_cards` |
| **dashboard/tabs/compare** | `render_compare_cards` + `model_role_badge` |
| **dashboard/tabs/daily** | `render_daily_cards` |
| **dashboard/tabs/signals** | `render_signals_cards` |
| **dashboard/page** | `render_insights_dashboard`, `render_daily_bar_chart_from_rows` |
| **app/io** | `ScanResult`, `scan_transcripts`, `current_timestamp_local`, `fail_with`, `FileSpec`, `read_required_file` |
| **app/main** | `main()` |

---

## Risks and rollback

| Risk | Mitigation |
|---|---|
| One-go loses per-folder checkpoints | Branch + backup + golden harness + one final gate; reset to `backup/pre-refactor` if needed. |
| Clock not frozen | `AGY_NOW_SEC` hook + `--twice` check with a 65-second gap. |
| Live probe not offline | Temp `PATH` with only `sqlite3`; no `agy`. |
| Private struct fields | Add `pub` to the struct and its fields; the list above is the expected set. |
| Dependency cycle | Keep tool/capacity presentation helpers in the dashboard; only `build_tool_categories` and `build_pool_capacity` move to insights. |
| Base binary not ignored | Save it outside the repo. |
| Output comparison misses root files | Compare the whole stage dir plus root `history.csv`, `daily_history.csv`, `FINDINGS.md`. |
| `main` moves if you publish | Pause publishing, or plan for a normal merge instead of a fast-forward. |
| Compiler quirks | Fix loop; the compiler names the exact symbol. |
| Missing `FINDINGS.md` / `plans.csv` in temp copy | Copy them into the temp repo; they are gitignored but the binary reads them. |
| Locale/timezone drift | Pin `TZ=Asia/Kolkata` and `LC_ALL=C`. |
| `agy-publish` refuses off `main` | Switch to `main` to publish, or use a separate worktree. |

---

## What I need from you

Say **go** and I will run this in one pass: branch, clock hook, base binary, golden harness, all moves, final gate, then merge and publish only if every check and the golden comparison pass. `main` and the live dashboard stay untouched until the end.

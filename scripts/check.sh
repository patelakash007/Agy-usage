#!/usr/bin/env sh
set -eu

# Unified repository check script for Agy-usage.
# Works on Android Termux and Ubuntu runners using POSIX sh and standard utilities.
# Usage:
#   ./scripts/check.sh                    # Full repository checks
#   ./scripts/check.sh --staged           # Pre-commit checks against the git index
#   ./scripts/check.sh --require-blood    # Fail if the Blood compiler is missing

MODE="full"
REQUIRE_BLOOD=0
for arg in "$@"; do
  case "$arg" in
    --staged)
      MODE="staged"
      ;;
    --require-blood)
      REQUIRE_BLOOD=1
      ;;
    -h|--help)
      printf 'Usage: %s [--staged] [--require-blood]\n' "$0"
      exit 0
      ;;
    *)
      printf 'Unknown option: %s\n' "$arg" >&2
      printf 'Usage: %s [--staged] [--require-blood]\n' "$0" >&2
      exit 2
      ;;
  esac
done

SCRIPT_DIR="$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
ROOT="$(CDPATH='' cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/agy-usage-check.XXXXXX")"
cleanup() {
  if [ -n "${TMP_DIR:-}" ] && [ -d "$TMP_DIR" ]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup EXIT INT TERM

ERRORS=0

fail() {
  printf '[FAIL] %s\n' "$1" >&2
  ERRORS=$((ERRORS + 1))
}

pass() {
  printf '[OK]   %s\n' "$1"
}

info() {
  printf '[INFO] %s\n' "$1"
}

# Materialize a repository path for inspection.
# In --staged mode, reads from the git index via `git show :path` without
# touching gitignored local files in the working tree.
# Sets MATERIALIZED_PATH to the readable file path, or empty string if missing.
materialize_path() {
  mp_rel="$1"
  mp_allow_wt_fallback="${2:-0}"
  MATERIALIZED_PATH=""

  if [ "$MODE" = "staged" ]; then
    if git cat-file -e ":$mp_rel" 2>/dev/null; then
      mp_dest="$TMP_DIR/index/$mp_rel"
      mkdir -p "$(dirname -- "$mp_dest")"
      git show ":$mp_rel" > "$mp_dest"
      MATERIALIZED_PATH="$mp_dest"
      return 0
    fi
    if [ "$mp_allow_wt_fallback" = "1" ] && [ -f "$ROOT/$mp_rel" ]; then
      MATERIALIZED_PATH="$ROOT/$mp_rel"
      return 0
    fi
    return 1
  fi

  if [ -f "$ROOT/$mp_rel" ]; then
    MATERIALIZED_PATH="$ROOT/$mp_rel"
    return 0
  fi
  return 1
}

# ---------------------------------------------------------------------------
# 1. Shell syntax (sh -n) and optional shellcheck
# ---------------------------------------------------------------------------
check_shell_scripts() {
  sh_ok=1
  has_shellcheck=0
  if command -v shellcheck >/dev/null 2>&1; then
    has_shellcheck=1
  fi

  for rel in agy-publish scripts/check.sh scripts/golden.sh .githooks/pre-commit; do
    if ! materialize_path "$rel" 1; then
      fail "Shell script missing: $rel"
      sh_ok=0
      continue
    fi

    if ! sh -n "$MATERIALIZED_PATH"; then
      fail "Shell syntax check failed (sh -n): $rel"
      sh_ok=0
    fi

    if [ "$has_shellcheck" -eq 1 ]; then
      if ! shellcheck "$MATERIALIZED_PATH"; then
        fail "shellcheck failed: $rel"
        sh_ok=0
      fi
    fi
  done

  if [ "$sh_ok" -eq 1 ]; then
    if [ "$has_shellcheck" -eq 1 ]; then
      pass "Shell syntax (sh -n) and shellcheck passed"
    else
      pass "Shell syntax (sh -n) passed (shellcheck not on PATH)"
    fi
  fi
}

# ---------------------------------------------------------------------------
# 2. Forbidden native binaries and private files
# ---------------------------------------------------------------------------
is_forbidden_path() {
  case "$1" in
    blood/agy_usage|blood/agy_usage.*|*.o|.blood|.blood/*|*/.blood|*/.blood/*|\
    plans.csv|history.csv|daily_history.csv|cap_history.csv|\
    report.html|FINDINGS.md|archive|archive/*|\
    .publish-staging.*|\
    codex-thread-*|*/codex-thread-*|\
    .codex-attachments|.codex-attachments/*|*/.codex-attachments|*/.codex-attachments/*)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

check_forbidden_files() {
  forb_ok=1
  list_file="$TMP_DIR/git_paths.txt"

  if [ "$MODE" = "staged" ]; then
    {
      git diff --cached --name-only --diff-filter=ACMR
      git ls-files --cached
    } | sort -u > "$list_file"
  else
    git ls-files --cached | sort -u > "$list_file"
  fi

  while IFS= read -r rel; do
    [ -n "$rel" ] || continue
    if is_forbidden_path "$rel"; then
      fail "Forbidden native binary or private file tracked/staged: $rel"
      forb_ok=0
    fi
  done < "$list_file"

  if [ "$forb_ok" -eq 1 ]; then
    pass "No forbidden native binaries or private files tracked/staged"
  fi
}

# ---------------------------------------------------------------------------
# 3. Privacy scan on public files (payment, secret, session, and PII terms)
# ---------------------------------------------------------------------------
check_privacy_terms() {
  priv_ok=1
  terms_file="$TMP_DIR/blocked_terms.txt"
  cat <<'EOF' > "$terms_file"
paid_inr
paid-inr
paid inr
inr/usd
inr per usd
usd_per_inr
usd-per-inr
usd/inr
usd per inr
total_paid
total paid
paid_usd
paid-usd
rupee
₹
name="private-report"
Manual bill period
Bearer 
sk-proj-
sk-ant-
ghp_
gho_
github_pat_
thread_id
turn_id
conversation_id
session_id
@gmail.
@outlook.
private-note
private_user_text
private_tool_arguments
EOF

  exact_terms_file="$TMP_DIR/blocked_exact_terms.txt"
  cat <<'EOF' > "$exact_terms_file"
AIza
AKIA
EOF

  for rel in \
    index.html \
    examples/history.csv \
    examples/daily_history.csv \
    examples/cap_history.csv \
    examples/FINDINGS.md
  do
    if ! materialize_path "$rel" 0; then
      fail "Public file missing for privacy scan: $rel"
      priv_ok=0
      continue
    fi

    matches_file="$TMP_DIR/privacy_matches.txt"
    : > "$matches_file"
    grep -i -F -n -f "$terms_file" "$MATERIALIZED_PATH" >> "$matches_file" 2>/dev/null || true
    grep -F -n -f "$exact_terms_file" "$MATERIALIZED_PATH" >> "$matches_file" 2>/dev/null || true
    grep -i -E -n '(^|[^[:alnum:]_])rs\.' "$MATERIALIZED_PATH" >> "$matches_file" 2>/dev/null || true
    if [ -s "$matches_file" ]; then
      fail "Blocked private/payment term found in public file: $rel"
      cut -c1-200 "$matches_file" | sed "s|^|       $rel:|" >&2
      priv_ok=0
    fi
  done

  for rel in index.html examples/FINDINGS.md; do
    if materialize_path "$rel" 0; then
      for phrase in 'Five-hour used' 'Weekly used' 'Quota left' 'Cache saved' 'vs 0%' 'Compactions' 'Before cache'; do
        if grep -iqF "$phrase" "$MATERIALIZED_PATH"; then
          fail "Banned public phrase '$phrase' found in $rel"
          priv_ok=0
        fi
      done
    fi
  done

  if [ "$priv_ok" -eq 1 ]; then
    pass "Public files free of blocked payment, secret, and PII terms"
  fi
}

# ---------------------------------------------------------------------------
# 4. Quote-aware CSV validation for tracked public CSVs
# ---------------------------------------------------------------------------
validate_csv() {
  csv_rel="$1"
  csv_expected_header="$2"

  if ! materialize_path "$csv_rel" 0; then
    fail "CSV file missing: $csv_rel"
    return 1
  fi

  if [ ! -s "$MATERIALIZED_PATH" ]; then
    fail "CSV file is empty: $csv_rel"
    return 1
  fi

  if ! awk -v fname="$csv_rel" -v expected_hdr="$csv_expected_header" '
    function count_csv_cols(line,   i, n, c, next_c, in_quote, cols) {
      in_quote = 0
      cols = 1
      n = length(line)
      for (i = 1; i <= n; i++) {
        c = substr(line, i, 1)
        if (in_quote) {
          if (c == "\"") {
            next_c = substr(line, i + 1, 1)
            if (next_c == "\"") {
              i++
            } else {
              in_quote = 0
            }
          }
        } else {
          if (c == "\"") {
            in_quote = 1
          } else if (c == ",") {
            cols++
          }
        }
      }
      if (in_quote) {
        return -1
      }
      return cols
    }
    {
      line = $0
      sub(/\r$/, "", line)
      if (line ~ /^[ \t]*$/) {
        printf "%s:%d: whitespace-only row\n", fname, NR > "/dev/stderr"
        bad = 1
        next
      }
      if (NR == 1) {
        if (line != expected_hdr) {
          printf "%s:1: unexpected CSV header\n", fname > "/dev/stderr"
          bad = 1
        }
        expected_cols = count_csv_cols(line)
        if (expected_cols < 1) {
          printf "%s:1: unclosed quote in header\n", fname > "/dev/stderr"
          bad = 1
        }
        next
      }
      cols = count_csv_cols(line)
      if (cols < 0) {
        printf "%s:%d: unclosed quote in CSV row\n", fname, NR > "/dev/stderr"
        bad = 1
      } else if (cols != expected_cols) {
        printf "%s:%d: expected %d columns, got %d\n", fname, NR, expected_cols, cols > "/dev/stderr"
        bad = 1
      }
    }
    END {
      if (NR < 2) {
        printf "%s: expected header plus at least one data row\n", fname > "/dev/stderr"
        bad = 1
      }
      if (bad) {
        exit 1
      }
    }
  ' "$MATERIALIZED_PATH"; then
    fail "CSV validation failed: $csv_rel"
    return 1
  fi
  return 0
}

check_csv_files() {
  csv_ok=1
  HISTORY_HDR="timestamp_local,cli_version,gemini_5h_rem,gemini_weekly_rem,gemini_5h_reset,gemini_weekly_reset,3p_5h_rem,3p_weekly_rem,3p_5h_reset,3p_weekly_reset,lifetime_calls,lifetime_total_tokens,lifetime_fresh_in,lifetime_cache_read,lifetime_cache_hit_pct,lifetime_output,lifetime_thinking,lifetime_thinking_pct,lifetime_api_usd,lifetime_gemini_usd,lifetime_3p_usd,last_5h_tokens,last_5h_usd,last_7d_tokens,last_7d_usd,last_7d_cache_hit_pct,last_30d_tokens,last_30d_usd,gemini_models,3p_models,rate_id,quality,source,alerts,model_ids,gemini_cache_usd,3p_cache_usd,gemini_discount_usd,3p_discount_usd,lifetime_unpriced,lifetime_gemini_unpriced,lifetime_3p_unpriced"
  DAILY_HDR="day,recorded,rate_id,calls,fresh_in,cache_read,out,thinking,visible,total,cache_hit_pct,cost,gemini_cost,3p_cost,cache_saved"
  CAP_HDR="start,end,pool,rate_id,spend_usd,ratio,cap_5h,cap_weekly"

  validate_csv "examples/history.csv" "$HISTORY_HDR" || csv_ok=0
  validate_csv "examples/daily_history.csv" "$DAILY_HDR" || csv_ok=0
  validate_csv "examples/cap_history.csv" "$CAP_HDR" || csv_ok=0

  if [ "$csv_ok" -eq 1 ]; then
    pass "Public CSV schemas and row integrity verified"
  fi
}

# ---------------------------------------------------------------------------
# 5. HTML dashboard smoke check
# ---------------------------------------------------------------------------
check_html_dashboard() {
  if ! materialize_path "index.html" 0 || [ ! -s "$MATERIALIZED_PATH" ]; then
    fail "HTML file missing or empty: index.html"
    return 0
  fi
  html_ok=1
  for bad in '<script' '<table' '<details' 'Quota left' 'Cache saved' 'vs 0%' 'Compactions' 'Before cache'; do
    if grep -iqF "$bad" "$MATERIALIZED_PATH"; then
      fail "index.html contains banned token: $bad"
      html_ok=0
    fi
  done
  if ! awk '
    { content = content $0 "\n" }
    END {
      s0 = index(content, "<style>")
      s1 = index(content, "</style>")
      if (s0 == 0 || s1 <= s0) {
        print "index.html: missing <style>...</style> block" > "/dev/stderr"
        exit 1
      }
      style = substr(content, s0 + 7, s1 - s0 - 7)
      rem = style
      while (match(rem, /--[A-Za-z0-9_-]+[ \t]*:/)) {
        tok = substr(rem, RSTART, RLENGTH)
        sub(/[ \t]*:$/, "", tok)
        defined[tok] = 1
        rem = substr(rem, RSTART + RLENGTH)
      }
      rem = content
      bad = 0
      while (match(rem, /var\(--[A-Za-z0-9_-]+/)) {
        tok = substr(rem, RSTART + 4, RLENGTH - 4)
        if (tok != "--lag" && !(tok in defined) && !(tok in seen_missing)) {
          seen_missing[tok] = 1
          printf "index.html: undefined CSS variable %s\n", tok > "/dev/stderr"
          bad = 1
        }
        rem = substr(rem, RSTART + RLENGTH)
      }
      if (bad) {
        exit 1
      }
    }
  ' "$MATERIALIZED_PATH"; then
    fail "index.html references undefined CSS custom property"
    html_ok=0
  fi
  if [ "$html_ok" -eq 1 ]; then
    pass "Zero-JS, table-free, quota-free, CSS-verified HTML dashboard check passed"
  fi
}

# ---------------------------------------------------------------------------
# 6. Optional Blood compiler checks (lint, dead-code, check, test --engine vm)
# ---------------------------------------------------------------------------
check_blood() {
  if [ "$MODE" = "staged" ]; then
    staged_blood="$(git diff --cached --name-only -- blood/)"
    if [ -z "$staged_blood" ]; then
      pass "No staged blood/ changes; skipping Blood checks in --staged mode"
      return 0
    fi
  fi

  blood_bin=""
  if [ -n "${BLOOD_BIN:-}" ]; then
    if command -v "$BLOOD_BIN" >/dev/null 2>&1 || [ -x "$BLOOD_BIN" ]; then
      blood_bin="$BLOOD_BIN"
    else
      fail "BLOOD_BIN='$BLOOD_BIN' not found or not executable"
      return 0
    fi
  elif command -v blood-android-arm64 >/dev/null 2>&1; then
    blood_bin="blood-android-arm64"
  elif command -v blood >/dev/null 2>&1; then
    blood_bin="blood"
  else
    if [ "$REQUIRE_BLOOD" -eq 1 ]; then
      fail "Blood compiler (blood-android-arm64 / blood) not found on PATH (--require-blood)"
    else
      info "Blood compiler (blood-android-arm64 / blood) not found on PATH; skipping Blood lint/check/test"
    fi
    return 0
  fi

  blood_work="$ROOT/blood"
  if [ "$MODE" = "staged" ]; then
    blood_work="$TMP_DIR/staged/blood"
    mkdir -p "$blood_work"
    git ls-files --cached -- blood/ > "$TMP_DIR/staged_blood_files.txt"
    while IFS= read -r bp; do
      [ -n "$bp" ] || continue
      bp_dest="$TMP_DIR/staged/$bp"
      mkdir -p "$(dirname -- "$bp_dest")"
      git show ":$bp" > "$bp_dest"
    done < "$TMP_DIR/staged_blood_files.txt"
  fi

  blood_ok=1
  info "Running Blood checks with $blood_bin in $blood_work"

  if ! (cd "$blood_work" && "$blood_bin" lint); then
    fail "Blood lint failed ($blood_bin lint)"
    blood_ok=0
  fi

  dead_out=""
  if ! dead_out="$(cd "$blood_work" && "$blood_bin" lint --dead --entry agy_usage.main 2>&1)"; then
    fail "Blood dead-code lint failed ($blood_bin lint --dead)"
    blood_ok=0
  elif ! printf '%s\n' "$dead_out" | grep -q 'total: 0 dead'; then
    fail "Blood dead-code lint found dead definitions"
    printf '%s\n' "$dead_out" >&2
    blood_ok=0
  fi

  if ! (cd "$blood_work" && "$blood_bin" check); then
    fail "Blood check failed ($blood_bin check)"
    blood_ok=0
  fi

  if ! (cd "$blood_work" && "$blood_bin" test --engine vm); then
    fail "Blood VM tests failed ($blood_bin test --engine vm)"
    blood_ok=0
  fi

  if [ "$blood_ok" -eq 1 ]; then
    pass "Blood lint, dead-code, check, and VM tests passed"
  fi
}

# ---------------------------------------------------------------------------
# Execute all checks
# ---------------------------------------------------------------------------
info "Running Agy-usage checks (mode: $MODE)"
check_shell_scripts
check_forbidden_files
check_privacy_terms
check_csv_files
check_html_dashboard
check_blood

if [ "$ERRORS" -gt 0 ]; then
  printf 'Checks failed with %d error(s).\n' "$ERRORS" >&2
  exit 1
fi

pass "All Agy-usage checks passed"

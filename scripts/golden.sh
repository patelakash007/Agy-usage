#!/usr/bin/env sh
set -eu

# Golden comparison for the Agy-usage refactor.
# Usage:
#   scripts/golden.sh <base-bin> <new-bin>   compare two binaries
#   scripts/golden.sh --twice <bin>          run one binary twice (65s apart)
# It never touches the real repo, the real CSVs, or the real blood/agy_usage.

root="$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)"
real_home="${HOME:-}"
conv_dir="$real_home/.gemini/antigravity-cli/conversations"
sqlite3_bin="$(command -v sqlite3 || true)"

if [ ! -d "$conv_dir" ]; then
  echo "Missing conversations directory: $conv_dir" >&2
  exit 1
fi
if [ -z "$sqlite3_bin" ]; then
  echo "Missing sqlite3 on PATH." >&2
  exit 1
fi

mode="compare"
if [ "${1:-}" = "--twice" ]; then
  mode="twice"
  base_bin="${2:-}"
  new_bin="$base_bin"
else
  base_bin="${1:-}"
  new_bin="${2:-}"
fi

if [ -z "$base_bin" ] || [ -z "$new_bin" ]; then
  echo "Usage: scripts/golden.sh <base-bin> <new-bin>" >&2
  echo "       scripts/golden.sh --twice <bin>" >&2
  exit 2
fi
if [ ! -x "$base_bin" ]; then
  echo "Base binary is not executable: $base_bin" >&2
  exit 1
fi
if [ ! -x "$new_bin" ]; then
  echo "New binary is not executable: $new_bin" >&2
  exit 1
fi

tmp="$(mktemp -d "${TMPDIR:-/tmp}/agy-golden.XXXXXX")"
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT INT TERM

# Snapshot live conversations once so active chats cannot race between runs.
cp -a "$conv_dir" "$tmp/conversations_snap"
snap_now="$(date '+%Y-%m-%d %H:%M:%S')"
snap_sec="$(date '+%s')"

run_one() {
  run_bin="$1"
  run_label="$2"
  run_dir="$tmp/$run_label"
  mkdir -p "$run_dir/repo" "$run_dir/home/.gemini/antigravity-cli" "$run_dir/stage/examples" "$run_dir/bin"

  cp "$root/history.csv" "$run_dir/repo/history.csv"
  cp "$root/daily_history.csv" "$run_dir/repo/daily_history.csv"
  cp "$root/cap_history.csv" "$run_dir/repo/cap_history.csv"
  cp "$root/FINDINGS.md" "$run_dir/repo/FINDINGS.md"
  if [ -f "$root/plans.csv" ]; then
    cp "$root/plans.csv" "$run_dir/repo/plans.csv"
  fi

  cp -a "$tmp/conversations_snap" "$run_dir/home/.gemini/antigravity-cli/conversations"
  ln -s "$sqlite3_bin" "$run_dir/bin/sqlite3"

  env HOME="$run_dir/home" \
      PATH="$run_dir/bin" \
      TZ=Asia/Kolkata \
      LC_ALL=C \
      AGY_NOW="$snap_now" \
      AGY_NOW_SEC="$snap_sec" \
      "$run_bin" "$run_dir/repo" "$run_dir/stage"
}

compare_runs() {
  cmp_a="$1"
  cmp_b="$2"
  cmp_ok=1

  if ! diff -r "$tmp/$cmp_a/stage" "$tmp/$cmp_b/stage"; then
    cmp_ok=0
  fi
  for cmp_f in history.csv daily_history.csv cap_history.csv FINDINGS.md; do
    if ! cmp "$tmp/$cmp_a/repo/$cmp_f" "$tmp/$cmp_b/repo/$cmp_f"; then
      echo "Different: $cmp_f" >&2
      cmp_ok=0
    fi
  done

  if [ "$cmp_ok" = "1" ]; then
    echo "identical"
  else
    echo "DIFFERENT" >&2
    exit 1
  fi
}

if [ "$mode" = "twice" ]; then
  run_one "$base_bin" base1
  sleep 65
  run_one "$base_bin" base2
  compare_runs base1 base2
else
  run_one "$base_bin" base
  run_one "$new_bin" new
  compare_runs base new
fi

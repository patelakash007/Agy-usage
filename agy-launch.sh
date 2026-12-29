# shellcheck shell=sh
# Startup status & atomic 5-minute local snapshot wrapper for Antigravity CLI.
# Sourced from ~/.bashrc; never modifies ~/.local/bin/agy (agy update stays safe).

agy() {
  _agy_root="$HOME/Agy-usage"
  _agy_bin="$_agy_root/blood/agy_usage"

  # Only run startup card/snapshot for interactive launches (agy, --hub, --remote-control, etc.)
  _agy_interactive=1
  _agy_skip_next=0
  for _agy_arg in "$@"; do
    if [ "$_agy_skip_next" -eq 1 ]; then
      _agy_skip_next=0
      continue
    fi
    case "$_agy_arg" in
      -h|--help|-v|--version|-p|--print|--prompt)
        _agy_interactive=0
        break
        ;;
      --add-dir|--agent|--conversation|-r|--resume|--effort|--hub-port|--input-format|--json-schema|--log-file|--mode|--model|--output-format|--print-timeout|--project|--settings)
        _agy_skip_next=1
        ;;
      -*)
        ;;
      *)
        # Positional subcommand (usage, models, update, remote-control, server, etc.)
        _agy_interactive=0
        break
        ;;
    esac
  done

  if [ "$_agy_interactive" -eq 1 ] && [ -x "$_agy_bin" ] && [ -f "$_agy_root/history.csv" ]; then
    _agy_label="agy"
    if [ "$#" -gt 0 ]; then
      _agy_label="agy $*"
    fi

    _agy_now="$(date +%s 2>/dev/null || echo 0)"
    _agy_mtime="$(stat -c %Y "$_agy_root/history.csv" 2>/dev/null || echo 0)"
    _agy_age=$(( _agy_now - _agy_mtime ))
    _agy_cooldown="${AGY_SNAP_COOLDOWN:-300}"

    if [ "${AGY_FAST:-0}" = "1" ] || [ "$_agy_age" -lt "$_agy_cooldown" ]; then
      AGY_MODE=card AGY_LAUNCH_CMD="$_agy_label" "$_agy_bin" "$_agy_root" "$_agy_root" || true
    else
      printf 'Checking live quota...\n'
      AGY_MODE=snap AGY_LAUNCH_CMD="$_agy_label" "$_agy_bin" "$_agy_root" "$_agy_root" || true
    fi
  fi

  unset _agy_root _agy_bin _agy_interactive _agy_skip_next _agy_arg _agy_label _agy_now _agy_mtime _agy_age _agy_cooldown
  command agy "$@"
}

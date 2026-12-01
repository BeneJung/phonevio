#!/bin/sh
# Claude Code hook (Stop): run the tests before Claude says it is done.
# If they fail, exit code 2 keeps Claude working and shows it the failures.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"  # where uv usually lives
cd "$CLAUDE_PROJECT_DIR" || exit 0

# Claude already got one chance to fix failing tests in this turn: let it stop and report.
active=$(uv run --extra dev python -c \
  'import json, sys; print(json.load(sys.stdin).get("stop_hook_active", False))')
[ "$active" = "True" ] && exit 0

if ! out=$(uv run --extra dev pytest -q 2>&1); then
  echo "Tests fail. Fix them before finishing, or explain why they fail:" >&2
  echo "$out" | tail -40 >&2
  exit 2
fi

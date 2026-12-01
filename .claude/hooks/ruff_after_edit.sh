#!/bin/sh
# Claude Code hook (PostToolUse on Edit/Write): lint the Python file Claude just changed.
# Claude Code passes the tool call as JSON on stdin. Exit code 2 shows the problems to Claude.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"  # where uv usually lives
cd "$CLAUDE_PROJECT_DIR" || exit 0

file=$(uv run --extra dev python -c \
  'import json, sys; print(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))')
case "$file" in
  *.py) ;;
  *) exit 0 ;;
esac
[ -f "$file" ] || exit 0

if ! out=$(uv run --extra dev ruff check --fix "$file" 2>&1); then
  echo "ruff found problems in $file (fix them):" >&2
  echo "$out" >&2
  exit 2
fi

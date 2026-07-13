#!/usr/bin/env sh
set -u
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SCRIPT_PATH="$SCRIPT_DIR/../scripts/hook.py"

if command -v python3 >/dev/null 2>&1; then
  exec python3 "$SCRIPT_PATH"
elif command -v python >/dev/null 2>&1; then
  exec python "$SCRIPT_PATH"
else
  printf '%s' '{}'
fi

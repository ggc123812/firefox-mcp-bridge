#!/usr/bin/env bash
set -eu
cd -- "$(dirname -- "$0")"
if [[ -z "${PYTHON:-}" ]]; then
  for candidate in python3.11 python3; do
    if "$candidate" -c 'import tomllib' 2>/dev/null; then
      PYTHON="$candidate"
      break
    fi
  done
fi
if [[ -z "${PYTHON:-}" ]]; then
  echo "Python 3.11+ with venv is required. Set PYTHON to its executable." >&2
  exit 1
fi
exec "$PYTHON" tools/setup_bridge.py uninstall "$@"

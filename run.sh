#!/bin/sh
# SAT Query — one-command start on Linux / macOS.
# Creates .venv on first run, installs dependencies, starts the server.
# Requires: Python 3.10+ (python3 on PATH). No Node, no database, no key.
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 not found. Install Python 3.10+ and retry." >&2
  exit 1
fi
PYVER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
case "$PYVER" in
  3.1[0-9]*|3.2*) ;;
  *)
    echo "ERROR: SAT Query needs Python 3.10+ (found $PYVER)." >&2
    exit 1
    ;;
esac

if [ ! -d .venv ]; then
  echo "Creating virtual environment (.venv)..."
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
echo "Starting SAT Query at http://127.0.0.1:8000/  (docs: /docs)"
echo "Stop with Ctrl+C."
.venv/bin/uvicorn backend.main:app --reload --port 8000

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d pids ]; then
    for p in pids/*.pid; do
        [ -f "$p" ] || continue
        pid=$(cat "$p")
        kill "$pid" 2>/dev/null || true
        rm -f "$p"
    done
fi
pkill -f "uvicorn services\." 2>/dev/null || true
pkill -f "uvicorn app.main:app --port 9000" 2>/dev/null || true
pkill -f "uvicorn app.main:app --port 9000 --host 127.0.0.1" 2>/dev/null || true
pkill -f "kepler-twin/.venv/bin/python -m uvicorn app.main:app" 2>/dev/null || true
echo "stopped."

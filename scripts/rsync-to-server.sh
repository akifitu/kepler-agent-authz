#!/usr/bin/env bash
set -euo pipefail

DEST="${1:-}"

if [ -z "$DEST" ]; then
  echo "usage: bash scripts/rsync-to-server.sh <user@host:/absolute/path>" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

rsync -az \
  --exclude ".git/" \
  --exclude ".env" \
  --exclude ".env.prod" \
  --exclude ".venv/" \
  --exclude "kepler-twin/.venv/" \
  --exclude "mobile-app/.dart_tool/" \
  --exclude "mobile-app/build/" \
  --exclude "runtime/" \
  --exclude "logs/" \
  --exclude "pids/" \
  --exclude ".pytest_cache/" \
  --exclude ".ruff_cache/" \
  "$ROOT/" "$DEST"

echo "synced project to $DEST"

#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST_DIR="${1:-$ROOT/runtime/backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$DEST_DIR/notkepler-backup-$STAMP.tar.gz"

mkdir -p "$DEST_DIR"

tar -czf "$OUT" \
  -C "$ROOT" \
  .env.prod \
  runtime/auth \
  runtime/kepler \
  runtime/keys \
  runtime/audit

chmod 600 "$OUT"
echo "backup written: $OUT"

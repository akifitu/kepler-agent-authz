#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
rm -f audit/storage/*.jsonl
echo "audit storage cleared."

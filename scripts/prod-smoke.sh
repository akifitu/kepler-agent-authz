#!/usr/bin/env bash
set -euo pipefail

DOMAIN="${1:-notkepler.app}"

check() {
  local name=$1
  local url=$2
  echo "[check] $name $url"
  curl -fsS "$url" >/dev/null
}

check auth "https://auth.$DOMAIN/healthz"
check gateway "https://gateway.$DOMAIN/healthz"
check kepler "https://kepler.$DOMAIN/healthz"

echo "production smoke passed for $DOMAIN"

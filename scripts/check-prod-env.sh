#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="${1:-$ROOT/.env.prod}"

if [ ! -f "$ENV_FILE" ]; then
  echo "missing env file: $ENV_FILE" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

failures=0

fail() {
  echo "[FAIL] $1" >&2
  failures=$((failures + 1))
}

require() {
  local name=$1
  if [ -z "${!name:-}" ]; then
    fail "$name is required"
  fi
}

not_placeholder() {
  local name=$1
  local value="${!name:-}"
  if [[ "$value" == CHANGE_ME* || "$value" == dev-* || "$value" == "dev-only-change-me" ]]; then
    fail "$name still contains a development/placeholder value"
  fi
}

for name in \
  APP_ENV ROOT_DOMAIN AUTH_DOMAIN GATEWAY_DOMAIN KEPLER_DOMAIN ACME_EMAIL \
  AUTH_JWT_ISSUER GATEWAY_EXPECTED_ISSUER AUTH_GATEWAY_SERVICE_TOKEN \
  GATEWAY_AUTH_SERVER_SERVICE_TOKEN AUTH_ADMIN_TOKEN MOBILE_AUTH_ADMIN_TOKEN \
  KEPLER_TWIN_SERVICE_TOKEN GATEWAY_KEPLER_SERVICE_TOKEN KEPLER_TWIN_SESSION_SECRET; do
  require "$name"
done

for name in \
  AUTH_GATEWAY_SERVICE_TOKEN GATEWAY_AUTH_SERVER_SERVICE_TOKEN AUTH_ADMIN_TOKEN \
  MOBILE_AUTH_ADMIN_TOKEN KEPLER_TWIN_SERVICE_TOKEN GATEWAY_KEPLER_SERVICE_TOKEN \
  KEPLER_TWIN_SESSION_SECRET; do
  not_placeholder "$name"
done

[ "${APP_ENV:-}" = "production" ] || fail "APP_ENV must be production"
[[ "${AUTH_JWT_ISSUER:-}" == https://* ]] || fail "AUTH_JWT_ISSUER must use https"
[ "${AUTH_JWT_ISSUER:-}" = "${GATEWAY_EXPECTED_ISSUER:-}" ] || fail "AUTH_JWT_ISSUER and GATEWAY_EXPECTED_ISSUER must match"
[ "${AUTH_GATEWAY_SERVICE_TOKEN:-}" = "${GATEWAY_AUTH_SERVER_SERVICE_TOKEN:-}" ] || fail "Auth/Gateway service tokens must match"
[ "${KEPLER_TWIN_SERVICE_TOKEN:-}" = "${GATEWAY_KEPLER_SERVICE_TOKEN:-}" ] || fail "Kepler/Gateway service tokens must match"
[ "${AUTH_ADMIN_TOKEN:-}" = "${MOBILE_AUTH_ADMIN_TOKEN:-}" ] || fail "Auth/Mobile admin tokens must match"
[ "${AUTH_AUTO_APPROVE:-}" = "false" ] || fail "AUTH_AUTO_APPROVE must be false"
[ "${GATEWAY_STUB_PDP:-}" = "false" ] || fail "GATEWAY_STUB_PDP must be false"
[ "${KEPLER_TWIN_SESSION_COOKIE_SECURE:-}" = "true" ] || fail "Kepler secure session cookie must be enabled"

if [ "$failures" -gt 0 ]; then
  exit 1
fi

echo "production env looks valid: $ENV_FILE"

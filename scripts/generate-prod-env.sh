#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DOMAIN="${1:-notkepler.app}"
ACME_EMAIL="${2:-}"
OUT="${3:-$ROOT/.env.prod}"

if [ -z "$ACME_EMAIL" ]; then
  echo "usage: bash scripts/generate-prod-env.sh <domain> <acme-email> [output-file]" >&2
  exit 2
fi

if [ -f "$OUT" ]; then
  echo "refusing to overwrite existing file: $OUT" >&2
  exit 1
fi

require_openssl() {
  if ! command -v openssl >/dev/null 2>&1; then
    echo "openssl is required to generate production secrets" >&2
    exit 1
  fi
}

secret() {
  openssl rand -hex 32
}

require_openssl
umask 077
mkdir -p "$ROOT/runtime/auth" "$ROOT/runtime/kepler" "$ROOT/runtime/keys" "$ROOT/runtime/audit" "$ROOT/runtime/backups"

AUTH_GATEWAY_SERVICE_TOKEN="$(secret)"
KEPLER_SERVICE_TOKEN="$(secret)"
AUTH_ADMIN_TOKEN="$(secret)"
KEPLER_SESSION_SECRET="$(secret)$(secret)"

cat > "$OUT" <<EOF
APP_ENV=production
ROOT_DOMAIN=$DOMAIN
AUTH_DOMAIN=auth.$DOMAIN
GATEWAY_DOMAIN=gateway.$DOMAIN
KEPLER_DOMAIN=kepler.$DOMAIN
ACME_EMAIL=$ACME_EMAIL

AUTH_JWT_ISSUER=https://auth.$DOMAIN
GATEWAY_EXPECTED_ISSUER=https://auth.$DOMAIN
GATEWAY_EXPECTED_AUDIENCE=kepler-gateway

AUTH_DB_PATH=/data/auth/auth.sqlite3
AUTH_JWT_SIGNING_KEY_PATH=/data/keys/auth_ed25519.pem
AUTH_JWT_KEY_ID=notkepler-auth-2026
AUTH_JWT_ALG=EdDSA
AUTH_DEFAULT_TOKEN_TTL=3600
AUTH_APPROVAL_REQUEST_TTL=120
AUTH_MOBILE_SESSION_TTL=43200
AUTH_MOBILE_PUSH_WEBHOOK_URL=http://mobile:8005/_webhook/push
AUTH_AUTO_APPROVE=false
AUTH_GATEWAY_SERVICE_TOKEN=$AUTH_GATEWAY_SERVICE_TOKEN
AUTH_ADMIN_TOKEN=$AUTH_ADMIN_TOKEN

GATEWAY_AUTH_SERVER_URL=http://auth:8001
GATEWAY_PDP_URL=http://pdp:8002
GATEWAY_KEPLER_URL=http://kepler-twin:9000
GATEWAY_AUTH_SERVER_SERVICE_TOKEN=$AUTH_GATEWAY_SERVICE_TOKEN
GATEWAY_KEPLER_SERVICE_TOKEN=$KEPLER_SERVICE_TOKEN
GATEWAY_INTROSPECTION_CACHE_TTL=30
GATEWAY_STEP_UP_FRESHNESS_SECONDS=120
GATEWAY_IDEMPOTENCY_TTL_SECONDS=300
GATEWAY_STUB_PDP=false

PDP_AUTH_SERVER_URL=http://auth:8001
PDP_POLICY_FILE_PATH=/app/config/policies/default.yaml
PDP_RISK_CONFIG_PATH=/app/config/risk-signals.yaml

KEPLER_TWIN_DB_PATH=/data/kepler-twin.sqlite3
KEPLER_TWIN_SESSION_SECRET=$KEPLER_SESSION_SECRET
KEPLER_TWIN_SESSION_COOKIE_SECURE=true
KEPLER_TWIN_SERVICE_TOKEN=$KEPLER_SERVICE_TOKEN

MOBILE_AUTH_SERVER_URL=http://auth:8001
MOBILE_DEVICE_KEY_PATH=/data/keys/mobile_device.pem
MOBILE_DEFAULT_USER_ID=user-alice
MOBILE_DEVICE_ID=device-demo-001
MOBILE_AUTH_ADMIN_TOKEN=$AUTH_ADMIN_TOKEN

AUDIT_LOG_PATH=/audit
LOG_LEVEL=INFO
EOF

chmod 600 "$OUT"
echo "wrote $OUT"
echo "created runtime directories under $ROOT/runtime"

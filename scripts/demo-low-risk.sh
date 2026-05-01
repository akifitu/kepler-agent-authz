#!/usr/bin/env bash
# End-to-end low-risk demo: agent → CIBA token request → mobile approves →
# agent polls for token → action through gateway → Kepler → response.
set -euo pipefail
cd "$(dirname "$0")/.."

AS=${AS:-http://127.0.0.1:8001}
GW=${GW:-http://127.0.0.1:8000}
MOB=${MOB:-http://127.0.0.1:8005}

CLIENT_ID=${CLIENT_ID:-agent-schedule-viewer}
CLIENT_SECRET=${CLIENT_SECRET:-local-dev-viewer-secret}
USER=${USER_HINT:-user-alice}
# Kepler Twin student_number for user-alice; keep in sync with
# services/auth_server/data/seed-data.yaml.
STUDENT=${STUDENT_ID:-090220101}

echo "[1] agent initiates CIBA (scope=schedule.read)"
CIBA_JSON=$(curl -fsS -X POST "$AS/v1/authz/ciba" -H "Content-Type: application/json" -d "{
    \"client_id\": \"$CLIENT_ID\",
    \"client_secret\": \"$CLIENT_SECRET\",
    \"user_hint\": \"$USER\",
    \"scope\": \"schedule.read\"
}")
echo "$CIBA_JSON"
AUTH_REQ_ID=$(echo "$CIBA_JSON" | python3 -c "import json,sys; print(json.load(sys.stdin)['auth_req_id'])")

echo "[2] mobile approves"
sleep 1
curl -fsS -X POST "$MOB/approvals/$AUTH_REQ_ID/approve" | python3 -m json.tool

echo "[3] agent polls /v1/authz/token"
sleep 1
TOKEN_JSON=$(curl -fsS -X POST "$AS/v1/authz/token" -H "Content-Type: application/json" -d "{
    \"client_id\": \"$CLIENT_ID\",
    \"client_secret\": \"$CLIENT_SECRET\",
    \"auth_req_id\": \"$AUTH_REQ_ID\"
}")
echo "$TOKEN_JSON" | python3 -m json.tool
ACCESS_TOKEN=$(echo "$TOKEN_JSON" | python3 -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

echo "[4] agent calls Gateway /v1/actions/schedule.read"
curl -fsS -X POST "$GW/v1/actions/schedule.read" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -H "Content-Type: application/json" \
    -d "{\"resource\": {\"student_id\": \"$STUDENT\"}}" | python3 -m json.tool

echo "[done]"

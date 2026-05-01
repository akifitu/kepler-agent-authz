#!/usr/bin/env bash
# End-to-end high-risk demo: course.add with action_binding + single-use token.
set -euo pipefail
cd "$(dirname "$0")/.."

AS=${AS:-http://127.0.0.1:8001}
GW=${GW:-http://127.0.0.1:8000}
MOB=${MOB:-http://127.0.0.1:8005}
DPKEY=${DPKEY:-/tmp/kepler-high-risk-dpop.pem}
PY=${PYTHON_BIN:-./.venv/bin/python}

CLIENT_ID=${CLIENT_ID:-agent-course-helper}
CLIENT_SECRET=${CLIENT_SECRET:-local-dev-helper-secret}
USER=${USER_HINT:-user-alice}
# Kepler Twin student_number / CRN; keep in sync with kepler-twin seed data.
STUDENT=${STUDENT_ID:-090220101}
# CRN 21631 = Devre ve Sistem Analizi (Pazartesi 13:30–16:29). Alice's
# seeded schedule leaves this slot free, so the first-run demo succeeds.
# Override with COURSE_ID=... as needed.
COURSE=${COURSE_ID:-21631}

echo "[1] agent initiates CIBA (action=course.add, resource={$STUDENT,$COURSE}) — high risk"
CIBA_JSON=$(curl -fsS -X POST "$AS/v1/authz/ciba" -H "Content-Type: application/json" -d "{
    \"client_id\": \"$CLIENT_ID\",
    \"client_secret\": \"$CLIENT_SECRET\",
    \"user_hint\": \"$USER\",
    \"scope\": \"course.add\",
    \"action\": \"course.add\",
    \"resource\": {\"type\": \"enrollment\", \"student_id\": \"$STUDENT\", \"course_id\": \"$COURSE\"},
    \"binding_message\": \"Enroll $STUDENT into $COURSE\"
}")
echo "$CIBA_JSON"
AUTH_REQ_ID=$(echo "$CIBA_JSON" | python3 -c "import json,sys; print(json.load(sys.stdin)['auth_req_id'])")

echo "[2] user approves on mobile simulator"
sleep 1
curl -fsS -X POST "$MOB/approvals/$AUTH_REQ_ID/approve" | python3 -m json.tool

echo "[3] agent exchanges auth_req_id for single-use action-bound token"
sleep 1
DPOP_TOKEN=$(PYTHONPATH="$PWD" "$PY" scripts/dpop_proof.py --method POST --url "$AS/v1/authz/token" --key-path "$DPKEY")
TOKEN_JSON=$(curl -fsS -X POST "$AS/v1/authz/token" -H "DPoP: $DPOP_TOKEN" -H "Content-Type: application/json" -d "{
    \"client_id\": \"$CLIENT_ID\",
    \"client_secret\": \"$CLIENT_SECRET\",
    \"auth_req_id\": \"$AUTH_REQ_ID\"
}")
echo "$TOKEN_JSON" | python3 -m json.tool
ACCESS_TOKEN=$(echo "$TOKEN_JSON" | python3 -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

echo "[4] agent calls Gateway /v1/actions/course.add  (permit)"
DPOP_ACTION=$(PYTHONPATH="$PWD" "$PY" scripts/dpop_proof.py --method POST --url "$GW/v1/actions/course.add" --key-path "$DPKEY" --access-token "$ACCESS_TOKEN")
curl -fsS -X POST "$GW/v1/actions/course.add" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -H "DPoP: $DPOP_ACTION" \
    -H "Content-Type: application/json" \
    -d "{\"resource\": {\"student_id\": \"$STUDENT\", \"course_id\": \"$COURSE\"}}" | python3 -m json.tool

echo "[5] second call with same token  (expected: 403 consent.exhausted)"
set +e
DPOP_ACTION_2=$(PYTHONPATH="$PWD" "$PY" scripts/dpop_proof.py --method POST --url "$GW/v1/actions/course.add" --key-path "$DPKEY" --access-token "$ACCESS_TOKEN")
curl -s -X POST "$GW/v1/actions/course.add" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -H "DPoP: $DPOP_ACTION_2" \
    -H "Content-Type: application/json" \
    -d "{\"resource\": {\"student_id\": \"$STUDENT\", \"course_id\": \"$COURSE\"}}" \
    -w "\nHTTP %{http_code}\n"
set -e

echo "[done]"

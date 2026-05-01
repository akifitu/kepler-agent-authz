#!/usr/bin/env bash
# Cross-user access attempts.
#
# Two illustrative paths:
#   (A) A low-risk subject-bound read (schedule.read) where the agent *asks*
#       for student 090220102 but the Gateway's resource hardening silently
#       pins the student_id back to the token subject (Alice's Kepler id). The
#       attempt to read Bob's schedule is neutralized before PDP is even asked.
#   (B) A high-risk action-bound token (course.add) whose token.resource was
#       bound to Alice. The agent tries to redirect the write to student
#       090220102 and the Gateway's action-binding check returns 403
#       (resource_subject_mismatch) *before* any call to Kepler.
#
# Together these demonstrate that the delegated token's subject binding is
# enforced at the Gateway in both "passive" (pinning) and "active" (403)
# variants, per the thesis freeze checklist.
set -euo pipefail
cd "$(dirname "$0")/.."

AS=http://127.0.0.1:8001
GW=http://127.0.0.1:8000
MOB=http://127.0.0.1:8005

VIEWER_ID=agent-schedule-viewer
VIEWER_SECRET=local-dev-viewer-secret
HELPER_ID=agent-course-helper
HELPER_SECRET=local-dev-helper-secret

# ---- (A) low-risk subject-bound pinning --------------------------------------
echo "[A1] CIBA for user-alice, scope=schedule.read"
AR=$(curl -fsS -X POST "$AS/v1/authz/ciba" -H "Content-Type: application/json" \
    -d "{\"client_id\":\"$VIEWER_ID\",\"client_secret\":\"$VIEWER_SECRET\",\"user_hint\":\"user-alice\",\"scope\":\"schedule.read\"}" \
    | python3 -c "import json,sys;print(json.load(sys.stdin)['auth_req_id'])")
curl -fsS -X POST "$MOB/approvals/$AR/approve" >/dev/null
TOKEN=$(curl -fsS -X POST "$AS/v1/authz/token" -H "Content-Type: application/json" \
    -d "{\"client_id\":\"$VIEWER_ID\",\"client_secret\":\"$VIEWER_SECRET\",\"auth_req_id\":\"$AR\"}" \
    | python3 -c "import json,sys;print(json.load(sys.stdin)['access_token'])")

echo "[A2] agent asks for student 090220102 (user-bob) on an Alice-bound token"
RESP=$(curl -s -X POST "$GW/v1/actions/schedule.read" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"resource": {"student_id": "090220102"}}')
STUDENT_IN_RESP=$(echo "$RESP" | python3 -c "
import json,sys
try:
    d=json.load(sys.stdin)
    print(d.get('data',{}).get('student_number'))
except Exception:
    print('(non-json response)')
")
echo "    → Kepler returned schedule for student_number=$STUDENT_IN_RESP"
echo "      (expected: 090220101 — resource hardening pinned subject)"

# ---- (B) high-risk action-bound 403 -----------------------------------------
echo
echo "[B1] CIBA for course.add bound to {alice, CRN 21513}"
AR=$(curl -fsS -X POST "$AS/v1/authz/ciba" -H "Content-Type: application/json" \
    -d "{\"client_id\":\"$HELPER_ID\",\"client_secret\":\"$HELPER_SECRET\",\"user_hint\":\"user-alice\",\"scope\":\"course.add\",\"action\":\"course.add\",\"resource\":{\"type\":\"enrollment\",\"student_id\":\"090220101\",\"course_id\":\"21513\"},\"binding_message\":\"Enroll 090220101 into 21513\"}" \
    | python3 -c "import json,sys;print(json.load(sys.stdin)['auth_req_id'])")
curl -fsS -X POST "$MOB/approvals/$AR/approve" >/dev/null
TOKEN=$(curl -fsS -X POST "$AS/v1/authz/token" -H "Content-Type: application/json" \
    -d "{\"client_id\":\"$HELPER_ID\",\"client_secret\":\"$HELPER_SECRET\",\"auth_req_id\":\"$AR\"}" \
    | python3 -c "import json,sys;print(json.load(sys.stdin)['access_token'])")

echo "[B2] agent redirects the write to student 090220102"
set +e
curl -s -X POST "$GW/v1/actions/course.add" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"resource": {"student_id": "090220102", "course_id": "21513"}}' \
    -w "\nHTTP %{http_code}\n"
set -e
echo "(expected: HTTP 403 resource_subject_mismatch)"

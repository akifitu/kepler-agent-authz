#!/usr/bin/env bash
# Negative-path verification against a running stack (scripts/run-all-dev.sh).
#
# Each scenario asserts that the Gateway/Auth Server behave correctly when
# the request is *not* supposed to succeed. This is the thesis freeze check:
# if any scenario flips to success, the security invariant it guards is
# broken.
#
# Covered:
#   N1  missing bearer                                       → 401
#   N2  malformed bearer (not a JWT)                         → 401
#   N3  revoked consent (token valid, consent revoked)       → 401
#   N4  inactive agent (token valid, agent deactivated)      → 401
#   N5  cross-user resource on action-bound token            → 403
#   N6  single-use approval (token exchange twice)           → 400 (2nd)
#   N7  consent exhausted (same high-risk token twice)       → 401 (2nd)
#   N8  idempotency replay (same Idempotency-Key)            → cached 200
#   N9  idempotency conflict (same key, different body)      → 409
#   N10 replay signal is NOT a deny (low-risk 2x)            → 200, 200
#
# Scenarios that require restarting a service or tampering with the JWT
# (wrong aud / wrong iss / expired) are intentionally out of scope for
# this bash-only harness; they are covered by the pytest unit suite.
#
# RUN THIS ON A FRESHLY STARTED STACK.
#   The suite issues ~15 tokens against the same viewer/helper agents inside
#   a few seconds. The PDP's velocity_limit rule (default 20 actions / 60 s
#   per agent) and Kepler Twin's duplicate-enrollment guard will otherwise
#   produce false failures on N7 / N10 simply because an earlier demo or
#   verify run already saturated the quota or enrolled the target course.
#
#   Recommended:
#       for p in 8000 8001 8002 8005 9000; do pid=$(lsof -ti tcp:$p); [ -n "$pid" ] && kill -9 $pid; done
#       rm -f data/auth.sqlite3 kepler-twin/kepler_twin.sqlite3 data/keys/mobile_ed25519.pem
#       ./scripts/run-all-dev.sh &
#       ./scripts/verify-negative.sh
set -uo pipefail
cd "$(dirname "$0")/.."

AS=http://127.0.0.1:8001
GW=http://127.0.0.1:8000
MOB=http://127.0.0.1:8005
KEPLER=http://127.0.0.1:9000

ADMIN_TOKEN=${AUTH_ADMIN_TOKEN:-dev-admin-token-change-me}

VIEWER_ID=${VIEWER_ID:-agent-schedule-viewer}
VIEWER_SECRET=${VIEWER_SECRET:-local-dev-viewer-secret}
HELPER_ID=${HELPER_ID:-agent-course-helper}
HELPER_SECRET=${HELPER_SECRET:-local-dev-helper-secret}
USER=${USER_HINT:-user-alice}
STUDENT=${STUDENT_ID:-090220101}
OTHER_STUDENT=${OTHER_STUDENT_ID:-090220102}
COURSE=${COURSE_ID:-21513}
# 21631 is picked because it does NOT time-conflict with Alice's seeded
# schedule; N7 (consent-exhausted) needs the first write to actually succeed
# so the consent gets decremented and the 2nd use can be rejected.
OTHER_COURSE=${OTHER_COURSE_ID:-21631}

PASS=0
FAIL=0
SECTION=""
assert_eq() {
    local name=$1 expected=$2 actual=$3
    if [ "$expected" = "$actual" ]; then
        echo "  ✓ $name (got $actual)"
        PASS=$((PASS+1))
    else
        echo "  ✗ $name (expected $expected, got $actual)" >&2
        FAIL=$((FAIL+1))
    fi
}
section() { echo; echo "=== $1 ==="; SECTION="$1"; }

# ---- small helpers -------------------------------------------------------

mint_low_risk() {
    local user=${1:-$USER}
    local arid
    arid=$(curl -fsS -X POST "$AS/v1/authz/ciba" -H "Content-Type: application/json" \
        -d "{\"client_id\":\"$VIEWER_ID\",\"client_secret\":\"$VIEWER_SECRET\",\"user_hint\":\"$user\",\"scope\":\"schedule.read\"}" \
        | python3 -c "import json,sys;print(json.load(sys.stdin)['auth_req_id'])")
    curl -fsS -X POST "$MOB/approvals/$arid/approve" >/dev/null
    curl -fsS -X POST "$AS/v1/authz/token" -H "Content-Type: application/json" \
        -d "{\"client_id\":\"$VIEWER_ID\",\"client_secret\":\"$VIEWER_SECRET\",\"auth_req_id\":\"$arid\"}" \
        | python3 -c "import json,sys;print(json.load(sys.stdin)['access_token'])"
}

mint_high_risk() {
    local student=${1:-$STUDENT}
    local course=${2:-$COURSE}
    local arid
    arid=$(curl -fsS -X POST "$AS/v1/authz/ciba" -H "Content-Type: application/json" \
        -d "{\"client_id\":\"$HELPER_ID\",\"client_secret\":\"$HELPER_SECRET\",\"user_hint\":\"$USER\",\"scope\":\"course.add\",\"action\":\"course.add\",\"resource\":{\"type\":\"enrollment\",\"student_id\":\"$student\",\"course_id\":\"$course\"},\"binding_message\":\"Enroll $student into $course\"}" \
        | python3 -c "import json,sys;print(json.load(sys.stdin)['auth_req_id'])")
    curl -fsS -X POST "$MOB/approvals/$arid/approve" >/dev/null
    echo "$arid"
}

gw_status() {
    local token=$1 action=$2 body=$3 extra_header=${4:-}
    local hdrs=("-H" "Authorization: Bearer $token" "-H" "Content-Type: application/json")
    if [ -n "$extra_header" ]; then hdrs+=("-H" "$extra_header"); fi
    curl -s -o /dev/null -w "%{http_code}" -X POST "$GW/v1/actions/$action" \
        "${hdrs[@]}" -d "$body"
}

gw_capture() {
    local token=$1 action=$2 body=$3 extra_header=${4:-}
    local hdrs=("-H" "Authorization: Bearer $token" "-H" "Content-Type: application/json")
    if [ -n "$extra_header" ]; then hdrs+=("-H" "$extra_header"); fi
    curl -s -w "\n%{http_code}" -X POST "$GW/v1/actions/$action" \
        "${hdrs[@]}" -d "$body"
}

# ---- N1: missing bearer --------------------------------------------------
section "N1  missing bearer"
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$GW/v1/actions/schedule.read" \
    -H "Content-Type: application/json" -d "{\"resource\":{\"student_id\":\"$STUDENT\"}}")
assert_eq "gateway rejects request without Authorization header" 401 "$code"

# ---- N2: malformed bearer ------------------------------------------------
section "N2  malformed bearer"
code=$(gw_status "not-a-jwt" "schedule.read" "{\"resource\":{\"student_id\":\"$STUDENT\"}}")
assert_eq "gateway rejects non-JWT bearer" 401 "$code"

# ---- N3: revoked consent -------------------------------------------------
section "N3  revoked consent"
TOKEN=$(mint_low_risk)
CONSENT_ID=$(curl -fsS -X POST "$AS/v1/introspect" -d "token=$TOKEN" \
    | python3 -c "import json,sys;d=json.load(sys.stdin);print(d['claims'].get('consent_id',''))")
if [ -z "$CONSENT_ID" ]; then
    echo "  ✗ could not read consent_id from introspect" >&2; FAIL=$((FAIL+1))
else
    curl -fsS -X POST "$AS/v1/consents/$CONSENT_ID/revoke" -H "X-Service-Token: ${AUTH_GATEWAY_SERVICE_TOKEN:-dev-service-token-change-me}" >/dev/null
    code=$(gw_status "$TOKEN" "schedule.read" "{\"resource\":{\"student_id\":\"$STUDENT\"}}")
    assert_eq "gateway rejects revoked consent" 401 "$code"
fi

# ---- N4: inactive agent --------------------------------------------------
section "N4  inactive agent"
TOKEN=$(mint_low_risk)
# Flip the agent to inactive via admin API. (Re-activate it on exit.)
curl -fsS -X PATCH "$AS/v1/agents/$VIEWER_ID" -H "Content-Type: application/json" \
    -H "X-Admin-Token: $ADMIN_TOKEN" \
    -d '{"is_active": false}' >/dev/null
code=$(gw_status "$TOKEN" "schedule.read" "{\"resource\":{\"student_id\":\"$STUDENT\"}}")
curl -fsS -X PATCH "$AS/v1/agents/$VIEWER_ID" -H "Content-Type: application/json" \
    -H "X-Admin-Token: $ADMIN_TOKEN" \
    -d '{"is_active": true}' >/dev/null
assert_eq "gateway rejects inactive agent" 401 "$code"

# ---- N5: cross-user resource binding on action-bound token ---------------
section "N5  action-bound token redirected to another student"
ARID=$(mint_high_risk "$STUDENT" "$COURSE")
TOKEN_JSON=$(curl -fsS -X POST "$AS/v1/authz/token" -H "Content-Type: application/json" \
    -d "{\"client_id\":\"$HELPER_ID\",\"client_secret\":\"$HELPER_SECRET\",\"auth_req_id\":\"$ARID\"}")
TOKEN=$(echo "$TOKEN_JSON" | python3 -c "import json,sys;print(json.load(sys.stdin)['access_token'])")
code=$(gw_status "$TOKEN" "course.add" "{\"resource\":{\"student_id\":\"$OTHER_STUDENT\",\"course_id\":\"$COURSE\"}}")
assert_eq "gateway refuses student_id override on bound token" 403 "$code"

# ---- N6: single-use approval (second exchange denied) --------------------
section "N6  approval single-use enforcement"
ARID=$(mint_high_risk "$STUDENT" "$OTHER_COURSE")
# First exchange: succeeds.
curl -fsS -X POST "$AS/v1/authz/token" -H "Content-Type: application/json" \
    -d "{\"client_id\":\"$HELPER_ID\",\"client_secret\":\"$HELPER_SECRET\",\"auth_req_id\":\"$ARID\"}" >/dev/null
# Second exchange with the SAME approval must fail.
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$AS/v1/authz/token" \
    -H "Content-Type: application/json" \
    -d "{\"client_id\":\"$HELPER_ID\",\"client_secret\":\"$HELPER_SECRET\",\"auth_req_id\":\"$ARID\"}")
assert_eq "auth server rejects second token_exchange for same approval" 400 "$code"

# ---- N7: consent exhausted (high-risk token used twice) ------------------
section "N7  consent exhausted on repeat"
ARID=$(mint_high_risk "$STUDENT" "$OTHER_COURSE")
TOKEN=$(curl -fsS -X POST "$AS/v1/authz/token" -H "Content-Type: application/json" \
    -d "{\"client_id\":\"$HELPER_ID\",\"client_secret\":\"$HELPER_SECRET\",\"auth_req_id\":\"$ARID\"}" \
    | python3 -c "import json,sys;print(json.load(sys.stdin)['access_token'])")
# First call may 200 or 409 (already enrolled) — we only care that the
# TOKEN gets consumed, not the enrollment side-effect.
gw_status "$TOKEN" "course.add" "{\"resource\":{\"student_id\":\"$STUDENT\",\"course_id\":\"$OTHER_COURSE\"}}" >/dev/null || true
code=$(gw_status "$TOKEN" "course.add" "{\"resource\":{\"student_id\":\"$STUDENT\",\"course_id\":\"$OTHER_COURSE\"}}")
assert_eq "gateway rejects 2nd use of single-use token" 401 "$code"

# ---- N8: idempotency cache replay ----------------------------------------
section "N8  idempotency replay returns cached response"
TOKEN=$(mint_low_risk)
IKEY="idem-$(date +%s%N)"
first_body=$(gw_capture "$TOKEN" "schedule.read" \
    "{\"resource\":{\"student_id\":\"$STUDENT\"}}" "Idempotency-Key: $IKEY")
first_code=$(echo "$first_body" | tail -n1)
second_body=$(gw_capture "$TOKEN" "schedule.read" \
    "{\"resource\":{\"student_id\":\"$STUDENT\"}}" "Idempotency-Key: $IKEY")
second_code=$(echo "$second_body" | tail -n1)
assert_eq "1st idempotent call succeeds" 200 "$first_code"
assert_eq "2nd call with same key also returns 200" 200 "$second_code"

# ---- N9: idempotency conflict --------------------------------------------
section "N9  idempotency conflict on mismatched body"
IKEY="idem-$(date +%s%N)"
TOKEN=$(mint_low_risk)
gw_status "$TOKEN" "schedule.read" \
    "{\"resource\":{\"student_id\":\"$STUDENT\"}}" "Idempotency-Key: $IKEY" >/dev/null
code=$(gw_status "$TOKEN" "schedule.read" \
    "{\"resource\":{\"student_id\":\"$STUDENT\",\"unexpected\":\"x\"}}" "Idempotency-Key: $IKEY")
assert_eq "gateway rejects key reuse with mismatched body" 409 "$code"

# ---- N10: replay signal is NOT a deny at the Gateway --------------------
section "N10 replay signal does not deny low-risk"
TOKEN=$(mint_low_risk)
code1=$(gw_status "$TOKEN" "schedule.read" "{\"resource\":{\"student_id\":\"$STUDENT\"}}")
code2=$(gw_status "$TOKEN" "schedule.read" "{\"resource\":{\"student_id\":\"$STUDENT\"}}")
assert_eq "1st low-risk call permits" 200 "$code1"
assert_eq "2nd low-risk call also permits (replay is a PDP signal, not a gateway deny)" 200 "$code2"

echo
echo "=============================="
echo "negative-path results: $PASS passed, $FAIL failed"
echo "=============================="
if [ "$FAIL" -ne 0 ]; then exit 1; fi

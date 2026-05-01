# End-to-End Test Harness

Proves that the Kepler authorization infrastructure is independent of any
specific agent framework: the tests impersonate an arbitrary HTTP client and
exercise the full delegation path.

Each test run boots all five FastAPI apps inside the same process (no Docker
required) and wires them together via `httpx.ASGITransport`. This is fast,
deterministic, and independent of port availability.

## What's Proven

| Scenario | What it shows |
| - | - |
| `test_low_risk_happy_path.py` | CIBA → mobile approve → token → gateway → Kepler end-to-end, `act` claim ≠ `sub`. |
| `test_high_risk_course_add.py` | Action-bound single-use JWT; second call yields `consent.exhausted`. |
| `test_missing_token.py` | Gateway rejects 401 without bearer. |
| `test_scope_escalation.py` | PDP denies an action whose scope is not in the token. |
| `test_cross_user_access.py` | `resource_ownership` rule blocks user-alice's token reaching student-bob. |
| `test_mobile_deny.py` | Mobile deny → `access_denied` on token exchange. |
| `test_action_binding_mismatch.py` | Token bound to CS401 cannot be used for CS305. |
| `test_audit_chain.py` | `request_id` correlation across all 5 services + event ordering. |
| `test_revoked_consent.py` | Consent revoke propagates through introspection → gateway deny. |

Run: `pytest -v`.

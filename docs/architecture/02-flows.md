# Data Flows (detailed)

## Flow A — Low-Risk Read (`schedule.read`)

```
Agent                          Auth Server                          Mobile
  |                               |                                   |
  | POST /v1/authz/ciba           |                                   |
  | { client_id, client_secret,   |                                   |
  |   user_hint, scope }          |                                   |
  |------------------------------>|                                   |
  |  200 {auth_req_id}            |                                   |
  |<------------------------------|                                   |
  |                               | push /_webhook/push --------->    |
  |                               |                                   |
  |                               |  <-- approve signed decision ---  |
  | POST /v1/authz/token          |                                   |
  |------------------------------>|                                   |
  |  200 { access_token (JWT) }   |                                   |
  |<------------------------------|                                   |

Agent                          Gateway                PDP              Kepler
  | POST /v1/actions/schedule.read                                      |
  |--------------->|                                                     |
  | Bearer JWT     | -- JWT verify + introspect                         |
  |                |------>| decide(...)                                 |
  |                |<------| permit + obligation(consent.consume)        |
  |                |---->| GET /students/{id}/schedule                   |
  |                |<----| 200 {...}                                     |
  |                |-- execute obligations -> /consents/{id}/consume     |
  |<---------------|                                                     |
```

## Flow B — High-Risk Write (`course.add`)

Same framing as Flow A, plus:

1. CIBA request carries `action`, `resource`, `binding_message`.
2. Mobile prompt displays `[HIGH RISK]` + `binding_message` verbatim.
3. Auth Server mints a JWT with `action`, `resource`, `max_uses=1`,
   `risk_tier="high"`, ≤5-min TTL.
4. Gateway disables introspection caching for high-risk tokens.
5. PDP runs `action_binding_match` after `scope_match`.
6. On success, `consent.consume` obligation moves consent to
   `exhausted` (single-use). Any replay → 403 `consent.exhausted`.

## Flow C — Mobile Deny / Expiry

```
Mobile deny  -> AuthServer marks ApprovalRequest "denied"
Agent /v1/authz/token -> 400 { error: "access_denied" }

Expiry path:
Auth Server periodically (on next poll) marks ApprovalRequest "expired"
if expires_at <= now AND still pending.
Agent /v1/authz/token -> 400 { error: "expired_token" }
```

## Flow D — Consent Revocation

```
User (admin UX) -> POST /v1/consents/{id}/revoke
-> Consent.status = "revoked"

Agent -> Gateway -> Gateway introspect -> Auth Server returns active=false
      <- reason "consent.revoked"
Gateway -> 401
```

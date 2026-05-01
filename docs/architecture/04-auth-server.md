# Auth Server

The Auth Server is the system's **identity, delegation, consent, token and
approval hub**. Every other component in the pipeline (Gateway, PDP, Mobile
Simulator, Kepler Twin) trusts it to answer the question *"on behalf of
whom, with what scope, and under which consent is this agent acting right
now?"*.

This document records the architecture that emerged from the thesis PoC
implementation, the decisions that were preserved from the earlier
skeleton, and the decisions that were hardened or replaced during the
Plan-B revision.

## 1. Role boundaries

The Auth Server does:

- authenticate delegated grant attempts and issue short-lived JWTs,
- maintain the lifecycle of approval challenges (CIBA),
- maintain the lifecycle of consent records,
- expose introspection / revocation for the Gateway,
- expose a narrow `/v1/internal/*` surface so the Gateway can verify
  step-up bindings beyond what the token claims disclose,
- coordinate the mobile trusted channel (signed approval decisions),
- provide an admin/registry surface for user + agent provisioning.

The Auth Server intentionally does **not**:

- enforce policy (that is the Gateway + PDP split),
- talk to Kepler on behalf of an agent,
- orchestrate agent workflows,
- look up or cache Kepler state.

This matches the PEP/PDP/Authz decomposition in ADR-0002.

## 2. Delegation, not impersonation

Every delegated JWT carries two distinct identities:

- `sub` is the **user**,
- `act.sub` is the **agent client_id**.

The minter refuses to collapse these into a single identity (see
`services/auth_server/app/services/token_minter.py`), and the PDP's
`resource_ownership` rule treats `sub` and `act.sub` as independent inputs.
This is the concrete encoding of the "delegation over impersonation"
principle stated in the thesis. `test_token_minter.py::test_mint_delegation_carries_act_claim`
locks this invariant in.

## 3. High-risk action binding

High-risk actions (`course.add`, `course.drop`, ...) require an action-bound
grant:

1. `/v1/authz/ciba` records `action`, `resource`, and `risk_tier=high`
   on the `ApprovalRequest`.
2. The mobile app approves the challenge with a device-signed payload.
3. `/v1/authz/token` mints a JWT with `action`, `resource`, `approval_id`,
   `risk_tier=high`, `max_uses=1`, short TTL.
4. The `ApprovalRequest` is stamped with `consumed_at` and
   `consumed_by_jti` (see `api/authz.py`). Attempting a second token
   exchange returns `approval_already_consumed` — no replay is possible.
5. The Gateway, at runtime, re-fetches the approval via
   `/v1/internal/approvals/{id}` and compares every field (user, agent,
   action, resource, TTL, consumed state) against the token claims. See
   `services/gateway/app/pep/step_up_binding.py`.

## 4. User authentication model

The phase-1 mobile app uses a **narrow mobile-only login/session surface** on
the Auth Server:

- `POST /v1/mobile/login`
- `POST /v1/mobile/logout`
- `POST /v1/mobile/register-device`

The login credentials intentionally mirror Kepler Twin's student login
(`student_number + password`), but the runtime sessions remain separate:

- Kepler keeps its own student web session for the mock SIS UI.
- The Auth Server issues a distinct mobile session token used only for the
  mobile approval channel.
- Approval decisions are still device-bound: after login, the mobile app
  registers an Ed25519 public key and signs every approve/deny decision.

This keeps the user experience simple for the thesis demo while preserving the
core security property: **approval authority is bound to the trusted device,
not to a reusable web session**.

## 5. Token, consent, approval — three separate lifecycles

| Concept     | Purpose                                | Lifetime        | Single-use?                |
| ----------- | -------------------------------------- | --------------- | -------------------------- |
| Approval    | User consent to a specific grant       | Minutes         | Yes (`consumed_by_jti`)   |
| Consent     | Runtime usage budget                   | Hours to days   | No — `max_uses` budget     |
| Token (JWT) | Execution credential for the Gateway   | Low: hours; High: minutes | High-risk: yes (max_uses=1) |

Mixing these is the classic OAuth mis-design that leads to "permanent"
delegations; keeping them separate means the Gateway can introspect the
token and get back three orthogonal signals — token itself (revoked /
expired), subject state (user still active), and consent state (active /
exhausted / revoked / expired).

## 6. Kill switch

Deactivating an agent via `PATCH /v1/agents/{id}` with `is_active=false`:

1. flips `Agent.is_active`,
2. cascades `revoked_at = now()` onto every outstanding `TokenRecord`
   for that agent,
3. emits an `authz.agent_deactivated` audit event with the cascade count.

The next introspection the Gateway performs will see `active=false`
with reasons `["token.revoked", "agent.inactive"]`. Previously only the
agent-level flag was set, which left introspection in an inconsistent
state where the agent was inactive but each token record still claimed
to be live. `test_admin_http.py::test_deactivating_agent_cascade_revokes_outstanding_tokens`
locks this down.

## 7. Security hardening applied in the Plan-B revision

| Area                               | Before                                   | After                                       |
| ---------------------------------- | ---------------------------------------- | ------------------------------------------- |
| Client secret storage              | `hashlib.sha256(secret).hexdigest()`     | `bcrypt` at cost 12, 72-byte guard          |
| Admin endpoint guard               | None — trusted network only              | `X-Admin-Token` shared secret               |
| Agent deactivate                   | Flipped flag, tokens stayed "alive"      | Cascade `revoked_at` onto all tokens        |
| Error codes                        | Ad-hoc strings, drift across files       | Central module `errors.py`                  |
| Response shapes                    | Raw `dict` literals                      | Pydantic `response_model` for every endpoint |
| `/v1/internal/*` lookup            | Returned ad-hoc dict                     | Strict `ApprovalBindingView`                |

`bcrypt` was chosen instead of `argon2` because it is already a
dependency of Kepler Twin, keeps the stack consistent, and its cost
factor is a single knob to tune.

The admin-token guard is a shared secret, not OIDC, because the admin
surface is consumed by bootstrap scripts and the mobile simulator's
pairing flow — both inside the trusted deployment network. The guard
exists so accidental public exposure of the Auth Server port does not
silently allow anyone to register agents or patch trust tiers.

## 8. What the Gateway actually consumes

- `POST /v1/introspect` — returns `IntrospectResponse` (shape fixed).
  The Gateway reads:
  - `active` and `reasons` (primary decision input).
  - `subject_state.kepler_student_id` to pin the resource binding.
  - `agent_state.is_active`, `trust_tier`, `risk_tier_cap` to build the
    PDP context.
  - `consent_state` to feed the PDP and later the consume obligation.
  - `claims` (the raw JWT payload) for action/resource/approval_id.
- `GET /v1/internal/approvals/{id}` — `ApprovalBindingView`, only for
  step-up binding verification. Secured by `X-Service-Token`.
- `POST /v1/consents/{id}/consume` — PDP obligation from a successful
  Gateway call.
- `POST /v1/revoke` — used by hypothetical admin tooling (not yet
  wired into the mobile app).

## 9. What the Mobile App consumes

- `POST /v1/mobile/login` — mobile session token.
- `POST /v1/mobile/logout` — revokes the current mobile session.
- `POST /v1/mobile/register-device` — binds the device public key to the
  logged-in user.
- `GET /v1/mobile/inbox` — `ApprovalList` scoped to the current mobile session.
- `GET /v1/approvals/{id}` — `ApprovalDetail` with status, owner-guarded.
- `POST /v1/approvals/{id}/decision` — signed approve/deny. Rejects with
  `mobile_session_invalid`, `mobile_session_expired`,
  `mobile_session_revoked`, `device_not_bound_to_user`, `device_inactive`,
  `bad_signature`, `approval_not_pending:<current>`, `invalid_decision`,
  `expired_token`.

## 10. Test coverage

`tests/auth_server/` is structured as:

- `test_security.py` — bcrypt round-trip, legacy backdoor, 72-byte limit.
- `test_errors.py` — error code snake_case + uniqueness.
- `test_ciba_orchestrator.py` — state machine transitions and expiry.
- `test_consent_manager.py` — atomic consume / exhaust / revoke.
- `test_token_minter.py` — claim shape, delegation invariant, TTL.
- `test_admin_http.py` — admin guard + cascade-revoke on deactivate.
- `test_authz_http.py` — CIBA + token exchange positive and negatives.
- `test_introspect_http.py` — every introspection reason path.
- `test_consents_http.py` — consent HTTP lifecycle.
- `test_mobile_http.py` — signed-decision happy path and rejections.
- `test_internal_http.py` — Gateway service-token guard + binding shape.

All 79 tests pass against the in-process FastAPI harness in
`tests/conftest.py::harness`.

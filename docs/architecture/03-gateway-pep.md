# Gateway (PEP) — Detailed Flow

The Gateway is the single outward-facing enforcement point for agent-originated
requests. Agents never reach Kepler directly; every action goes through the
pipeline below. If *any* step rejects, the call is denied and logged.

## 1. Pipeline (what happens to every request)

```
 Agent                   Gateway (PEP)                    Auth Server   PDP   Kepler Twin
  │   POST /v1/actions/<name>                                     │      │         │
  ├──────────────────────────────────────────────────────────────>│      │         │
  │                                                               │      │         │
  │  ① Bearer extraction                                          │      │         │
  │  ② JWT signature + iss + aud + nbf + exp  ───────────────────>│      │         │
  │  ③ introspection (revocation, consent)    ───────────────────>│      │         │
  │  ④ action_binding (scope ⊆ token.scope,                        │      │         │
  │     risk_tier ≥ action, action==token.action,                  │      │         │
  │     resource==token.resource) — PEP-local check                │      │         │
  │  ⑤ risk_collector (velocity, unusual_hour,                     │      │         │
  │     replay_suspected, registration_window)                     │      │         │
  │                                          ⑥ AuthZEN decision ──────>  │         │
  │                                          reasons + obligations <────  │         │
  │  ⑦ permit → obligations (consent.consume) ──────────────────>│      │         │
  │  ⑧ proxy call (X-Service-Token)  ────────────────────────────────────────────>│
  │  ⑨ audit (ACTION_REQUESTED / POLICY_EVALUATED /                                 │
  │     ACTION_PERMITTED|DENIED / KEPLER_RESPONSE|ERROR)                             │
  │                                                               │      │         │
  │    HTTP 200 + kepler payload   /   403 policy_denied           │      │         │
  │    /   202 step_up_required (challenge hint)                   │      │         │
  │<──────────────────────────────                                                  │
```

The decision in step ⑥ is one of:

| decision   | Gateway response                                           |
|------------|-------------------------------------------------------------|
| `permit`   | Execute obligations → proxy call to Kepler → return 200    |
| `deny`     | 403 `policy_denied` with PDP reasons                        |
| `step_up`  | 202 with `challenge` body; agent re-runs CIBA and retries  |

## 2. Invariants enforced at the Gateway (not the PDP)

These are PEP-layer obligations of the delegation-over-impersonation design.
Being **cryptographic** or **structural**, they belong before policy:

| ID | Invariant | Check lives in |
|----|-----------|----------------|
| INV-PEP-1 | Valid EdDSA signature via Auth Server's JWKS | `token_validator.py` |
| INV-PEP-2 | `iss == expected_issuer` and `aud == "kepler-gateway"` | `token_validator.py` |
| INV-PEP-3 | Token not expired, not NBF-future, introspection active | `token_validator.py` + `introspection_client.py` |
| INV-PEP-4 | `action.required_scope ∈ token.scope` | `action_binding.py` |
| INV-PEP-5 | `token.risk_tier ≥ action.risk_tier` | `action_binding.py` |
| INV-PEP-6 | If action requires binding: `token.action == request_action` | `action_binding.py` |
| INV-PEP-7 | If action requires binding: `token.resource.student_id / course_id` matches request body | `action_binding.py` |
| INV-PEP-8 | Only the Gateway can hit Kepler Twin's `/internal/*` (`X-Service-Token`) | `kepler_proxy.py` |

Everything else (consent freshness, trust tier, velocity deny threshold,
registration window, contextual risk) is delegated to the PDP so that policy
can evolve without redeploying the Gateway.

## 3. Risk signals produced by the Gateway

Computed in `risk_collector.py` and attached to `context.risk_signals` of the
AuthZEN decision request:

* `unusual_hour` — request outside the 06:00–23:00 window (UTC)
* `high_velocity` — more than 10 actions from the same agent in 60 s
* `velocity_count` — raw counter (for observability)
* `replay_suspected` — the same `jti` has been observed within the last 5 min.
  This is **not** a Gateway deny: legitimate re-use up to `max_uses` is part
  of the token contract. The PDP folds the signal into risk scoring and/or
  the `step_up_required` rule.
* `registration_period_status` / `registration_period_closed` — fetched from
  Kepler Twin's `/internal/registration-period` (fail-closed if probe fails).
  Only computed for high-risk actions.

## 4. Step-up flow

When the PDP returns `decision: step_up`, the Gateway replies **202** with:

```json
{
  "status": "step_up_required",
  "reasons": ["step_up.required:unusual_hour,high_velocity"],
  "challenge": {
    "ciba_endpoint": "http://auth/v1/authz/ciba",
    "token_endpoint": "http://auth/v1/authz/token",
    "required_scope": "course.add",
    "action": "course.add",
    "resource": {"type": "enrollment", "student_id": "...", "course_id": "..."},
    "binding_message": "course.add for user user-alice · CRN=21513 · student=090220101"
  }
}
```

The agent then starts a fresh CIBA flow with exactly those parameters. The
user approves on their mobile device, the agent exchanges the new
`auth_req_id` for a fresh action-bound token, and re-invokes the original
action. The Gateway marks `context.step_up_satisfied=true` whenever it sees
a token minted within the last 120 s that carries an `approval_id`, and PDP
`step_up_required` then permits.

The Gateway never mints CIBA requests on the agent's behalf — that would
collapse the "only the agent holds its client credentials" boundary. It just
tells the agent exactly what to ask for.

## 5. Name-space translation (Agent ↔ Gateway ↔ Kepler Twin)

Two naming layers exist and the Gateway is the only translator:

| Layer | Identifier names | Carrier |
|-------|------------------|---------|
| Agent ↔ Gateway | `student_id`, `course_id` | JWT claims (`jwt-claims.schema.json`) + POST body |
| Gateway ↔ Kepler Twin | `student_number`, `crn` | `/internal/enrollments` body |

`ActionSpec.kepler_body_mapping` in `contracts/action-catalog.yaml` declares
the per-action renaming; `KeplerProxy._map_body` applies it. Path templates
(`/internal/schedule/{student_id}`) stay in the agent-level namespace; the
values are identical (they hold student numbers), only the key names differ.

## 6. Config surface

| Env var | Default | Purpose |
|---------|---------|---------|
| `GATEWAY_AUTH_SERVER_URL` | `http://localhost:8001` | JWKS + introspection + step-up hint |
| `GATEWAY_PDP_URL` | `http://localhost:8002` | AuthZEN decision service |
| `GATEWAY_KEPLER_URL` | `http://localhost:9000` | Kepler Twin |
| `GATEWAY_KEPLER_SERVICE_TOKEN` | `dev-service-token-change-me` | Must match Kepler Twin's `KEPLER_TWIN_SERVICE_TOKEN` |
| `GATEWAY_EXPECTED_ISSUER` | `http://localhost:8001` | JWT `iss` allow-list |
| `GATEWAY_EXPECTED_AUDIENCE` | `kepler-gateway` | JWT `aud` allow-list |
| `GATEWAY_INTROSPECTION_CACHE_TTL` | `30` s | Cache per-JTI introspection; high-risk bypasses |
| `GATEWAY_STUB_PDP` | `false` | Dev-only, allows running without the real PDP |

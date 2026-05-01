# Policy Decision Point (PDP)

AuthZEN-aligned rule engine. Stateless, deterministic, deny-by-default.

Rules are loaded in order from `config/policies/default.yaml`. The evaluator
short-circuits on the first `deny`. State mutations (consent consumption) are
delegated to the Gateway via AuthZEN `obligations`; the PDP never writes.

## Endpoints

```
POST /v1/decision  — AuthZEN request/response
GET  /v1/policies  — introspection
GET  /healthz
```

## Rule Set (default order)

1. `scope_match`
2. `action_binding_match` (high-risk only)
3. `resource_ownership`
4. `consent_usage`
5. `agent_active`
6. `trust_tier`
7. `user_status`
8. `velocity_limit`
9. `risk_threshold`

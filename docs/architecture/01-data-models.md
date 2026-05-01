# Data Model Families

All schemas live in `contracts/schemas/` (JSON Schema draft 2020-12) and are
mirrored as Pydantic models in `shared/kepler_common/` or per-service domain
modules.

## 1. Identity

| Entity | Owner service | Key fields |
| - | - | - |
| `User` | auth-server | `user_id`, `email`, `kepler_student_id`, `status` |
| `Agent` | auth-server | `client_id`, `client_secret_hash`, `allowed_scopes`, `trust_tier`, `risk_tier_cap`, `is_active` |
| `Device` | auth-server | `device_id`, `user_id`, `public_key_pem`, `status` |

## 2. Approval Lifecycle

| Entity | Owner | Purpose |
| - | - | - |
| `ApprovalRequest` | auth-server | CIBA-style state machine (`pending`/`approved`/`denied`/`expired`). Stores `scope`, `action`, `resource`, `binding_message`, device signature evidence, attached `consent_id`. |

## 3. Delegated Authority

| Entity | Owner | Fields |
| - | - | - |
| `Consent` | auth-server | `consent_id`, `user_id`, `agent_client_id`, `scope[]`, `action?`, `resource?`, `risk_tier_allowed`, `max_uses`, `current_uses`, `status` (active/exhausted/revoked/expired), `granted_at`, `expires_at`, `approval_evidence` |
| `TokenRecord` | auth-server | `jti`, user/agent/consent ids, `risk_tier`, `action?`, `resource?`, `issued_at`/`expires_at`/`revoked_at` |

## 4. Decision Request/Response (AuthZEN-aligned)

- `contracts/schemas/decision-request.schema.json`
- `contracts/schemas/decision-response.schema.json`

Response carries zero-or-more `obligations`; the Gateway executes them.

## 5. Audit Event

Single schema (`contracts/schemas/audit-event.schema.json`) writable by every
service. Reserved future field: `prev_event_hash` for tamper-evident chaining.

## 6. Action Catalog

`contracts/action-catalog.yaml` — the single source of truth for:

- `required_scope`
- `risk_tier`
- `kepler_method` + `kepler_path` (with `{placeholder}` interpolation)
- `default_ttl_seconds`, `default_max_uses`
- `requires_action_binding`
- `min_trust_tier`

Three services load this file at startup: Gateway (for routing), PDP (for
risk tier / trust tier checks — via context enrichment at Gateway time),
and Auth Server (for risk-tier + binding validation during CIBA).

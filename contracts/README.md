# Contracts — Single Source of Truth

All cross-service schemas live here. Any change must be reflected in every consumer.

| File | Consumed by |
| - | - |
| `action-catalog.yaml` | Gateway (routing), PDP (policy context), Auth Server (scope validation) |
| `schemas/jwt-claims.schema.json` | Auth Server (mint), Gateway (validate), PDP (inspect) |
| `schemas/consent.schema.json` | Auth Server (persist), PDP (policy evaluation) |
| `schemas/decision-request.schema.json` | Gateway (emit), PDP (consume) |
| `schemas/decision-response.schema.json` | PDP (emit), Gateway (consume) |
| `schemas/audit-event.schema.json` | All services (write) |
| `schemas/approval-evidence.schema.json` | Mobile Simulator (emit), Auth Server (verify) |

Change protocol: edit the contract first, regenerate derived Pydantic types in `shared/kepler_common/`, then update each consumer.

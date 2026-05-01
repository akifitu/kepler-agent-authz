# Mapping from Whitepaper to Implementation

Each row maps a whitepaper concept to a concrete artifact in this repo. Use
this as the primary reference when writing the "System Design" chapter.

| Whitepaper concept | Section | Our artifact |
| - | - | - |
| Agent as first-class principal | §2.1 | `Agent` ORM model (`services/auth_server/app/domain/models.py`), `act.sub` in `ActClaim` |
| User-agent bifurcation in authorization | §2.1 / §2.6 | PDP `resource_ownership` & `scope_match` rules receive both `subject` and `actor` |
| CIBA-style human approval | §2.7 | `/v1/authz/ciba`, `mobile_push.py`, mobile `/decide` endpoint |
| Delegated (OBO) token | §2.6 | `TokenMinter.mint_delegated_token` + `ActClaim` |
| PEP/PDP separation | §2.10 | Gateway vs PDP split |
| Policy decision contract | §2.10 | `contracts/schemas/decision-request.schema.json` (AuthZEN-aligned) |
| Audit / non-repudiation | §2.11 | `AuditWriter`, per-service JSONL, `request_id` correlation, mobile device-signed evidence |
| Revocation | §3.2 | `api/consents.py::revoke` + introspection path in Gateway |
| High-risk / step-up | §2.7 / §3.4 | Action-bound single-use tokens (ADR-0003) |
| Least privilege | §2.5 | `action-catalog.yaml` + `scope_match` + `trust_tier` rules |
| Consent lifecycle | §3.2 | `Consent` model with `status` state machine |

## Deviations from the whitepaper (justified in the thesis)

1. **Bearer tokens, not DPoP.** Simplifies the PoC; documented in threat model.
2. **Centralized Gateway PEP**, not per-resource sidecar. Better matches a
   "single backend" university system.
3. **Static additive risk scoring** instead of ML-based anomaly detection.
   Keeps the risk layer explainable and reviewable by a thesis committee.
4. **One-hop delegation only.** No A→B→C chains in scope.

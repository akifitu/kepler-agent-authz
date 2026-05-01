# Related Work Mapping

Cross-reference between specs/standards cited in the thesis and concrete
artifacts in this repository.

| Source | Section / concept | Where it appears |
| - | - | - |
| OpenID WP, "Identity Management for Agentic AI" (Oct 2025) | §2.6 Authorization / delegated tokens | `shared/kepler_common/jwt_types.py`, `services/auth_server/app/services/token_minter.py` |
| OpenID WP | §2.7 CIBA out-of-band approval | `services/auth_server/app/services/ciba_orchestrator.py`, `services/auth_server/app/api/authz.py`, `services/mobile_simulator/` |
| OpenID WP | §2.10 PEP/PDP separation | Gateway (`services/gateway/`) vs PDP (`services/pdp/`) split; PDP is pure decision |
| OpenID WP | §2.11 Auditability | `shared/kepler_common/audit_types.py` + per-service audit writes |
| OpenID WP | §3.2 Delegation and revocation | `services/auth_server/app/services/consent_manager.py` + `api/consents.py` (revoke), `api/introspect.py` |
| OpenID WP | §3.3 PoP tokens (DPoP/mTLS) | *Future work* — `cnf` claim reserved in schema |
| RFC 8693 | `act` claim for token exchange | `shared/kepler_common/jwt_types.py::ActClaim` |
| RFC 7662 | Token introspection | `services/auth_server/app/api/introspect.py` |
| RFC 7009 | Token revocation | `services/auth_server/app/api/introspect.py::revoke` |
| NIST SP 800-162 | ABAC: PEP/PDP terminology | Gateway = PEP; PDP = `services/pdp/app/engine/evaluator.py` |
| OpenID AuthZEN (draft) | Decision request shape (subject/actor/action/resource/context) | `contracts/schemas/decision-request.schema.json` |
| OpenID CIBA Core 1.0 | `backchannel_authentication_endpoint`, `auth_req_id`, polling | `services/auth_server/app/api/authz.py::ciba_initiate`, `token_exchange` |
| OAuth 2.1 | Deprecation of implicit + ROPC, PKCE-only public clients | We use CIBA instead of browser redirect; PKCE is unnecessary for this flow |
| RFC 8037 | OKP JWK (`crv=Ed25519`) | `services/auth_server/app/crypto/keys.py::KeyManager.jwk` |

## Non-adopted items and why

| Idea | Reason for exclusion in PoC |
| - | - |
| Rich-authorization requests (RFC 9396) | Our action catalog + action-bound claims subsume the single high-risk use case. |
| Shared Signals Framework (SSF) | Out-of-scope; single-domain PoC. |
| Sidecar per-agent PEP | Centralized Gateway simpler and matches thesis narrative. |
| Self-sovereign delegation (VCs, OID4VCI) | Beyond scope; centralized Auth Server is sufficient. |

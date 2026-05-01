# Auth Server — Identity + Consent + Token Authority

Responsibilities:

- User / Agent / Device registry (admin endpoints).
- CIBA-style approval request lifecycle (create → push → poll → approve/deny/expire).
- Delegated Ed25519 JWT minting (RFC 8693-style `act` claim).
- Token introspection (RFC 7662) and revocation (RFC 7009).
- JWKS distribution (`/.well-known/jwks.json`).
- Consent entity lifecycle and atomic `current_uses` increment.
- Device-bound approval signature verification (non-repudiation).

The Auth Server deliberately does **not** make policy decisions. Scope/trust
evaluation lives in the PDP. The Auth Server's job is to turn a valid,
user-approved CIBA flow into a signed delegated token.

## CIBA-style Flow (simplified, no /authorize browser step)

```
POST /v1/authz/ciba          Agent→AuthServer
POST /v1/authz/token  (poll) Agent→AuthServer
GET  /v1/approvals/{id}      Mobile→AuthServer (poll inbox entry)
POST /v1/approvals/{id}/decision  Mobile→AuthServer (device-signed)
```

With `AUTH_AUTO_APPROVE=true` the approval step is skipped — useful for early
pipeline testing when the mobile simulator isn't running yet.

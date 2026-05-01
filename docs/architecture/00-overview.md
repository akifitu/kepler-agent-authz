# Architecture Overview

The Kepler Agent Authorization Infrastructure is a five-service delegated
authority system for 3rd-party AI agents. It applies the OpenID whitepaper
"Identity Management for Agentic AI" (Oct 2025) to a university SIS scenario.

## Core Invariants

- **No impersonation, only delegation.** User = `sub`, agent = `act.sub`
  (RFC 8693). PDP evaluates both principals.
- **Deny-by-default.** Ambiguous/missing context ⇒ deny.
- **PEP/PDP separation.** Gateway = format + crypto checks + obligation
  execution; PDP = policy decisions only. (NIST SP 800-162 + AuthZEN.)
- **No direct agent access to Kepler.** Enforced by network isolation in
  compose; Gateway is the only externally reachable surface.
- **Fresh approval for high-risk.** Action-bound, short-lived, single-use JWT.
- **Auditability by construction.** Every transition is a structured JSONL
  event correlated by `request_id`.
- **Cryptographic binding.** Auth Server JWTs are Ed25519-signed; mobile
  approvals carry a device-bound Ed25519 signature (non-repudiation).

## Component Responsibilities

| Service | Role |
| - | - |
| `kepler` | Token-unaware mock SIS. Serves students, schedules, courses, enrollments. |
| `auth-server` | Identity, consent, CIBA, Ed25519 JWT mint, introspection, revocation. |
| `gateway` | PEP: JWT validate → introspect → context enrich → PDP decide → Kepler proxy. |
| `pdp` | Stateless rule engine, AuthZEN-aligned, deny-on-first-failure. |
| `mobile-simulator` | Trusted approval channel; device-bound Ed25519 signing. |

## Flow Diagrams

### Delegated token issuance (CIBA-style)

```
Agent            Auth Server           Mobile
  |  POST /v1/authz/ciba  |                  |
  |---------------------->|                  |
  |<---- auth_req_id -----|--- push -------->|
  |                       |                  | (user approves; device signs)
  |                       |<-- /decision ----|
  |  POST /v1/authz/token |                  |
  |---------------------->|                  |
  |<-- access_token (JWT) |                  |
```

### Low-risk action

```
Agent ──Bearer──► Gateway ──decide──► PDP ──permit──► Gateway ──► Kepler ──► Gateway ──► Agent
                      \ audit  /      \ audit /                          \ audit / \ audit /
```

### High-risk action

Same as low-risk plus:

- CIBA request carries `action` + `resource`.
- Auth Server mints an *action-bound* token (`action`, `resource`, `max_uses=1`,
  `risk_tier="high"`, short TTL).
- Gateway bypasses introspection cache for high-risk tokens.
- PDP's `action_binding_match` rule rejects any mismatch in action or resource.
- PDP obligation `consent.consume` atomically exhausts the consent after
  Kepler success — replay with the same token fails.

## Why these choices

See ADRs in `docs/adr/`:

- [ADR-0001 Ed25519 JWTs](../adr/0001-ed25519-jwts.md)
- [ADR-0002 PEP/PDP separation](../adr/0002-pep-pdp-separation.md)
- [ADR-0003 Action-bound tokens for high-risk](../adr/0003-action-bound-tokens.md)
- [ADR-0004 CIBA over browser redirect](../adr/0004-ciba-over-redirect.md)
- [ADR-0005 Append-only JSONL audit](../adr/0005-jsonl-audit.md)

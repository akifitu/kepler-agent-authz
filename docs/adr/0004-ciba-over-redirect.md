# ADR-0004: CIBA-style Backchannel Over Browser Redirect

Status: Accepted
Date: 2025-10

## Context

Classic OAuth 2.0 uses a browser redirect for user authentication and consent.
Agents don't have browsers — they're headless services — and the user is
expected to be on their phone, not at a workstation.

## Decision

Adopt an OpenID CIBA-style flow:

- Agent POSTs `/v1/authz/ciba` with `user_hint`, `scope`, optional
  `action`/`resource`/`binding_message`.
- Auth Server creates an `ApprovalRequest`, pushes a notification to the
  user's registered mobile device, and returns `auth_req_id`.
- Agent polls `/v1/authz/token`. Mobile app approves via signed decision.
- On approve, `/v1/authz/token` returns the delegated JWT.

## Consequences

- The approval UX lives on a trusted channel (mobile) under cryptographic
  user control (device-bound Ed25519 signature).
- No browser, no web UI, no CORS headaches.
- Out-of-band polling means slightly higher latency (acceptable for a
  course-registration scenario).
- Simplifies the thesis narrative: a clean 3-hop protocol — agent → Auth
  Server → mobile → Auth Server → agent.

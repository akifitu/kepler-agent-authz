# Threat Model

STRIDE-style, scoped to the PoC. Production-grade mitigations are marked
*out-of-scope* per the design plan (§12).

## Trust Boundaries

1. **Agent ↔ Gateway** (internet).
2. **Gateway ↔ Auth Server** (internal).
3. **Gateway ↔ PDP** (internal).
4. **Gateway ↔ Kepler** (internal; Kepler never reaches the internet).
5. **Auth Server ↔ Mobile** (internal push; device-bound Ed25519).

## Actors

- **Honest agent** — obeys the contract, holds a valid token.
- **Malicious agent** — tries scope escalation, cross-user access, replay,
  action-binding bypass, token forgery.
- **Compromised agent runtime** — same token but exfiltrated; may try new
  resources, different users, velocity attacks.
- **Malicious user** — tries to see another user's data through their own
  approved agent.
- **Curious insider** — reads logs; shouldn't be able to forge them.

## Threats and Mitigations

| # | Threat | Vector | Mitigation |
| - | - | - | - |
| T1 | Token forgery | Agent crafts a JWT | Ed25519 signature; Gateway verifies with JWKS fetched from Auth Server; unknown `kid` ⇒ deny. |
| T2 | Expired-token reuse | Agent keeps using token past `exp` | `token_validator.validate` checks `exp`/`nbf`; `token.expired` in introspection. |
| T3 | Revoked-token reuse | User revokes consent; agent keeps trying | Per-request introspection (30s cache); high-risk tokens bypass cache; `consent.revoked` → deny. |
| T4 | Scope escalation | Agent calls an action whose scope isn't in the token | `scope_match` PDP rule; `scope.insufficient` → 403. |
| T5 | Cross-user access | Alice's token reads Bob's schedule | `resource_ownership` PDP rule maps user_id → student_id; `resource.cross_user_access` → 403. |
| T6 | Action-binding bypass | High-risk token bound to CS301 used for CS302 | `action_binding_match` PDP rule; `action_binding.mismatch` or `.resource_mismatch` → 403. |
| T7 | Replay of single-use token | Agent repeats a successful course.add | `consent_usage` rule checks `current_uses < max_uses`; `consent.consume` obligation atomically increments; second call ⇒ `consent.exhausted`. |
| T8 | Approval spoofing | Attacker tries to approve on behalf of user | Mobile → Auth Server signatures verified with device-bound Ed25519 public key; unknown device or wrong signature ⇒ `bad_signature`. |
| T9 | Direct Kepler access | Attacker bypasses Gateway | Enforced at deployment by network isolation (compose); Kepler is not published on host. |
| T10 | Audit tampering | Insider rewrites JSONL files | *Out-of-scope for PoC.* `prev_event_hash` is reserved in the schema for a future tamper-evident chain. |
| T11 | High-velocity abuse | Agent floods actions | PDP `velocity_limit` rule uses a per-agent window. |
| T12 | Introspection DoS | Agent spams Gateway | Per-jti cache (TTL=30s for low-risk; bypassed for high-risk). Production: global rate limiting at the ingress. |
| T13 | CIBA approval pending forever | Agent polls endlessly | `AUTH_APPROVAL_REQUEST_TTL` (120s default); `expired_token` on poll past expiry. |
| T14 | Phishing via `binding_message` | Attacker writes a misleading message | Mobile UI shows `binding_message` verbatim next to `agent_client_id`, `action`, `resource`; design pattern requires human to read all three. |
| T15 | Privilege escalation via agent registration | Self-service DCR registers an agent with broad scopes | `allowed_scopes` and `trust_tier` are admin-controlled in this PoC; DCR is gated behind admin. |

## Not Mitigated (Accepted Risk for the PoC)

- **Proof-of-possession for tokens** (DPoP / mTLS): we use bearer tokens and
  trust TLS at the transport layer. Whitepaper §3.3 applies in production.
- **Tamper-evident audit**: see T10.
- **Shared signals / cross-domain revocation (SSF)**: future work.
- **Full recursive delegation chains (A → B → C)**: only one hop
  (`sub` ↔ `act.sub`) is modeled.

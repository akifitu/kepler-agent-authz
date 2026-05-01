# ADR-0003: Action-Bound, Single-Use Tokens for High-Risk Actions

Status: Accepted
Date: 2025-10

## Context

High-risk actions (`course.add`, `course.drop`) modify state. A broadly-scoped,
long-lived bearer token would give a compromised agent runtime far too much
power. The whitepaper (§2.6, §2.7) recommends "fresh, narrow approvals" for
such operations.

Two patterns were considered:

1. **Broad token + post-hoc approval prompt.** Agent requests a broad token
   once; Gateway prompts the user when a high-risk action is attempted.
2. **Action-bound token at issuance.** CIBA request carries `action` and
   `resource`; Auth Server mints a JWT whose claims are already narrowed.

## Decision

Adopt pattern (2). The Auth Server binds `action`, `resource`, `max_uses=1`,
short TTL (≤5 min) into the token at mint time. PDP rules enforce the binding
at evaluation time.

## Consequences

- PDP becomes simpler: no multi-step state machine; each decision is local.
- Gateway stays stateless with respect to pending approvals.
- Replay is prevented by the `consent.consume` obligation that atomically
  exhausts the consent after the downstream call succeeds.
- A single action must be re-approved; agents can batch-plan this offline.

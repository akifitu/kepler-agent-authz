# Gateway — Policy Enforcement Point

The only externally-reachable service. Receives structured action requests
from agents, enforces format/crypto checks locally, delegates policy decisions
to the PDP, and proxies permitted calls to Kepler.

## Control Flow (per `POST /v1/actions/{action_name}`)

1. Action-name lookup in the catalog (404 if unknown).
2. JWT signature + format checks: `alg=EdDSA`, `kid`, `exp`, `nbf`, `aud="kepler-gateway"`, `iss`.
3. Auth Server introspection — honors revocation and consent state.
4. Context enrichment: request_id, client IP, UA, timestamp, risk signals.
5. PDP decision call (AuthZEN-aligned).
6. On permit: forward to Kepler (internal); on deny: 403 with reason codes.
7. Execute PDP obligations (e.g., `consent.consume`).
8. Audit events written at every transition.

The Gateway never makes policy decisions and never talks to the database
directly. PDP down ⇒ fail-closed (deny).

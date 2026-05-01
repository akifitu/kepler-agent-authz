# ADR-0005: Append-Only JSONL Audit per Service

Status: Accepted
Date: 2025-10

## Context

The thesis must demonstrate that every authorization decision is explainable
post hoc and that a full delegation chain can be reconstructed from evidence
(user → agent → consent → action → decision → downstream call).

## Decision

- Each service writes to its own `audit/storage/<service>.jsonl` file.
- Schema is shared (`contracts/schemas/audit-event.schema.json` /
  `shared/kepler_common/audit_types.py`).
- Every event carries `request_id`. FastAPI middleware stamps incoming
  requests; outbound HTTP calls propagate via `X-Request-Id`.
- Reconstruction is a simple sorted-by-timestamp merge filtered by
  `request_id`. See `scripts/read_audit.py`.

## Consequences

- Trivially inspectable during jury demos; `jq` and a text editor suffice.
- Each service owns its file; no cross-service DB lock contention.
- *Not* tamper-evident. The `prev_event_hash` column in the schema is
  reserved for a future hash-chained variant; marked out-of-scope in T10
  of the threat model.

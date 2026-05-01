# Audit Storage

Each service appends JSONL audit events to `audit/storage/<service>.jsonl`.
Schema: `contracts/schemas/audit-event.schema.json` / `shared/kepler_common/audit_types.py`.

`request_id` correlates events across services. For forensic reconstruction of a
delegation chain, `jq -c 'select(.request_id=="<ID>")'` across all `*.jsonl` files.

`prev_event_hash` is reserved for a future tamper-evident chain.

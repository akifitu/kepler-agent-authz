"""Redaction helpers for audit payloads and log lines.

The Gateway logs a lot of structured data — request IDs, token JTIs, user
and student identifiers, approval IDs, reasons, etc. Most of this is fine
to keep verbatim, but a few classes of value should be redacted so that a
compromised log store cannot be trivially turned into a data-mining pivot:

- JWT bearer strings: never logged.
- Student numbers (``kepler_student_id``/``student_id``): partially masked.
- Approval IDs and JTIs: shortened to a correlateable prefix.

The redactions are applied *only* at the logging boundary. Internal state
(e.g. the introspection payload handed to the PDP) remains untouched.
"""

from __future__ import annotations

from typing import Any


def short(value: str | None, keep: int = 8) -> str | None:
    """Return the first ``keep`` characters of an opaque identifier."""
    if not value:
        return value
    if len(value) <= keep:
        return value
    return f"{value[:keep]}…"


def mask_student_id(value: str | None) -> str | None:
    """``090220101`` → ``0902**101``."""
    if not value:
        return value
    if len(value) < 6:
        return "***"
    return f"{value[:4]}**{value[-3:]}"


def redact_resource(resource: dict[str, Any] | None) -> dict[str, Any] | None:
    """Mask identifier-like fields inside a ``resource`` dict."""
    if not resource:
        return resource
    out: dict[str, Any] = {}
    for k, v in resource.items():
        if k == "student_id":
            out[k] = mask_student_id(v) if isinstance(v, str) else v
        else:
            out[k] = v
    return out

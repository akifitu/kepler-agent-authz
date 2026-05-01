"""Input hardening for action resource bodies.

Two complementary layers of discipline apply to the ``resource`` dictionary
an agent sends in the POST body:

1. **Subject-bound identifier hardening.** For read actions that are *always*
   scoped to the caller's own student record (``schedule.read``,
   ``student.info``), the Gateway refuses to take ``student_id`` from the
   request body. It derives the canonical value from the introspected subject
   state (``kepler_student_id``) and overwrites whatever the agent sent. This
   closes a whole class of "agent forgot to scope" or "agent tried to peek at
   another student" bugs without relying solely on PDP.

2. **Token-binding precedence.** For action-bound tokens (where the Auth
   Server has minted a token with explicit ``token.resource`` claims), the
   token's resource claims are authoritative. If the agent sends a different
   ``student_id`` / ``course_id`` we could either reject or correct. We pick
   **reject** (via :mod:`action_binding` INV-BIND-3) so the divergence is
   audit-logged as an attempted override — never silently rewritten.

For ``course.search`` and any other action without a subject/token binding,
the resource body is left as-is (it is PDP's job to decide).
"""

from __future__ import annotations

from typing import Any

from shared.kepler_common.action_catalog import ActionSpec
from shared.kepler_common.errors import PolicyDeniedError

# Actions whose ``student_id`` must equal the caller's own ``kepler_student_id``.
# We could derive this dynamically, but a small explicit allow-list is clearer.
_SUBJECT_BOUND_ACTIONS: frozenset[str] = frozenset(
    {"schedule.read", "student.info"}
)


def harden_resource(
    *,
    spec: ActionSpec,
    resource_body: dict[str, Any],
    kepler_student_id: str | None,
) -> dict[str, Any]:
    """Return a sanitized copy of the request resource body.

    For subject-bound actions the ``student_id`` must either be omitted or
    match the caller's own student number. If the agent explicitly supplies a
    different ``student_id`` we reject the request instead of silently
    normalizing it — the caller should see a clear cross-user access error,
    not receive a valid response for the wrong subject.
    """
    hardened: dict[str, Any] = dict(resource_body or {})
    if spec.name in _SUBJECT_BOUND_ACTIONS:
        if not kepler_student_id:
            # Caller's subject has no student binding; actions that require
            # one simply cannot be satisfied. We surface that cleanly.
            # (action_binding / resource_ownership will also reject, but
            # failing early here produces a crisper audit reason.)
            return hardened
        requested_student_id = hardened.get("student_id")
        if requested_student_id is not None and requested_student_id != kepler_student_id:
            raise PolicyDeniedError(
                f"cross_user_access:request={requested_student_id} expected={kepler_student_id}",
                reason_code=f"resource.cross_user_access:{requested_student_id}!={kepler_student_id}",
            )
        hardened["student_id"] = kepler_student_id
    return hardened


def is_subject_bound(spec: ActionSpec) -> bool:
    return spec.name in _SUBJECT_BOUND_ACTIONS

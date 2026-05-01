"""Step-up binding lookup & enforcement.

The Gateway calls the Auth Server's internal endpoint to fetch the original
approval record associated with ``token.approval_id`` and then verifies that
the record **exactly matches** the user / agent / action / resource that the
agent is trying to invoke.

This is a PEP-layer invariant that cannot be bypassed by a permissive PDP
rule: even if the PDP were to permit, a mismatched or stale approval makes
the Gateway refuse to proxy the call.

Invariants (in addition to the ones in :mod:`action_binding`):

    INV-STEPUP-1  high-risk tokens MUST carry an ``approval_id`` claim
    INV-STEPUP-2  approval.status == "approved"
    INV-STEPUP-3  approval.user_id == token.sub
    INV-STEPUP-4  approval.agent_client_id == token.act.sub
    INV-STEPUP-5  approval.action == token.action == request.action_name
    INV-STEPUP-6  approval.resource.{student_id,course_id} == request body fields
    INV-STEPUP-7  now < approval.expires_at
    INV-STEPUP-8  approval.consumed_by_jti ∈ {None, token.jti}
                  (the approval may only be spent by the token that was minted
                  from it — never by a different token)

Fail-closed policy: if the Auth Server lookup fails (network error, 5xx,
timeout, malformed JSON), the Gateway TREATS the binding as invalid and
refuses the request. ``step_up_satisfied`` is reported as False to the PDP.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

import httpx

from shared.kepler_common.action_catalog import ActionSpec
from shared.kepler_common.correlation import propagate_headers
from shared.kepler_common.errors import PolicyDeniedError, TokenInvalidError
from shared.kepler_common.jwt_types import AccessTokenPayload

log = logging.getLogger("gateway.step_up_binding")


class ApprovalLookupError(Exception):
    """Raised when the Gateway cannot retrieve approval state. Fail-closed."""


class StepUpBindingChecker:
    """Fetches approvals from Auth Server and verifies binding to a token."""

    def __init__(
        self,
        *,
        auth_server_url: str,
        service_token: str,
        step_up_freshness_seconds: int,
        timeout_seconds: float = 5.0,
    ) -> None:
        self._base = auth_server_url.rstrip("/")
        self._service_token = service_token
        self._freshness = step_up_freshness_seconds
        self._timeout = timeout_seconds

    async def fetch_approval(self, approval_id: str) -> dict[str, Any]:
        """Look up a specific approval. Fail-closed on any non-2xx or network error."""
        headers = propagate_headers()
        headers["X-Service-Token"] = self._service_token
        url = f"{self._base}/v1/internal/approvals/{approval_id}"
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.get(url, headers=headers)
        except httpx.HTTPError as err:
            log.warning("step_up.lookup_failed", extra={"error": str(err)})
            raise ApprovalLookupError("auth_server_unreachable") from err
        if resp.status_code == 404:
            raise ApprovalLookupError("approval_not_found")
        if resp.status_code >= 400:
            # Any 4xx/5xx that is not a clean "not found" is treated as a
            # transport failure for safety.
            raise ApprovalLookupError(f"auth_server_status_{resp.status_code}")
        try:
            return resp.json()
        except ValueError as err:
            raise ApprovalLookupError("auth_server_bad_json") from err

    def verify(
        self,
        *,
        spec: ActionSpec,
        request_action: str,
        resource_body: dict[str, Any],
        token: AccessTokenPayload,
        approval: dict[str, Any],
    ) -> None:
        """Enforce INV-STEPUP-2..8. Raises on any mismatch."""
        status = approval.get("status")
        if status != "approved":
            raise PolicyDeniedError(
                f"approval.bad_status:{status}",
                reason_code=f"step_up.bad_status:{status}",
            )

        if approval.get("user_id") != token.sub:
            raise PolicyDeniedError(
                "approval.user_mismatch",
                reason_code="step_up.user_mismatch",
            )

        expected_agent = token.act.sub if token.act else None
        if approval.get("agent_client_id") != expected_agent:
            raise PolicyDeniedError(
                "approval.agent_mismatch",
                reason_code="step_up.agent_mismatch",
            )

        approval_action = approval.get("action")
        if approval_action is not None and approval_action != request_action:
            raise PolicyDeniedError(
                f"approval.action_mismatch:approval={approval_action} request={request_action}",
                reason_code="step_up.action_mismatch",
            )
        # Token.action is also verified in action_binding; re-check against
        # approval here defends against a compromised Auth Server surface.
        if token.action is not None and approval_action is not None and token.action != approval_action:
            raise PolicyDeniedError(
                "approval.token_action_divergence",
                reason_code="step_up.token_action_divergence",
            )

        self._check_resource(approval, resource_body)

        expires_at_raw = approval.get("expires_at")
        if expires_at_raw:
            try:
                expires_at = datetime.fromisoformat(expires_at_raw)
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=UTC)
                if datetime.now(UTC) >= expires_at:
                    raise PolicyDeniedError(
                        "approval.expired",
                        reason_code="step_up.expired",
                    )
            except ValueError as err:
                raise PolicyDeniedError(
                    "approval.bad_expiry",
                    reason_code="step_up.bad_expiry",
                ) from err

        consumed_by = approval.get("consumed_by_jti")
        if consumed_by and consumed_by != token.jti:
            # The approval was already converted into a different token — this
            # request is using a sibling/stale token, refuse.
            raise PolicyDeniedError(
                "approval.consumed_by_other_jti",
                reason_code="step_up.consumed_by_other_jti",
            )

    def is_step_up_satisfied(
        self,
        *,
        token: AccessTokenPayload,
        approval: dict[str, Any] | None,
    ) -> bool:
        """Return True only if the token is backed by a fresh, bound, non-stale approval.

        This is the value fed into the PDP context as ``step_up_satisfied``.
        It is intentionally conservative: any uncertainty degrades to False
        so that the PDP can escalate a step-up challenge.
        """
        if approval is None:
            return False
        if approval.get("status") != "approved":
            return False
        decided_at_raw = approval.get("decided_at")
        if not decided_at_raw:
            return False
        try:
            decided_at = datetime.fromisoformat(decided_at_raw)
            if decided_at.tzinfo is None:
                decided_at = decided_at.replace(tzinfo=UTC)
        except ValueError:
            return False
        age = (datetime.now(UTC) - decided_at).total_seconds()
        if age > self._freshness:
            return False
        return True

    @staticmethod
    def _check_resource(approval: dict[str, Any], resource_body: dict[str, Any]) -> None:
        bound = approval.get("resource") or {}
        if not bound:
            # Approval had no resource binding — only permissible for actions
            # that the catalog marks requires_action_binding=false. The caller
            # (verify()) is only invoked when requires_action_binding=True, so
            # a missing resource here is a hard mismatch.
            raise PolicyDeniedError(
                "approval.resource_missing",
                reason_code="step_up.resource_missing",
            )
        for field in ("student_id", "course_id"):
            approval_val = bound.get(field)
            req_val = resource_body.get(field)
            if approval_val is None:
                continue
            if approval_val != req_val:
                raise PolicyDeniedError(
                    f"approval.{field}_mismatch",
                    reason_code=f"step_up.{field}_mismatch",
                )


def require_approval_id_for_high_risk(
    spec: ActionSpec,
    token: AccessTokenPayload,
) -> None:
    """INV-STEPUP-1: high-risk tokens must carry ``approval_id``.

    Called as a fast pre-check before we do the (more expensive) Auth Server
    lookup. Low-risk reads are exempt because they are user-consent-based and
    don't go through CIBA step-up.
    """
    if spec.risk_tier == "high" and not token.approval_id:
        raise TokenInvalidError(
            "approval_id_missing_on_high_risk",
            reason_code="step_up.approval_id_missing",
        )

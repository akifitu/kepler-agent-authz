"""PDP HTTP surface.

Two endpoints:

* ``POST /v1/decision`` — the canonical decision endpoint the Gateway
  calls on every agent request. The body MUST conform to
  :class:`services.pdp.app.domain.DecisionRequest`; drift in the
  Gateway → PDP contract fails here with HTTP 400 rather than producing
  a confusing "permit because field was missing" outcome.
* ``GET /v1/policies`` — introspection for the thesis dashboard. Returns
  the loaded rule order, enabled flags, thresholds and policy version so
  a reviewer can see exactly what the engine is executing right now.

Responses always conform to
:class:`services.pdp.app.domain.DecisionResult`.

Note on audit: the PDP intentionally does NOT write to the shared
institutional audit log. Every policy decision is already audited by
the Gateway (``POLICY_EVALUATED`` event), including the PDP's
``policy_name`` / ``reason`` / ``metadata`` fields. Letting the PDP also
write audit events would (a) duplicate rows in the thesis audit view and
(b) introduce a side-effect into what the architecture chapter describes
as a "pure decision service". We use a plain Python logger for local
developer observability instead.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError

from shared.kepler_common.logging_setup import get_logger

from ..domain import DecisionRequest, DecisionResult
from ..runtime import evaluator, policy

log = get_logger("pdp.decision")

router = APIRouter(prefix="/v1", tags=["decision"])


@router.post("/decision", response_model=DecisionResult)
async def decide(req: Request) -> dict[str, Any]:
    try:
        body: dict[str, Any] = await req.json()
    except Exception as err:
        raise HTTPException(400, "invalid_json") from err

    try:
        parsed = DecisionRequest.model_validate(body)
    except ValidationError as err:
        # Surface the first error concisely. We log + return 400, but do
        # NOT try to audit the malformed payload — audit is the Gateway's
        # responsibility and PDP must stay side-effect free.
        first = err.errors()[0] if err.errors() else {}
        loc = ".".join(str(p) for p in first.get("loc", ()))
        msg = first.get("msg", "invalid")
        log.warning("pdp.invalid_context loc=%s msg=%s", loc, msg)
        raise HTTPException(400, f"invalid_context:{loc}:{msg}") from err

    # Rules still read from a plain dict (cheaper and looser than pulling
    # them all over to pydantic, and lets policy authors add new fields
    # without touching the schema).
    result = evaluator.evaluate(parsed.model_dump())

    # Debug-level only: this is developer observability, not institutional
    # audit. The Gateway owns the audit record for every decision.
    log.info(
        "pdp.decision decision=%s policy_name=%s action=%s agent=%s subject=%s",
        result.get("decision"),
        result.get("policy_name"),
        parsed.action.name,
        parsed.actor.id,
        parsed.subject.id,
    )
    return result


@router.get("/policies")
async def list_policies() -> dict[str, Any]:
    return {
        "policy_version": policy.policy_version,
        "rules": [
            {
                **r.model_dump(),
                # Expose the registered Python implementation alongside
                # the config entry so a reviewer can quickly see which
                # rules in the bundle are actually wired up.
                "implementation_registered": _is_registered(r.name),
            }
            for r in policy.rules
        ],
        "thresholds": policy.thresholds,
    }


def _is_registered(rule_name: str) -> bool:
    from ..engine.rule_registry import get_rule

    return get_rule(rule_name) is not None

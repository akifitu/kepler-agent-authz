"""Single universal action endpoint: ``POST /v1/actions/{action_name}``.

The Gateway's full PEP control flow runs here. The order is deliberate:

    1. Normalize action name (trim + lowercase) and resolve ActionSpec.
    2. Parse Bearer token → JWT structural + signature validation.
    3. Introspect against Auth Server (revocation, subject state, consent).
    4. Harden the resource body (subject-bound student_id).
    5. Enforce PEP-layer binding invariants (scope, risk tier, token.action,
       token.resource). INV-BIND-*.
    6. Enforce step-up binding against Auth Server approval record, for any
       token that carries an ``approval_id`` (always true for high-risk, and
       present on low-risk tokens minted from a mobile approval). This
       fail-closes on Auth Server unreachable. INV-STEPUP-*.
    7. Short-circuit via idempotency store for high-risk write retries.
    8. Collect risk signals (velocity, unusual hour, replay, reg-window).
    9. Build AuthZEN decision request and call PDP.
   10. Honour the PDP decision: permit → proxy to Kepler + obligations;
       step_up → 202 with challenge hint; deny → 403.
   11. Cache the response for ``Idempotency-Key`` replay.

Every branch emits an audit event. No token bytes are ever logged; JTIs are
truncated via :mod:`redaction` helpers.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from shared.kepler_common.audit_types import EventType
from shared.kepler_common.correlation import get_request_id
from shared.kepler_common.dpop import DPoPValidationError, verify_proof
from shared.kepler_common.errors import KeplerAuthzError

from ..config import settings
from ..pep.action_binding import enforce as enforce_binding
from ..pep.context_enricher import build_decision_request
from ..pep.idempotency import IdempotencyConflict
from ..pep.redaction import redact_resource, short
from ..pep.resource_harden import harden_resource
from ..pep.step_up import build_hint as build_step_up_hint
from ..pep.step_up_binding import (
    ApprovalLookupError,
    require_approval_id_for_high_risk,
)
from ..pep.token_validator import validate as validate_token
from ..runtime import (
    audit,
    catalog,
    dpop_replay,
    idempotency,
    introspection,
    jwks_cache,
    kepler,
    obligations,
    pdp,
    risk_collector,
    rate_limits,
    step_up_binding,
)

router = APIRouter(prefix="/v1/actions", tags=["actions"])


class ActionRequest(BaseModel):
    resource: dict[str, Any] = Field(default_factory=dict)
    query: dict[str, Any] | None = None


def _bearer(request: Request) -> str:
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        raise HTTPException(401, "missing_bearer_token")
    return auth.split(" ", 1)[1]


def _normalize_action_name(raw: str) -> str:
    """Action namespace is canonical lowercase, dot-separated. Accept
    surrounding whitespace and uppercase and normalize them away."""
    return (raw or "").strip().lower()


def _audit_subject(payload) -> dict[str, Any]:
    """Build the audit subject dict. We deliberately DO NOT log the full
    JTI inside ``subject`` — the AuditEvent already has a top-level
    ``token_jti`` field which we populate with the shortened prefix."""
    return {"user_id": payload.sub}


def _audit_actor(payload) -> dict[str, Any]:
    return {"agent_client_id": payload.act.sub}


def _request_fingerprint(action: str, resource: dict[str, Any], jti: str) -> str:
    """Stable key for idempotency: (jti, action, resource)."""
    import json
    return json.dumps(
        {"jti": jti, "action": action, "resource": resource},
        sort_keys=True,
        default=str,
    )


def _enforce_rate_limit(*, key: str, limit: int, window_seconds: int, action: str) -> None:
    retry_after = rate_limits.hit(key=key, limit=limit, window_seconds=window_seconds)
    if retry_after is None:
        return
    audit.emit(
        EventType.RATE_LIMIT_EXCEEDED,
        request_id=get_request_id(),
        result="failure",
        error_code="rate_limited",
        extra={
            "bucket": key,
            "action": action,
            "limit": limit,
            "window_seconds": window_seconds,
            "retry_after": retry_after,
        },
    )
    raise HTTPException(429, "rate_limited", headers={"Retry-After": str(retry_after)})


@router.post("/{action_name}")
async def invoke_action(
    action_name: str,
    body: ActionRequest,
    request: Request,
):
    rid = get_request_id()

    # (1) Normalize namespace ----------------------------------------------
    action_name = _normalize_action_name(action_name)
    spec = catalog.get(action_name)
    if spec is None:
        raise HTTPException(404, f"unknown_action:{action_name}")

    audit.emit(
        EventType.ACTION_REQUESTED,
        request_id=rid,
        action=action_name,
        resource=redact_resource(body.resource),
        result="pending",
    )

    token_str = _bearer(request)

    # (2) Token validation -------------------------------------------------
    try:
        payload = await validate_token(token_str, jwks_cache)
    except KeplerAuthzError as err:
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            action=action_name,
            resource=redact_resource(body.resource),
            reasons=[err.reason_code],
            result="failure",
            error_code=err.oauth_code,
        )
        raise HTTPException(err.http_status, err.reason_code) from err

    if spec.risk_tier == "high":
        dpop = request.headers.get("dpop")
        if not dpop:
            raise HTTPException(401, "dpop.required")
        try:
            proof = verify_proof(
                dpop,
                htm=request.method,
                htu=str(request.url),
                access_token=token_str,
                max_age_seconds=settings.dpop_proof_max_age_seconds,
                replay_store=dpop_replay,
            )
        except DPoPValidationError as err:
            audit.emit(
                EventType.ACTION_DENIED,
                request_id=rid,
                action=action_name,
                resource=redact_resource(body.resource),
                reasons=[err.reason_code],
                result="failure",
                error_code="invalid_token",
            )
            raise HTTPException(401, err.reason_code) from err
        bound_jkt = (payload.cnf or {}).get("jkt") if payload.cnf else None
        if bound_jkt is None:
            raise HTTPException(401, "dpop.binding_missing")
        if bound_jkt != proof.jkt:
            raise HTTPException(401, "dpop.bad_jkt")
        dpop_jkt = proof.jkt
    else:
        dpop_jkt = None

    # (3) Introspection (fail-closed on Auth Server error) ----------------
    # Delegated tokens are operationally sensitive: mobile grant revoke and
    # agent kill-switch events must take effect immediately. We therefore
    # bypass the short-lived introspection cache for all delegated calls,
    # not only high-risk writes.
    bypass = True
    try:
        intro = await introspection.introspect(token_str, payload.jti, bypass_cache=bypass)
    except KeplerAuthzError as err:
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            token_jti=short(payload.jti),
            action=action_name,
            resource=redact_resource(body.resource),
            reasons=[err.reason_code],
            result="failure",
            error_code=err.oauth_code,
        )
        raise HTTPException(err.http_status, err.reason_code) from err

    if not intro.get("active", False):
        reasons = intro.get("reasons") or ["introspect.inactive"]
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            token_jti=short(payload.jti),
            subject=_audit_subject(payload),
            actor=_audit_actor(payload),
            action=action_name,
            resource=redact_resource(body.resource),
            reasons=reasons,
            result="failure",
            error_code="invalid_token",
        )
        raise HTTPException(401, ",".join(reasons))

    _enforce_rate_limit(
        key=f"action:{payload.act.sub}:{payload.sub}",
        limit=settings.action_rate_limit_per_pair,
        window_seconds=settings.action_rate_limit_window_seconds,
        action=action_name,
    )

    # (4) Resource hardening — pin subject-bound student_id from introspect
    subject_state = intro.get("subject_state") or {}
    kepler_student_id = subject_state.get("kepler_student_id")
    try:
        hardened_resource = harden_resource(
            spec=spec,
            resource_body=body.resource,
            kepler_student_id=kepler_student_id,
        )
    except KeplerAuthzError as err:
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            token_jti=short(payload.jti),
            subject=_audit_subject(payload),
            actor=_audit_actor(payload),
            consent_id=payload.consent_id,
            action=action_name,
            resource=redact_resource(body.resource),
            reasons=[err.reason_code],
            result="failure",
            error_code=err.oauth_code,
        )
        raise HTTPException(err.http_status, err.reason_code) from err

    # (5) Cryptographic & structural binding (PEP-layer) -------------------
    try:
        enforce_binding(
            spec=spec,
            request_action=action_name,
            resource_body=hardened_resource,
            token=payload,
        )
    except KeplerAuthzError as err:
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            token_jti=short(payload.jti),
            subject=_audit_subject(payload),
            actor=_audit_actor(payload),
            consent_id=payload.consent_id,
            action=action_name,
            resource=redact_resource(hardened_resource),
            reasons=[err.reason_code],
            result="failure",
            error_code=err.oauth_code,
        )
        raise HTTPException(err.http_status, err.reason_code) from err

    # (6) Step-up binding against Auth Server approval state --------------
    try:
        require_approval_id_for_high_risk(spec, payload)
    except KeplerAuthzError as err:
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            token_jti=short(payload.jti),
            subject=_audit_subject(payload),
            actor=_audit_actor(payload),
            action=action_name,
            resource=redact_resource(hardened_resource),
            reasons=[err.reason_code],
            result="failure",
            error_code=err.oauth_code,
        )
        raise HTTPException(err.http_status, err.reason_code) from err

    approval: dict[str, Any] | None = None
    if payload.approval_id:
        try:
            approval = await step_up_binding.fetch_approval(payload.approval_id)
        except ApprovalLookupError as err:
            # Fail-closed: we cannot verify the approval. For high-risk we
            # hard-deny. For low-risk reads we still hard-deny because the
            # token CLAIMED to be approval-backed: we will not run a request
            # under an unverifiable binding claim.
            audit.emit(
                EventType.ACTION_DENIED,
                request_id=rid,
                token_jti=short(payload.jti),
                subject=_audit_subject(payload),
                actor=_audit_actor(payload),
                action=action_name,
                resource=redact_resource(hardened_resource),
                reasons=[f"step_up.lookup_failed:{err}"],
                result="failure",
                error_code="step_up_lookup_failed",
            )
            raise HTTPException(503, "step_up_lookup_failed") from err

        if spec.requires_action_binding:
            try:
                step_up_binding.verify(
                    spec=spec,
                    request_action=action_name,
                    resource_body=hardened_resource,
                    token=payload,
                    approval=approval,
                )
            except KeplerAuthzError as err:
                audit.emit(
                    EventType.ACTION_DENIED,
                    request_id=rid,
                    token_jti=short(payload.jti),
                    subject=_audit_subject(payload),
                    actor=_audit_actor(payload),
                    action=action_name,
                    resource=redact_resource(hardened_resource),
                    reasons=[err.reason_code],
                    result="failure",
                    error_code=err.oauth_code,
                )
                raise HTTPException(err.http_status, err.reason_code) from err

    step_up_satisfied = step_up_binding.is_step_up_satisfied(
        token=payload, approval=approval
    )

    # (7) Idempotency short-circuit ---------------------------------------
    idem_key = request.headers.get("idempotency-key")
    fingerprint = _request_fingerprint(action_name, hardened_resource, payload.jti)
    try:
        cached = idempotency.lookup(
            agent_id=payload.act.sub,
            key=idem_key,
            fingerprint=fingerprint,
        )
    except IdempotencyConflict:
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            token_jti=short(payload.jti),
            subject=_audit_subject(payload),
            actor=_audit_actor(payload),
            action=action_name,
            resource=redact_resource(hardened_resource),
            reasons=["idempotency.fingerprint_mismatch"],
            result="failure",
            error_code="idempotency_conflict",
        )
        raise HTTPException(409, "idempotency_conflict")
    if cached is not None:
        cached_status, cached_body = cached
        audit.emit(
            EventType.ACTION_PERMITTED,
            request_id=rid,
            token_jti=short(payload.jti),
            subject=_audit_subject(payload),
            actor=_audit_actor(payload),
            action=action_name,
            resource=redact_resource(hardened_resource),
            result="success",
            extra={"cached": True, "idempotency_key_prefix": short(idem_key)},
        )
        return JSONResponse(status_code=cached_status, content=cached_body)

    # (8) Risk signals -----------------------------------------------------
    # Pull agent properties from the introspection response whenever the Auth
    # Server returned them; this is the authoritative source for trust tier
    # and is_active. We fall back to token-bound defaults only when the Auth
    # Server omits them, which we treat as the conservative tier1 posture.
    agent_state = intro.get("agent_state") or {}
    agent_props = {
        "trust_tier": agent_state.get("trust_tier", "tier1"),
        "is_active": bool(agent_state.get("is_active", True)),
        "risk_tier_cap": agent_state.get("risk_tier_cap", "low"),
        "version": agent_state.get("version") or payload.act.agent_version,
        "model": agent_state.get("model") or payload.act.agent_model,
    }

    risk_signals = await risk_collector.collect(
        agent_client_id=payload.act.sub,
        action_risk_tier=spec.risk_tier,
        token_jti=payload.jti,
        resource_body=hardened_resource,
        dpop_jkt=dpop_jkt,
    )
    risk_signals["ip"] = request.client.host if request.client else None

    # (9) PDP decision -----------------------------------------------------
    decision_req = build_decision_request(
        request=request,
        request_id=rid,
        action_spec=spec,
        resource_body=hardened_resource,
        token_payload=payload,
        introspection=intro,
        agent_props=agent_props,
        risk_signals=risk_signals,
        step_up_satisfied=step_up_satisfied,
    )

    decision = await pdp.decide(decision_req)

    audit.emit(
        EventType.POLICY_EVALUATED,
        request_id=rid,
        token_jti=short(payload.jti),
        subject=_audit_subject(payload),
        actor=_audit_actor(payload),
        consent_id=payload.consent_id,
        action=action_name,
        resource=redact_resource(hardened_resource),
        decision=decision.get("decision"),
        reasons=decision.get("reasons") or [],
        result="success",
        extra={
            "policy_name": decision.get("policy_name"),
            "policy_reason": decision.get("reason"),
            "metadata": decision.get("metadata"),
        },
    )

    decision_kind = decision.get("decision")

    # (10a) Step-up challenge hint ----------------------------------------
    if decision_kind == "step_up":
        hint = build_step_up_hint(
            auth_server_url=settings.auth_server_url,
            spec=spec,
            resource_body=hardened_resource,
            token=payload,
            reasons=decision.get("reasons") or [],
        )
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            token_jti=short(payload.jti),
            subject=_audit_subject(payload),
            actor=_audit_actor(payload),
            consent_id=payload.consent_id,
            action=action_name,
            resource=redact_resource(hardened_resource),
            reasons=decision.get("reasons") or [],
            result="step_up_required",
            error_code="step_up_required",
        )
        return JSONResponse(status_code=202, content=hint)

    # (10b) Policy deny ---------------------------------------------------
    if decision_kind != "permit":
        audit.emit(
            EventType.ACTION_DENIED,
            request_id=rid,
            token_jti=short(payload.jti),
            subject=_audit_subject(payload),
            actor=_audit_actor(payload),
            consent_id=payload.consent_id,
            action=action_name,
            resource=redact_resource(hardened_resource),
            reasons=decision.get("reasons") or [],
            result="failure",
            error_code="policy_denied",
        )
        raise HTTPException(
            403, {"error": "policy_denied", "reasons": decision.get("reasons")}
        )

    audit.emit(
        EventType.ACTION_PERMITTED,
        request_id=rid,
        token_jti=short(payload.jti),
        subject=_audit_subject(payload),
        actor=_audit_actor(payload),
        consent_id=payload.consent_id,
        action=action_name,
        resource=redact_resource(hardened_resource),
        reasons=decision.get("reasons") or [],
        result="success",
    )

    # (10c) Proxy to Kepler ----------------------------------------------
    status, kepler_body = await kepler.call(spec, hardened_resource, body.query)

    audit.emit(
        EventType.KEPLER_CALLED,
        request_id=rid,
        token_jti=short(payload.jti),
        subject=_audit_subject(payload),
        actor=_audit_actor(payload),
        action=action_name,
        resource=redact_resource(hardened_resource),
        result="pending",
        extra={"method": spec.kepler_method, "path": spec.kepler_path},
    )

    kepler_ok = 200 <= status < 300
    audit.emit(
        EventType.KEPLER_RESPONSE if kepler_ok else EventType.KEPLER_ERROR,
        request_id=rid,
        token_jti=short(payload.jti),
        subject=_audit_subject(payload),
        actor=_audit_actor(payload),
        action=action_name,
        resource=redact_resource(hardened_resource),
        result="success" if kepler_ok else "failure",
        extra={"http_status": status},
    )

    if kepler_ok:
        await obligations.execute_all(decision.get("obligations") or [])

    if not kepler_ok:
        raise HTTPException(status, kepler_body or {"error": "kepler_error"})

    response_body = {
        "action": action_name,
        "data": kepler_body,
        "decision": decision.get("decision"),
        "reasons": decision.get("reasons") or [],
    }

    # (11) Idempotency cache ---------------------------------------------
    idempotency.store(
        agent_id=payload.act.sub,
        key=idem_key,
        fingerprint=fingerprint,
        status_code=200,
        body=response_body,
    )

    return response_body

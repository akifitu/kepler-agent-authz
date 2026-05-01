"""Pydantic response models for the Auth Server HTTP surface.

These models freeze the shape of the JSON the Gateway, PDP and mobile app
consume. Previously every endpoint returned ad-hoc ``dict`` literals and the
field names drifted across commits a few times. Declaring them as Pydantic
models gives us three things for free:

1. FastAPI validates outgoing payloads, so a partially-populated internal
   dict can never reach a caller silently.
2. The generated OpenAPI schema stays in lock-step with the actual wire
   format, which is important for the Gateway/PDP contract tests.
3. Adding a new field in one model forces a conscious decision about
   whether every caller can tolerate it.

The models deliberately match the existing JSON shapes byte-for-byte so
downstream clients (``pep/introspection_client.py``,
``pep/step_up_binding.py``, mobile simulator, ``services/pdp``) do not need
any migration.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- Consents ----------


class ConsentView(_Strict):
    consent_id: str
    user_id: str
    agent_client_id: str
    scope: list[str]
    action: str | None = None
    resource: dict[str, Any] | None = None
    risk_tier_allowed: str
    status: str
    granted_at: str
    expires_at: str
    max_uses: int
    current_uses: int


class ConsentStateCounter(_Strict):
    current_uses: int
    max_uses: int
    status: str


class ConsentRevokeResult(_Strict):
    status: str


# ---------- Mobile approvals ----------


class MobileLoginResponse(_Strict):
    user_id: str
    username: str
    display_name: str | None = None
    session_token: str
    issued_at: str
    expires_at: str


class MobileLogoutResult(_Strict):
    status: str


class MobileDeviceView(_Strict):
    device_id: str
    user_id: str
    status: str
    enrolled_at: str
    public_key_ed25519: str
    platform: str | None = None
    model: str | None = None
    app_client_id: str | None = None
    registered_via: str


class MobileGrantView(_Strict):
    consent_id: str
    user_id: str
    agent_client_id: str
    agent_display_name: str
    agent_model: str | None = None
    agent_version: str | None = None
    system_id: str
    system_display_name: str
    scope: list[str]
    requested_scopes: list[str]
    action: str | None = None
    action_display_name: str | None = None
    action_description: str | None = None
    resource: dict[str, Any] | None = None
    resource_summary: str | None = None
    risk_tier: str
    status: str
    granted_at: str
    expires_at: str
    max_uses: int
    current_uses: int
    revocable: bool = True


class MobileGrantList(_Strict):
    items: list[MobileGrantView]


class MobileActionHistoryItem(_Strict):
    event_id: str
    request_id: str
    happened_at: str
    action: str | None = None
    action_display_name: str | None = None
    action_description: str | None = None
    agent_client_id: str
    agent_display_name: str
    agent_model: str | None = None
    agent_version: str | None = None
    system_id: str
    system_display_name: str
    resource: dict[str, Any] | None = None
    resource_summary: str | None = None
    result: str
    http_status: int | None = None
    consent_id: str | None = None
    grant_status: str | None = None
    grant_granted_at: str | None = None
    grant_expires_at: str | None = None
    grant_max_uses: int | None = None
    grant_current_uses: int | None = None
    token_jti_prefix: str | None = None
    reasons: list[str] = Field(default_factory=list)


class MobileActionHistoryList(_Strict):
    items: list[MobileActionHistoryItem]


class ApprovalView(_Strict):
    auth_req_id: str
    user_id: str
    agent_client_id: str
    agent_display_name: str
    agent_model: str | None = None
    agent_version: str | None = None
    system_id: str
    system_display_name: str
    scope: list[str]
    requested_scopes: list[str]
    action: str | None = None
    action_display_name: str | None = None
    action_description: str | None = None
    resource: dict[str, Any] | None = None
    resource_summary: str | None = None
    risk_tier: str
    binding_message: str | None = None
    created_at: str
    expires_at: str
    duration_seconds: int
    max_uses: int


class ApprovalDetail(ApprovalView):
    status: str


class ApprovalList(_Strict):
    items: list[ApprovalView]


class ApprovalDecisionResult(_Strict):
    status: str


# ---------- Internal (Gateway-facing) ----------


class ApprovalBindingView(_Strict):
    auth_req_id: str
    status: str
    user_id: str
    agent_client_id: str
    action: str | None = None
    resource: dict[str, Any] | None = None
    risk_tier: str
    scope: list[str]
    expires_at: str
    decided_at: str | None = None
    consumed_at: str | None = None
    consumed_by_jti: str | None = None
    consent_id: str | None = None


# ---------- Introspection ----------


class SubjectState(_Strict):
    user_id: str
    status: str
    kepler_student_id: str | None = None


class AgentState(_Strict):
    client_id: str
    is_active: bool
    trust_tier: str
    risk_tier_cap: str
    version: str | None = None
    model: str | None = None


class ConsentStateView(_Strict):
    consent_id: str
    status: str
    current_uses: int
    max_uses: int
    expires_at: str


class IntrospectResponse(_Strict):
    active: bool
    # When ``active`` is False due to a signature/format failure we skip the
    # DB lookups and return just the top-level flag plus ``reason``; the
    # remaining fields are populated only when we actually have a token
    # record.
    reason: str | None = None
    claims: dict[str, Any] | None = None
    subject_state: SubjectState | None = None
    agent_state: AgentState | None = None
    consent_state: ConsentStateView | None = None
    reasons: list[str] = Field(default_factory=list)


class RevokeResult(_Strict):
    revoked: bool

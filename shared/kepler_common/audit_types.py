"""Audit event Pydantic models aligned with contracts/schemas/audit-event.schema.json.

Append-only JSONL writer is intentionally simple: every service owns its file,
filenames include the service name, lines are joined by request_id during
forensic analysis.
"""

from __future__ import annotations

import enum
import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class EventType(str, enum.Enum):
    CIBA_INITIATED = "authz.ciba_initiated"
    ENVELOPE_CHECK_FAILED = "authz.envelope_check_failed"
    APPROVAL_PENDING = "authz.approval_pending"
    APPROVAL_APPROVED = "authz.approval_approved"
    APPROVAL_DENIED = "authz.approval_denied"
    APPROVAL_EXPIRED = "authz.approval_expired"
    TOKEN_ISSUED = "authz.token_issued"
    TOKEN_INTROSPECTED = "authz.token_introspected"
    TOKEN_REVOKED = "authz.token_revoked"
    AGENT_DEACTIVATED = "authz.agent_deactivated"
    MOBILE_LOGIN_SUCCESS = "mobile.login_success"
    MOBILE_LOGIN_FAILED = "mobile.login_failed"
    MOBILE_LOGOUT = "mobile.logout"
    MOBILE_PUSH_SENT = "mobile.push_sent"
    DEVICE_REGISTERED = "device.registered"
    DEVICE_REVOKED = "device.revoked"
    RATE_LIMIT_EXCEEDED = "security.rate_limit_exceeded"
    CONSENT_CREATED = "consent.created"
    CONSENT_CONSUMED = "consent.consumed"
    CONSENT_EXHAUSTED = "consent.exhausted"
    CONSENT_REVOKED = "consent.revoked"
    ACTION_REQUESTED = "action.requested"
    ACTION_PERMITTED = "action.permitted"
    ACTION_DENIED = "action.denied"
    KEPLER_CALLED = "action.kepler_called"
    KEPLER_RESPONSE = "action.kepler_response"
    KEPLER_ERROR = "action.kepler_error"
    POLICY_EVALUATED = "policy.evaluated"


class Actor(BaseModel):
    agent_client_id: str
    agent_version: str | None = None
    agent_model: str | None = None


class Subject(BaseModel):
    user_id: str


class AuditEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: EventType
    ts: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    request_id: str
    service: str
    actor: Actor | None = None
    subject: Subject | None = None
    token_jti: str | None = None
    consent_id: str | None = None
    action: str | None = None
    resource: dict[str, Any] | None = None
    decision: str | None = None
    reasons: list[str] = Field(default_factory=list)
    result: str | None = None
    error_code: str | None = None
    prev_event_hash: str | None = None
    extra: dict[str, Any] | None = None


class AuditWriter:
    """Append-only JSONL writer. Each service gets a file under audit/storage/."""

    def __init__(self, base_dir: str | Path, service: str):
        self.base_dir = Path(base_dir)
        self.service = service
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.base_dir / f"{service}.jsonl"

    def write(self, event: AuditEvent) -> None:
        line = event.model_dump_json(exclude_none=False)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line)
            f.write(os.linesep)

    def emit(self, event_type: EventType, request_id: str, **fields: Any) -> AuditEvent:
        event = AuditEvent(
            event_type=event_type,
            request_id=request_id,
            service=self.service,
            **fields,
        )
        self.write(event)
        return event


def read_events(path: str | Path) -> list[AuditEvent]:
    """Utility for tests / forensic analysis."""
    out: list[AuditEvent] = []
    p = Path(path)
    if not p.exists():
        return out
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            out.append(AuditEvent.model_validate(data))
    return out

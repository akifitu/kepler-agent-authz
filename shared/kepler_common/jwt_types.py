"""Pydantic models for the delegated access-token JWT payload.

Mirrors contracts/schemas/jwt-claims.schema.json. Used by Auth Server (mint),
Gateway (validate), and PDP (inspect).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ActClaim(BaseModel):
    sub: str = Field(description="Agent client_id.")
    agent_version: str | None = None
    agent_model: str | None = None

    model_config = ConfigDict(extra="allow")


class ResourceBinding(BaseModel):
    type: str
    student_id: str | None = None
    course_id: str | None = None

    model_config = ConfigDict(extra="allow")


class AccessTokenPayload(BaseModel):
    iss: str
    sub: str
    act: ActClaim
    azp: str
    aud: Literal["kepler-gateway"]
    scope: str
    consent_id: str
    approval_id: str | None = None
    action: str | None = None
    resource: ResourceBinding | None = None
    risk_tier: Literal["low", "high"]
    max_uses: int | None = None
    jti: str
    iat: int
    nbf: int
    exp: int
    cnf: dict[str, Any] | None = None

    model_config = ConfigDict(extra="forbid")

    def scope_list(self) -> list[str]:
        return [s for s in self.scope.split() if s]

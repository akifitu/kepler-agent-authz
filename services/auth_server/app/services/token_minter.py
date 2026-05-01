"""Mint delegated Ed25519 JWT access tokens.

Produces two variants:
- Low-risk: broader scope, longer TTL, multi-use. No action/resource claims.
- High-risk / action-bound: action + resource claims, TTL <= 5 min, max_uses=1.

Both carry the RFC 8693 `act` claim so that the actor (agent) is distinct from
the subject (user). `aud` is always "kepler-gateway".
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from ..crypto import signer
from ..crypto.keys import KeyManager
from ..domain.models import Agent, Consent
from shared.kepler_common.jwt_types import AccessTokenPayload, ActClaim, ResourceBinding


class TokenMintResult:
    def __init__(self, jwt_str: str, payload: AccessTokenPayload):
        self.jwt = jwt_str
        self.payload = payload


class TokenMinter:
    def __init__(self, keys: KeyManager, issuer: str):
        self.keys = keys
        self.issuer = issuer

    def mint(
        self,
        *,
        user_id: str,
        agent: Agent,
        consent: Consent,
        risk_tier: str,
        scope_list: list[str],
        ttl_seconds: int,
        max_uses: int,
        action: str | None = None,
        resource: dict | None = None,
        approval_id: str | None = None,
        jti: str | None = None,
        cnf: dict | None = None,
    ) -> TokenMintResult:
        now = datetime.now(UTC)
        exp = now + timedelta(seconds=ttl_seconds)
        jti = jti or str(uuid.uuid4())

        payload = AccessTokenPayload(
            iss=self.issuer,
            sub=user_id,
            act=ActClaim(
                sub=agent.client_id,
                agent_version=agent.version,
                agent_model=agent.model,
            ),
            azp=agent.client_id,
            aud="kepler-gateway",
            scope=" ".join(scope_list),
            consent_id=consent.consent_id,
            approval_id=approval_id,
            action=action,
            resource=ResourceBinding(**resource) if resource else None,
            risk_tier=risk_tier,  # type: ignore[arg-type]
            max_uses=max_uses,
            jti=jti,
            iat=int(now.timestamp()),
            nbf=int(now.timestamp()),
            exp=int(exp.timestamp()),
            cnf=cnf,
        )

        token = signer.encode(
            payload.model_dump(exclude_none=True),
            kid=self.keys.kid,
            private_pem=self.keys.private_pem(),
        )
        return TokenMintResult(token, payload)

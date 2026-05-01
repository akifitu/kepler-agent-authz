"""JWT crypto/format validation. Does NOT inspect consent or policy state."""

from __future__ import annotations

import time

import httpx
from authlib.jose import JsonWebToken
from authlib.jose.errors import JoseError

from shared.kepler_common.errors import TokenExpiredError, TokenInvalidError
from shared.kepler_common.jwt_types import AccessTokenPayload

from ..config import settings

_JWT = JsonWebToken(algorithms=["EdDSA"])


class JWKSCache:
    def __init__(self, auth_server_url: str, ttl_seconds: int = 300):
        self.auth_server_url = auth_server_url.rstrip("/")
        self.ttl = ttl_seconds
        self._jwks: dict | None = None
        self._fetched_at: float = 0.0

    async def get(self) -> dict:
        now = time.time()
        if self._jwks is None or now - self._fetched_at > self.ttl:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(
                        f"{self.auth_server_url}/.well-known/jwks.json"
                    )
                    resp.raise_for_status()
                    self._jwks = resp.json()
                    self._fetched_at = now
            except httpx.HTTPError as err:
                # Fail-closed: if we cannot refresh JWKS and have no cached
                # copy we refuse the request. A stale-but-valid cached copy
                # is still preferred over a hard outage.
                if self._jwks is None:
                    raise TokenInvalidError(
                        f"jwks_unreachable:{err.__class__.__name__}",
                        "token.jwks_unreachable",
                    ) from err
        assert self._jwks is not None
        return self._jwks


async def validate(token: str, jwks: JWKSCache) -> AccessTokenPayload:
    try:
        keys = await jwks.get()
        claims = _JWT.decode(token, keys)
    except JoseError as err:
        raise TokenInvalidError(f"jwt_decode_failed: {err}", "token.invalid_signature") from err

    try:
        payload = AccessTokenPayload.model_validate(dict(claims))
    except Exception as err:
        raise TokenInvalidError(f"payload_shape_invalid: {err}", "token.bad_claims") from err

    now = int(time.time())
    if payload.exp <= now:
        raise TokenExpiredError()
    if payload.nbf > now + 5:  # small clock skew
        raise TokenInvalidError("token_not_yet_valid", "token.nbf")
    if payload.aud != settings.expected_audience:
        raise TokenInvalidError("wrong_audience", "token.bad_aud")
    # Defence-in-depth: even if JWKS somehow returned a compromised key, a
    # mismatching issuer would still reject the token. Prevents cross-tenant
    # reuse against future multi-issuer deployments.
    if payload.iss != settings.expected_issuer:
        raise TokenInvalidError("wrong_issuer", "token.bad_iss")
    return payload

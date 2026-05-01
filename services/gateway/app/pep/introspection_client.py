"""Thin client for Auth Server /v1/introspect with per-jti TTL caching.

High-risk tokens bypass the cache so revocation is instantaneous for the
single critical call the token permits.
"""

from __future__ import annotations

import time

import httpx

from shared.kepler_common.correlation import propagate_headers
from shared.kepler_common.errors import TokenInvalidError


class IntrospectionClient:
    def __init__(self, auth_server_url: str, *, service_token: str, cache_ttl: int = 30):
        self.url = auth_server_url.rstrip("/")
        self._service_token = service_token
        self.ttl = cache_ttl
        self._cache: dict[str, tuple[float, dict]] = {}

    def _get_cached(self, jti: str) -> dict | None:
        entry = self._cache.get(jti)
        if not entry:
            return None
        ts, data = entry
        if time.time() - ts > self.ttl:
            self._cache.pop(jti, None)
            return None
        return data

    async def introspect(self, token: str, jti: str, *, bypass_cache: bool = False) -> dict:
        if not bypass_cache:
            cached = self._get_cached(jti)
            if cached is not None:
                return cached
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.url}/v1/introspect",
                    data={"token": token},
                    headers={
                        **propagate_headers(),
                        "X-Service-Token": self._service_token,
                    },
                )
        except httpx.HTTPError as err:
            # Fail-closed: treat transport errors as invalid-token so the
            # Gateway can never permit a request while Auth Server is down.
            raise TokenInvalidError(
                f"introspect_unreachable:{err.__class__.__name__}",
                "introspect.unreachable",
            ) from err
        if resp.status_code != 200:
            raise TokenInvalidError(
                f"introspect_http_{resp.status_code}", "introspect.error"
            )
        try:
            data = resp.json()
        except ValueError as err:
            raise TokenInvalidError(
                "introspect_bad_json", "introspect.bad_json"
            ) from err
        if not bypass_cache and data.get("active"):
            self._cache[jti] = (time.time(), data)
        return data

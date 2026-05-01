"""Execute PDP-emitted obligations (e.g., consent.consume, audit.high_risk_executed)."""

from __future__ import annotations

from typing import Any

import httpx

from shared.kepler_common.correlation import propagate_headers
from shared.kepler_common.logging_setup import get_logger

log = get_logger("gateway.obligations")


class ObligationExecutor:
    def __init__(self, auth_server_url: str, service_token: str):
        self.auth_server_url = auth_server_url.rstrip("/")
        self._service_token = service_token

    async def execute_all(self, obligations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for ob in obligations or []:
            result = await self._execute(ob)
            results.append(result)
        return results

    async def _execute(self, ob: dict[str, Any]) -> dict[str, Any]:
        ob_id = ob.get("id")
        params = ob.get("params") or {}
        if ob_id == "consent.consume":
            return await self._consume(params)
        log.info("obligation.noop", obligation_id=ob_id)
        return {"id": ob_id, "status": "noop"}

    async def _consume(self, params: dict[str, Any]) -> dict[str, Any]:
        consent_id = params.get("consent_id")
        amount = int(params.get("amount", 1))
        if not consent_id:
            return {"id": "consent.consume", "status": "error", "error": "missing_consent_id"}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.auth_server_url}/v1/consents/{consent_id}/consume",
                    json={"amount": amount},
                    headers={**propagate_headers(), "X-Service-Token": self._service_token},
                )
            return {
                "id": "consent.consume",
                "status": "ok" if resp.status_code == 200 else "error",
                "http_status": resp.status_code,
                "body": resp.json() if resp.headers.get("content-type", "").startswith("application/json") else None,
            }
        except Exception as err:
            return {"id": "consent.consume", "status": "error", "error": str(err)}

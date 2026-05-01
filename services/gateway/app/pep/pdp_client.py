"""AuthZEN-aligned PDP client. Fail-closed on any error."""

from __future__ import annotations

from typing import Any

import httpx

from shared.kepler_common.correlation import propagate_headers


class PDPClient:
    def __init__(self, pdp_url: str):
        self.url = pdp_url.rstrip("/")

    async def decide(self, request: dict[str, Any]) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{self.url}/v1/decision", json=request, headers=propagate_headers()
                )
                resp.raise_for_status()
                return resp.json()
        except Exception as err:
            return {
                "decision": "deny",
                "reasons": ["pdp.unreachable"],
                "metadata": {"error": str(err)},
            }


class StubPDPClient:
    """Scope-only stub used in early wiring/integration tests (GATEWAY_STUB_PDP=true)."""

    async def decide(self, request: dict[str, Any]) -> dict[str, Any]:
        action = request["action"]
        token = request["context"]["token"]
        required = action["properties"]["required_scope"]
        scopes = token["scope"]
        if required in scopes:
            return {
                "decision": "permit",
                "reasons": ["stub.scope_match"],
                "obligations": [],
                "metadata": {"evaluator": "stub"},
            }
        return {
            "decision": "deny",
            "reasons": ["scope.insufficient"],
            "metadata": {"evaluator": "stub"},
        }

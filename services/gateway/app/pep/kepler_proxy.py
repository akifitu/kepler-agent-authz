"""Proxy allowed action calls to Kepler using the action catalog spec.

Responsibilities
----------------
* Render the path template (``/internal/schedule/{student_id}``) from the
  request's ``resource`` dict, keeping placeholder names in the agent ↔ gateway
  namespace (``student_id``, ``course_id``).
* For write actions, translate body field names into Kepler Twin's internal
  schema (``student_number``, ``crn``) using ``spec.kepler_body_mapping``.
* Attach the shared ``X-Service-Token`` header — Kepler Twin's ``/internal/*``
  endpoints reject anything that does not come from the Gateway.
* Propagate the correlation id so logs can be stitched across services.

The Gateway — not the agent — is the principal making these calls. That is
the whole point of the delegation-over-impersonation design: the resource
server only ever sees a trusted PEP, never the third-party agent.
"""

from __future__ import annotations

from typing import Any

import httpx

from shared.kepler_common.action_catalog import ActionSpec
from shared.kepler_common.correlation import propagate_headers


class KeplerProxy:
    def __init__(self, kepler_url: str, service_token: str):
        self.url = kepler_url.rstrip("/")
        self._service_token = service_token

    def _map_body(self, spec: ActionSpec, resource: dict[str, Any]) -> dict[str, Any]:
        """Translate agent-level resource keys into Kepler-internal keys."""
        if not spec.kepler_body_mapping:
            return dict(resource)
        mapped: dict[str, Any] = {}
        for src_key, value in resource.items():
            dst_key = spec.kepler_body_mapping.get(src_key, src_key)
            mapped[dst_key] = value
        return mapped

    async def call(
        self,
        spec: ActionSpec,
        resource: dict[str, Any],
        query: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any] | None]:
        try:
            path = spec.kepler_path.format(**resource)
        except KeyError as err:
            return 400, {"error": f"missing_resource_field:{err}"}

        url = self.url + path
        headers = propagate_headers()
        headers["X-Service-Token"] = self._service_token

        async with httpx.AsyncClient(timeout=10.0) as client:
            if spec.kepler_method == "GET":
                resp = await client.get(url, params=query or {}, headers=headers)
            elif spec.kepler_method == "POST":
                body = self._map_body(spec, resource)
                resp = await client.post(url, json=body, headers=headers)
            elif spec.kepler_method == "DELETE":
                resp = await client.delete(url, headers=headers)
            else:
                return 405, {"error": "method_not_supported"}

        try:
            body = resp.json()
        except Exception:
            body = None
        return resp.status_code, body

"""Small helpers shared by e2e tests."""

from __future__ import annotations

from dataclasses import dataclass

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from shared.kepler_common.dpop import sign_proof

DEFAULT_VIEWER = ("agent-schedule-viewer", "local-dev-viewer-secret")
DEFAULT_HELPER = ("agent-course-helper", "local-dev-helper-secret")


@dataclass(frozen=True)
class HighRiskTokenBundle:
    token: str
    dpop_private_key: Ed25519PrivateKey


async def ciba(
    auth_client: httpx.AsyncClient,
    *,
    client_id: str,
    client_secret: str,
    user_hint: str,
    scope: str,
    action: str | None = None,
    resource: dict | None = None,
    binding_message: str | None = None,
) -> str:
    body = {
        "client_id": client_id,
        "client_secret": client_secret,
        "user_hint": user_hint,
        "scope": scope,
    }
    if action:
        body["action"] = action
    if resource:
        body["resource"] = resource
    if binding_message:
        body["binding_message"] = binding_message
    resp = await auth_client.post("/v1/authz/ciba", json=body)
    resp.raise_for_status()
    return resp.json()["auth_req_id"]


async def mobile_approve(mobile_client: httpx.AsyncClient, auth_req_id: str) -> dict:
    resp = await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    resp.raise_for_status()
    return resp.json()


async def mobile_deny(mobile_client: httpx.AsyncClient, auth_req_id: str) -> dict:
    resp = await mobile_client.post(f"/approvals/{auth_req_id}/deny")
    resp.raise_for_status()
    return resp.json()


async def exchange(
    auth_client: httpx.AsyncClient,
    *,
    client_id: str,
    client_secret: str,
    auth_req_id: str,
    dpop_private_key: Ed25519PrivateKey | None = None,
) -> httpx.Response:
    headers = None
    if dpop_private_key is not None:
        base = str(auth_client.base_url).rstrip("/")
        headers = {
            "DPoP": sign_proof(
                dpop_private_key,
                htm="POST",
                htu=f"{base}/v1/authz/token",
            )
        }
    return await auth_client.post(
        "/v1/authz/token",
        json={
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_req_id": auth_req_id,
        },
        headers=headers,
    )


async def gateway_action(
    gateway_client: httpx.AsyncClient,
    *,
    token: str,
    action: str,
    resource: dict,
    query: dict | None = None,
    dpop_private_key: Ed25519PrivateKey | None = None,
) -> httpx.Response:
    body = {"resource": resource}
    if query:
        body["query"] = query
    headers = {"Authorization": f"Bearer {token}"}
    if dpop_private_key is not None:
        base = str(gateway_client.base_url).rstrip("/")
        headers["DPoP"] = sign_proof(
            dpop_private_key,
            htm="POST",
            htu=f"{base}/v1/actions/{action}",
            access_token=token,
        )
    return await gateway_client.post(
        f"/v1/actions/{action}",
        headers=headers,
        json=body,
    )


async def mint_low_risk_token(
    auth_client, mobile_client, *, user="user-alice", scope="schedule.read"
) -> str:
    cid, csec = DEFAULT_VIEWER
    arid = await ciba(
        auth_client, client_id=cid, client_secret=csec, user_hint=user, scope=scope
    )
    await mobile_approve(mobile_client, arid)
    resp = await exchange(auth_client, client_id=cid, client_secret=csec, auth_req_id=arid)
    resp.raise_for_status()
    return resp.json()["access_token"]


async def mint_high_risk_token(
    auth_client,
    mobile_client,
    *,
    user="user-alice",
    student="090220101",
    course="23604",
) -> HighRiskTokenBundle:
    cid, csec = DEFAULT_HELPER
    arid = await ciba(
        auth_client,
        client_id=cid,
        client_secret=csec,
        user_hint=user,
        scope="course.add",
        action="course.add",
        resource={"type": "enrollment", "student_id": student, "course_id": course},
        binding_message=f"enroll {student} into {course}",
    )
    await mobile_approve(mobile_client, arid)
    dpop_private_key = Ed25519PrivateKey.generate()
    resp = await exchange(
        auth_client,
        client_id=cid,
        client_secret=csec,
        auth_req_id=arid,
        dpop_private_key=dpop_private_key,
    )
    resp.raise_for_status()
    return HighRiskTokenBundle(
        token=resp.json()["access_token"],
        dpop_private_key=dpop_private_key,
    )

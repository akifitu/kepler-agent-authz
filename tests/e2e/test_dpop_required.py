from __future__ import annotations

import time

import pytest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from shared.kepler_common.dpop import sign_proof
from .helpers import gateway_action, mint_high_risk_token


@pytest.mark.asyncio
async def test_high_risk_gateway_requires_dpop(auth_client, mobile_client, gateway_client):
    bundle = await mint_high_risk_token(
        auth_client, mobile_client, student="090220101", course="23604"
    )

    missing = await gateway_action(
        gateway_client,
        token=bundle.token,
        action="course.add",
        resource={"student_id": "090220101", "course_id": "23604"},
    )
    assert missing.status_code == 401
    assert "dpop.required" in missing.text


@pytest.mark.asyncio
async def test_high_risk_gateway_rejects_wrong_jkt(auth_client, mobile_client, gateway_client):
    bundle = await mint_high_risk_token(
        auth_client, mobile_client, student="090220101", course="23604"
    )
    wrong_key = Ed25519PrivateKey.generate()
    wrong = await gateway_action(
        gateway_client,
        token=bundle.token,
        action="course.add",
        resource={"student_id": "090220101", "course_id": "23604"},
        dpop_private_key=wrong_key,
    )
    assert wrong.status_code == 401
    assert "dpop.bad_jkt" in wrong.text


@pytest.mark.asyncio
async def test_high_risk_gateway_rejects_replayed_dpop_proof(auth_client, mobile_client, gateway_client):
    bundle = await mint_high_risk_token(
        auth_client, mobile_client, student="090220101", course="23604"
    )
    proof = sign_proof(
        bundle.dpop_private_key,
        htm="POST",
        htu=f"{str(gateway_client.base_url).rstrip('/')}/v1/actions/course.add",
        access_token=bundle.token,
        iat=int(time.time()),
        jti="fixed-dpop-jti",
    )
    headers = {"Authorization": f"Bearer {bundle.token}", "DPoP": proof}

    first = await gateway_client.post(
        "/v1/actions/course.add",
        headers=headers,
        json={"resource": {"student_id": "090220101", "course_id": "23603"}},
    )
    assert first.status_code == 403
    assert "token.resource_mismatch:course_id" in first.text

    second = await gateway_client.post(
        "/v1/actions/course.add",
        headers=headers,
        json={"resource": {"student_id": "090220101", "course_id": "23603"}},
    )
    assert second.status_code == 401
    assert "dpop.replay" in second.text

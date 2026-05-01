"""HTTP tests for the Auth Server mobile surface.

These tests cover the real mobile session path (`/v1/mobile/*`) and keep the
legacy simulator compatibility path (`/v1/approvals/{id}/decision` without
Authorization) under regression coverage.
"""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


pytestmark = pytest.mark.asyncio


VIEWER = {
    "client_id": "agent-schedule-viewer",
    "client_secret": "local-dev-viewer-secret",
}
HELPER = {
    "client_id": "agent-course-helper",
    "client_secret": "local-dev-helper-secret",
}
_GW_TOKEN = {"X-Service-Token": "test-gw-svc-token"}


def _auth_headers(session_token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {session_token}",
        "X-App-Client-Id": "kepler-mobile-approver",
    }


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _sign(private_key: Ed25519PrivateKey, *, device_id: str, auth_req_id: str, decision: str, ts: str) -> str:
    message = json.dumps(
        {"auth_req_id": auth_req_id, "decision": decision, "device_id": device_id, "ts": ts},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return _b64u(private_key.sign(message))


async def _initiate(auth_client, *, user_hint: str = "user-alice", high_risk: bool = False) -> str:
    payload = {
        **(HELPER if high_risk else VIEWER),
        "user_hint": user_hint,
        "scope": "course.add" if high_risk else "schedule.read",
        "action": "course.add" if high_risk else "schedule.read",
        "resource": {"type": "enrollment", "student_id": "090220101", "course_id": "23603"}
        if high_risk
        else {"type": "schedule", "student_id": "090220101"},
    }
    ciba = await auth_client.post("/v1/authz/ciba", json=payload)
    assert ciba.status_code == 200, ciba.text
    return ciba.json()["auth_req_id"]


async def _login(auth_client, username: str = "090220101", password: str = "local-alice-password") -> dict:
    resp = await auth_client.post(
        "/v1/mobile/login",
        json={"username": username, "password": password},
        headers={"X-App-Client-Id": "kepler-mobile-approver"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def _register_device(auth_client, *, session_token: str, user_id: str, device_id: str) -> tuple[Ed25519PrivateKey, str]:
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    resp = await auth_client.post(
        "/v1/mobile/register-device",
        json={
            "device_id": device_id,
            "public_key_ed25519": base64.b64encode(public_key).decode("ascii"),
            "user_id": user_id,
            "enrolled_at": datetime.now(UTC).isoformat(),
            "platform": "android",
            "model": "pixel-test",
            "app_client_id": "kepler-mobile-approver",
        },
        headers=_auth_headers(session_token),
    )
    assert resp.status_code == 200, resp.text
    return private_key, resp.json()["device_id"]


async def _set_session_state(*, user_id: str, expires_at: datetime | None = None, revoke: bool = False) -> None:
    from services.auth_server.app.db.session import session_factory
    from services.auth_server.app.domain.models import MobileSession

    async with session_factory()() as session:
        res = await session.execute(
            select(MobileSession).where(MobileSession.user_id == user_id).order_by(MobileSession.issued_at.desc())
        )
        record = res.scalar_one()
        if expires_at is not None:
            record.expires_at = expires_at
        if revoke:
            record.revoked_at = datetime.now(UTC)
        await session.commit()


async def _set_approval_expired(auth_req_id: str) -> None:
    from services.auth_server.app.db.session import session_factory
    from services.auth_server.app.domain.models import ApprovalRequest

    async with session_factory()() as session:
        ar = await session.get(ApprovalRequest, auth_req_id)
        assert ar is not None
        ar.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await session.commit()


async def _set_device_status(device_id: str, status: str) -> None:
    from services.auth_server.app.db.session import session_factory
    from services.auth_server.app.domain.models import Device

    async with session_factory()() as session:
        device = await session.get(Device, device_id)
        assert device is not None
        device.status = status
        await session.commit()


from sqlalchemy import select


async def test_mobile_login_happy_path(auth_client):
    payload = await _login(auth_client)
    assert payload["user_id"] == "user-alice"
    assert payload["username"] == "090220101"
    assert payload["display_name"] == "Demo Alice"
    assert payload["session_token"]


async def test_mobile_login_invalid_credentials(auth_client):
    resp = await auth_client.post(
        "/v1/mobile/login",
        json={"username": "090220101", "password": "wrong-pass"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "mobile_invalid_credentials"


async def test_mobile_login_rate_limited_after_repeated_failures(auth_client):
    last = None
    for _ in range(5):
        last = await auth_client.post(
            "/v1/mobile/login",
            json={"username": "090220102", "password": "wrong-pass"},
        )
        assert last.status_code == 401
    limited = await auth_client.post(
        "/v1/mobile/login",
        json={"username": "090220102", "password": "wrong-pass"},
    )
    assert limited.status_code == 429
    assert limited.json()["detail"] == "rate_limited"
    assert limited.headers.get("Retry-After")


async def test_mobile_logout_invalidates_session(auth_client):
    session = await _login(auth_client)
    logout = await auth_client.post("/v1/mobile/logout", headers=_auth_headers(session["session_token"]))
    assert logout.status_code == 200

    inbox = await auth_client.get("/v1/mobile/inbox", headers=_auth_headers(session["session_token"]))
    assert inbox.status_code == 401
    assert inbox.json()["detail"] == "mobile_session_revoked"


async def test_mobile_inbox_contains_fresh_request(auth_client):
    auth_req_id = await _initiate(auth_client)
    session = await _login(auth_client)

    resp = await auth_client.get("/v1/mobile/inbox", headers=_auth_headers(session["session_token"]))
    assert resp.status_code == 200
    items = resp.json()["items"]
    item = next(it for it in items if it["auth_req_id"] == auth_req_id)
    assert item["agent_display_name"] == "Schedule Viewer Demo Agent"
    assert item["system_display_name"] == "Kepler Ogrenci Bilgi Sistemi"
    assert item["requested_scopes"] == ["schedule.read"]


async def test_legacy_pending_endpoint_requires_service_token(auth_client):
    await _initiate(auth_client)

    denied = await auth_client.get("/v1/approvals/pending", params={"user_id": "user-alice"})
    assert denied.status_code == 401
    assert denied.json()["detail"] == "service_token_invalid"

    ok = await auth_client.get(
        "/v1/approvals/pending",
        params={"user_id": "user-alice"},
        headers=_GW_TOKEN,
    )
    assert ok.status_code == 200
    assert len(ok.json()["items"]) >= 1


async def test_get_approval_detail_requires_owner_session(auth_client):
    auth_req_id = await _initiate(auth_client)
    alice = await _login(auth_client, username="090220101", password="local-alice-password")
    bob = await _login(auth_client, username="090220102", password="local-bob-password")

    ok = await auth_client.get(
        f"/v1/approvals/{auth_req_id}",
        headers=_auth_headers(alice["session_token"]),
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "pending"

    missing = await auth_client.get(
        f"/v1/approvals/{auth_req_id}",
        headers=_auth_headers(bob["session_token"]),
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "approval_not_found"


async def test_expired_session_rejected(auth_client):
    session = await _login(auth_client)
    await _set_session_state(user_id="user-alice", expires_at=datetime.now(UTC) - timedelta(seconds=1))

    resp = await auth_client.get("/v1/mobile/inbox", headers=_auth_headers(session["session_token"]))
    assert resp.status_code == 401
    assert resp.json()["detail"] == "mobile_session_expired"


async def test_revoked_session_rejected(auth_client):
    session = await _login(auth_client)
    await _set_session_state(user_id="user-alice", revoke=True)

    resp = await auth_client.get("/v1/mobile/inbox", headers=_auth_headers(session["session_token"]))
    assert resp.status_code == 401
    assert resp.json()["detail"] == "mobile_session_revoked"


async def test_decision_invalid_verb(auth_client):
    auth_req_id = await _initiate(auth_client)
    session = await _login(auth_client)
    private_key, device_id = await _register_device(
        auth_client,
        session_token=session["session_token"],
        user_id=session["user_id"],
        device_id="device-mobile-invalid-verb",
    )
    del private_key
    resp = await auth_client.post(
        f"/v1/approvals/{auth_req_id}/decision",
        json={
            "device_id": device_id,
            "decision": "maybe",
            "ts": datetime.now(UTC).isoformat(),
            "signature": "xxxx",
        },
        headers=_auth_headers(session["session_token"]),
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "invalid_decision"


async def test_decision_bad_signature(auth_client):
    auth_req_id = await _initiate(auth_client)
    session = await _login(auth_client)
    _, device_id = await _register_device(
        auth_client,
        session_token=session["session_token"],
        user_id=session["user_id"],
        device_id="device-mobile-bad-signature",
    )
    resp = await auth_client.post(
        f"/v1/approvals/{auth_req_id}/decision",
        json={
            "device_id": device_id,
            "decision": "approve",
            "ts": datetime.now(UTC).isoformat(),
            "signature": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        },
        headers=_auth_headers(session["session_token"]),
    )
    assert resp.status_code == 400
    assert resp.json()["detail"] == "bad_signature"


async def test_decision_wrong_device_rejected(auth_client):
    auth_req_id = await _initiate(auth_client)
    session = await _login(auth_client)
    _, device_id = await _register_device(
        auth_client,
        session_token=session["session_token"],
        user_id=session["user_id"],
        device_id="device-mobile-owner-a",
    )
    bob = await _login(auth_client, username="090220102", password="local-bob-password")
    other_key, other_device_id = await _register_device(
        auth_client,
        session_token=bob["session_token"],
        user_id=bob["user_id"],
        device_id="device-mobile-owner-b",
    )
    ts = datetime.now(UTC).isoformat()
    signature = _sign(other_key, device_id=other_device_id, auth_req_id=auth_req_id, decision="approve", ts=ts)

    resp = await auth_client.post(
        f"/v1/approvals/{auth_req_id}/decision",
        json={
            "device_id": other_device_id,
            "decision": "approve",
            "ts": ts,
            "signature": signature,
        },
        headers=_auth_headers(session["session_token"]),
    )
    assert resp.status_code == 403
    assert resp.json()["detail"] == "device_not_bound_to_user"
    assert device_id == "device-mobile-owner-a"


async def test_decision_revoked_device_rejected(auth_client):
    auth_req_id = await _initiate(auth_client)
    session = await _login(auth_client)
    private_key, device_id = await _register_device(
        auth_client,
        session_token=session["session_token"],
        user_id=session["user_id"],
        device_id="device-mobile-revoked",
    )
    await _set_device_status(device_id, "revoked")
    ts = datetime.now(UTC).isoformat()
    signature = _sign(private_key, device_id=device_id, auth_req_id=auth_req_id, decision="approve", ts=ts)

    resp = await auth_client.post(
        f"/v1/approvals/{auth_req_id}/decision",
        json={
            "device_id": device_id,
            "decision": "approve",
            "ts": ts,
            "signature": signature,
        },
        headers=_auth_headers(session["session_token"]),
    )
    assert resp.status_code == 403
    assert resp.json()["detail"] == "device_inactive"


async def test_expired_approval_rejected(auth_client):
    auth_req_id = await _initiate(auth_client)
    session = await _login(auth_client)
    private_key, device_id = await _register_device(
        auth_client,
        session_token=session["session_token"],
        user_id=session["user_id"],
        device_id="device-mobile-expired-approval",
    )
    await _set_approval_expired(auth_req_id)
    ts = datetime.now(UTC).isoformat()
    signature = _sign(private_key, device_id=device_id, auth_req_id=auth_req_id, decision="approve", ts=ts)

    resp = await auth_client.post(
        f"/v1/approvals/{auth_req_id}/decision",
        json={
            "device_id": device_id,
            "decision": "approve",
            "ts": ts,
            "signature": signature,
        },
        headers=_auth_headers(session["session_token"]),
    )
    assert resp.status_code == 410
    assert resp.json()["detail"] == "expired_token"


async def test_decision_on_already_approved_is_conflict(auth_client, mobile_client):
    auth_req_id = await _initiate(auth_client)
    await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    session = await _login(auth_client)
    private_key, device_id = await _register_device(
        auth_client,
        session_token=session["session_token"],
        user_id=session["user_id"],
        device_id="device-mobile-already-decided",
    )
    ts = datetime.now(UTC).isoformat()
    signature = _sign(private_key, device_id=device_id, auth_req_id=auth_req_id, decision="deny", ts=ts)

    resp = await auth_client.post(
        f"/v1/approvals/{auth_req_id}/decision",
        json={
            "device_id": device_id,
            "decision": "deny",
            "ts": ts,
            "signature": signature,
        },
        headers=_auth_headers(session["session_token"]),
    )
    assert resp.status_code == 409
    assert resp.json()["detail"].startswith("approval_not_pending:")


async def test_real_mobile_device_rejects_sessionless_decision(auth_client):
    auth_req_id = await _initiate(auth_client)
    session = await _login(auth_client)
    private_key, device_id = await _register_device(
        auth_client,
        session_token=session["session_token"],
        user_id=session["user_id"],
        device_id="device-mobile-session-required",
    )
    ts = datetime.now(UTC).isoformat()
    signature = _sign(private_key, device_id=device_id, auth_req_id=auth_req_id, decision="approve", ts=ts)

    resp = await auth_client.post(
        f"/v1/approvals/{auth_req_id}/decision",
        json={
            "device_id": device_id,
            "decision": "approve",
            "ts": ts,
            "signature": signature,
        },
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "mobile_session_invalid"


async def test_mobile_simulator_compatibility_path_still_works(auth_client, mobile_client):
    auth_req_id = await _initiate(auth_client)
    resp = await mobile_client.post(f"/approvals/{auth_req_id}/approve")
    assert resp.status_code == 200
    assert resp.json()["decision"] == "approve"

    detail = await auth_client.post(
        "/v1/authz/token",
        json={
            "client_id": VIEWER["client_id"],
            "client_secret": VIEWER["client_secret"],
            "auth_req_id": auth_req_id,
        },
    )
    assert detail.status_code == 200, detail.text

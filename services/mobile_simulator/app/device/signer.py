from __future__ import annotations

import base64
import json

from .keypair import DeviceKeypair


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def sign_decision(
    keypair: DeviceKeypair,
    *,
    device_id: str,
    auth_req_id: str,
    decision: str,
    ts: str,
) -> str:
    message = json.dumps(
        {"auth_req_id": auth_req_id, "decision": decision, "device_id": device_id, "ts": ts},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    sig = keypair.private().sign(message)
    return _b64u(sig)

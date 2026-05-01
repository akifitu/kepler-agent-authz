"""Verify device-bound Ed25519 signature on mobile approval decisions.

Canonicalization: {auth_req_id, decision, device_id, ts} sorted-keys JSON
without whitespace. Signature is base64url(Ed25519(message)).
"""

from __future__ import annotations

import base64
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def _b64u_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def canonicalize(device_id: str, auth_req_id: str, decision: str, ts: str) -> bytes:
    return json.dumps(
        {"auth_req_id": auth_req_id, "decision": decision, "device_id": device_id, "ts": ts},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def verify(
    *,
    public_key_pem: str,
    device_id: str,
    auth_req_id: str,
    decision: str,
    ts: str,
    signature_b64u: str,
) -> bool:
    try:
        pub = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
        if not isinstance(pub, Ed25519PublicKey):
            return False
        message = canonicalize(device_id, auth_req_id, decision, ts)
        pub.verify(_b64u_decode(signature_b64u), message)
        return True
    except (InvalidSignature, ValueError):
        return False

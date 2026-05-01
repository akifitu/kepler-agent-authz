from __future__ import annotations

import base64
import hashlib
import json
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from authlib.jose import JsonWebToken
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives import serialization


_JWT = JsonWebToken(algorithms=["EdDSA"])


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def _json_segment(segment: str) -> dict[str, Any]:
    return json.loads(_b64u_decode(segment).decode("utf-8"))


def public_jwk_from_private_key(private_key: Ed25519PrivateKey) -> dict[str, str]:
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return {"kty": "OKP", "crv": "Ed25519", "x": _b64u(raw)}


def jwk_thumbprint(jwk: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"crv": jwk["crv"], "kty": jwk["kty"], "x": jwk["x"]},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return _b64u(hashlib.sha256(canonical).digest())


def access_token_hash(token: str) -> str:
    return _b64u(hashlib.sha256(token.encode("utf-8")).digest())


def sign_proof(
    private_key: Ed25519PrivateKey,
    *,
    htm: str,
    htu: str,
    access_token: str | None = None,
    iat: int | None = None,
    jti: str | None = None,
) -> str:
    header = {
        "alg": "EdDSA",
        "typ": "dpop+jwt",
        "jwk": public_jwk_from_private_key(private_key),
    }
    payload: dict[str, Any] = {
        "htm": htm.upper(),
        "htu": _normalize_uri(htu),
        "iat": iat or int(time.time()),
        "jti": jti or str(uuid.uuid4()),
    }
    if access_token is not None:
        payload["ath"] = access_token_hash(access_token)
    token = _JWT.encode(
        header,
        payload,
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ),
    )
    return token.decode("ascii") if isinstance(token, bytes) else token


@dataclass(slots=True)
class ProofResult:
    jkt: str
    jti: str
    claims: dict[str, Any]


class DPoPValidationError(Exception):
    def __init__(self, reason_code: str):
        super().__init__(reason_code)
        self.reason_code = reason_code


class ReplayStore:
    def __init__(self, ttl_seconds: int = 120):
        self._ttl = ttl_seconds
        self._seen: dict[str, float] = {}

    def mark_and_check_replay(self, jti: str) -> bool:
        now = time.time()
        stale = [key for key, ts in self._seen.items() if ts <= now - self._ttl]
        for key in stale:
            self._seen.pop(key, None)
        seen = jti in self._seen
        self._seen[jti] = now
        return seen


def _normalize_uri(uri: str) -> str:
    parts = urlsplit(uri)
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    port = parts.port
    if (scheme == "http" and port in (80, None)) or (scheme == "https" and port in (443, None)):
        netloc = host
    elif port is None:
        netloc = host
    else:
        netloc = f"{host}:{port}"
    path = parts.path or "/"
    return urlunsplit((scheme, netloc, path.rstrip("/") or "/", parts.query, ""))


def verify_proof(
    proof: str,
    *,
    htm: str,
    htu: str,
    max_age_seconds: int,
    replay_store: ReplayStore,
    access_token: str | None = None,
) -> ProofResult:
    try:
        head_b64, payload_b64, sig_b64 = proof.split(".")
    except ValueError as err:
        raise DPoPValidationError("dpop.malformed") from err

    header = _json_segment(head_b64)
    claims = _json_segment(payload_b64)

    if header.get("typ") != "dpop+jwt":
        raise DPoPValidationError("dpop.bad_typ")
    if header.get("alg") != "EdDSA":
        raise DPoPValidationError("dpop.bad_alg")

    jwk = header.get("jwk")
    if not isinstance(jwk, dict):
        raise DPoPValidationError("dpop.missing_jwk")
    if jwk.get("kty") != "OKP" or jwk.get("crv") != "Ed25519" or not jwk.get("x"):
        raise DPoPValidationError("dpop.bad_jwk")

    try:
        pub = Ed25519PublicKey.from_public_bytes(_b64u_decode(jwk["x"]))
        pub.verify(_b64u_decode(sig_b64), f"{head_b64}.{payload_b64}".encode("ascii"))
    except (ValueError, InvalidSignature) as err:
        raise DPoPValidationError("dpop.invalid_signature") from err

    if claims.get("htm") != htm.upper():
        raise DPoPValidationError("dpop.bad_htm")
    if _normalize_uri(claims.get("htu", "")) != _normalize_uri(htu):
        raise DPoPValidationError("dpop.bad_htu")

    try:
        issued_at = int(claims.get("iat"))
    except (TypeError, ValueError) as err:
        raise DPoPValidationError("dpop.bad_iat") from err
    now = int(time.time())
    if issued_at > now + 5 or issued_at < now - max_age_seconds:
        raise DPoPValidationError("dpop.bad_iat")

    jti = claims.get("jti")
    if not isinstance(jti, str) or not jti:
        raise DPoPValidationError("dpop.missing_jti")
    if replay_store.mark_and_check_replay(jti):
        raise DPoPValidationError("dpop.replay")

    if access_token is not None:
        if claims.get("ath") != access_token_hash(access_token):
            raise DPoPValidationError("dpop.bad_ath")

    return ProofResult(jkt=jwk_thumbprint(jwk), jti=jti, claims=claims)

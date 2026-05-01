"""Ed25519 private/public key management + JWKS publication.

Generates a keypair on first run, writes PKCS8 PEM to disk, publishes the
public half as a JWK (OKP, crv=Ed25519, alg=EdDSA).
"""

from __future__ import annotations

import base64
import os
import stat
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


class KeyManager:
    def __init__(self, key_path: str | Path, kid: str):
        self.key_path = Path(key_path)
        self.kid = kid
        self._private: Ed25519PrivateKey | None = None
        self._load_or_create()

    def _load_or_create(self) -> None:
        if self.key_path.exists():
            self._enforce_permissions()
            pem = self.key_path.read_bytes()
            loaded = serialization.load_pem_private_key(pem, password=None)
            assert isinstance(loaded, Ed25519PrivateKey)
            self._private = loaded
            return
        self._private = Ed25519PrivateKey.generate()
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        pem = self._private.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        self.key_path.write_bytes(pem)
        self._enforce_permissions()

    def _enforce_permissions(self) -> None:
        if os.name != "posix" or not self.key_path.exists():
            return
        current_mode = stat.S_IMODE(self.key_path.stat().st_mode)
        desired = 0o400
        if current_mode != desired:
            os.chmod(self.key_path, desired)

    def private_pem(self) -> bytes:
        assert self._private is not None
        return self._private.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )

    def public_pem(self) -> bytes:
        assert self._private is not None
        return self._private.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    def public_raw(self) -> bytes:
        assert self._private is not None
        return self._private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )

    def jwk(self) -> dict:
        # RFC 8037 OKP JWK: {kty:"OKP", crv:"Ed25519", x:base64url(public_raw)}
        return {
            "kty": "OKP",
            "crv": "Ed25519",
            "x": _b64u(self.public_raw()),
            "kid": self.kid,
            "alg": "EdDSA",
            "use": "sig",
        }

    def jwks(self) -> dict:
        return {"keys": [self.jwk()]}

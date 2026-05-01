from __future__ import annotations

from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


class DeviceKeypair:
    def __init__(self, key_path: str | Path):
        self.key_path = Path(key_path)
        self._private: Ed25519PrivateKey | None = None
        self._load_or_create()

    def _load_or_create(self) -> None:
        if self.key_path.exists():
            pem = self.key_path.read_bytes()
            loaded = serialization.load_pem_private_key(pem, password=None)
            assert isinstance(loaded, Ed25519PrivateKey)
            self._private = loaded
            return
        self._private = Ed25519PrivateKey.generate()
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        self.key_path.write_bytes(
            self._private.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )

    def public_pem(self) -> str:
        assert self._private is not None
        return self._private.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")

    def private(self) -> Ed25519PrivateKey:
        assert self._private is not None
        return self._private

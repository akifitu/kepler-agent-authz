from __future__ import annotations

import argparse
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from shared.kepler_common.dpop import sign_proof


def load_or_create_private_key(path: Path) -> Ed25519PrivateKey:
    if path.exists():
        key = serialization.load_pem_private_key(path.read_bytes(), password=None)
        assert isinstance(key, Ed25519PrivateKey)
        return key
    path.parent.mkdir(parents=True, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    return key


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a DPoP proof JWT")
    parser.add_argument("--method", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--key-path", required=True)
    parser.add_argument("--access-token")
    args = parser.parse_args()

    key = load_or_create_private_key(Path(args.key_path))
    print(
        sign_proof(
            key,
            htm=args.method,
            htu=args.url,
            access_token=args.access_token,
        )
    )


if __name__ == "__main__":
    main()

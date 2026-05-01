from __future__ import annotations

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from shared.kepler_common.dpop import sign_proof


def new_private_key() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


def token_exchange_headers(base_url: str, private_key: Ed25519PrivateKey) -> dict[str, str]:
    base = base_url.rstrip("/")
    return {
        "DPoP": sign_proof(
            private_key,
            htm="POST",
            htu=f"{base}/v1/authz/token",
        )
    }


def gateway_action_headers(
    base_url: str,
    action: str,
    token: str,
    private_key: Ed25519PrivateKey,
) -> dict[str, str]:
    base = base_url.rstrip("/")
    return {
        "Authorization": f"Bearer {token}",
        "DPoP": sign_proof(
            private_key,
            htm="POST",
            htu=f"{base}/v1/actions/{action}",
            access_token=token,
        ),
    }

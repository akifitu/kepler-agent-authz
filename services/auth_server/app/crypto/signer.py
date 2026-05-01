"""Low-level JWT sign/verify wrapper on top of authlib.jose.

We wrap authlib so the rest of the codebase stays independent of whichever
JOSE library we pick. The Gateway and PDP also import :func:`decode_and_verify`
to validate tokens against the JWKS fetched from Auth Server.
"""

from __future__ import annotations

from typing import Any

from authlib.jose import JsonWebToken


_JWT = JsonWebToken(algorithms=["EdDSA"])


def encode(payload: dict[str, Any], kid: str, private_pem: bytes) -> str:
    header = {"alg": "EdDSA", "typ": "JWT", "kid": kid}
    token = _JWT.encode(header, payload, private_pem)
    if isinstance(token, bytes):
        token = token.decode("ascii")
    return token


def decode_and_verify(token: str, jwks: dict[str, Any]) -> dict[str, Any]:
    """Decode, verify signature using JWKS, return claims.

    Does NOT validate standard claims (exp/nbf/aud/iss). Callers should use
    :func:`authlib.jose.JWTClaims.validate` or equivalent.
    """
    claims = _JWT.decode(token, jwks)
    return dict(claims)


def decode_header(token: str) -> dict[str, Any]:
    import base64
    import json

    head_b64 = token.split(".", 1)[0]
    pad = "=" * (-len(head_b64) % 4)
    data = base64.urlsafe_b64decode(head_b64 + pad)
    return json.loads(data.decode("utf-8"))

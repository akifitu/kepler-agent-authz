from __future__ import annotations

from fastapi import APIRouter

from ..config import settings
from ..runtime import keys

router = APIRouter(tags=["discovery"])


@router.get("/.well-known/jwks.json")
async def jwks() -> dict:
    return keys.jwks()


@router.get("/.well-known/openid-configuration")
async def openid_configuration() -> dict:
    base = settings.jwt_issuer
    return {
        "issuer": base,
        "jwks_uri": f"{base}/.well-known/jwks.json",
        "backchannel_authentication_endpoint": f"{base}/v1/authz/ciba",
        "token_endpoint": f"{base}/v1/authz/token",
        "introspection_endpoint": f"{base}/v1/introspect",
        "revocation_endpoint": f"{base}/v1/revoke",
        "grant_types_supported": [
            "urn:openid:params:grant-type:ciba",
        ],
        "id_token_signing_alg_values_supported": ["EdDSA"],
        "subject_types_supported": ["public"],
        "backchannel_token_delivery_modes_supported": ["poll"],
    }

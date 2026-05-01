from __future__ import annotations

from fastapi import APIRouter

from ..runtime import catalog

router = APIRouter(prefix="/v1", tags=["catalog"])


@router.get("/actions")
async def list_actions():
    return {
        "version": catalog.version,
        "items": [
            {
                "name": spec.name,
                "description": spec.description,
                "required_scope": spec.required_scope,
                "risk_tier": spec.risk_tier,
                "requires_action_binding": spec.requires_action_binding,
                "min_trust_tier": spec.min_trust_tier,
            }
            for spec in catalog.actions.values()
        ],
    }

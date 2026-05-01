from __future__ import annotations

from fastapi import APIRouter

from ..inbox import inbox

router = APIRouter(tags=["inbox"])


@router.get("/inbox")
async def list_inbox():
    return {"items": inbox.all()}

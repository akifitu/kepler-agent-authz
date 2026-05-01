"""In-memory inbox of pending approvals pushed by Auth Server."""

from __future__ import annotations

from threading import Lock
from typing import Any


class Inbox:
    def __init__(self) -> None:
        self._lock = Lock()
        self._items: dict[str, dict[str, Any]] = {}

    def put(self, push_payload: dict[str, Any]) -> None:
        auth_req_id = push_payload.get("auth_req_id")
        if not auth_req_id:
            return
        with self._lock:
            self._items[auth_req_id] = push_payload

    def get(self, auth_req_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._items.get(auth_req_id)

    def all(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._items.values())

    def pop(self, auth_req_id: str) -> None:
        with self._lock:
            self._items.pop(auth_req_id, None)


inbox = Inbox()

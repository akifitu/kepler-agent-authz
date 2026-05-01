"""In-memory idempotency store for high-risk writes.

Why this exists:

High-risk actions (``course.add`` / ``course.drop``) are now single-use at
both the approval level (Auth Server stamps ``consumed_at`` and refuses a
second ``/v1/authz/token`` for the same approval) *and* the consent level
(consent ``max_uses=1``). That already makes re-execution impossible.

But an agent that times out waiting for the Gateway's response may retry,
and without idempotency the user would see:

    1st request → succeeds at Kepler Twin (enrolled)
    2nd request → arrives with same token
                  → consent exhausted → 401
                  → agent reports failure even though the action happened

Idempotency fixes this by caching the result of a request keyed on
``Idempotency-Key`` (a client-supplied header). The second retry receives
the first response verbatim.

Scope: per-process, per-agent. For this PoC we do NOT persist across
restarts; that is acceptable because tokens are short-lived. Production
would swap this for a Redis/Memcached backend.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class _Entry:
    status_code: int
    body: Any
    fingerprint: str
    expires_at: float


class IdempotencyConflict(Exception):
    """Raised when the same key is reused with a different request body.

    This protects against a malicious or buggy agent reusing a key for a
    semantically different operation.
    """


class IdempotencyStore:
    def __init__(self, *, ttl_seconds: int) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._entries: dict[str, _Entry] = {}

    def _gc(self) -> None:
        now = time.time()
        stale = [k for k, e in self._entries.items() if e.expires_at <= now]
        for k in stale:
            self._entries.pop(k, None)

    @staticmethod
    def _key(*, agent_id: str, key: str) -> str:
        return f"{agent_id}::{key}"

    def lookup(
        self,
        *,
        agent_id: str,
        key: str,
        fingerprint: str,
    ) -> tuple[int, Any] | None:
        """Return the cached response if any, else None.

        Raises IdempotencyConflict if the key is reused with a mismatched
        request fingerprint.
        """
        if not key:
            return None
        full = self._key(agent_id=agent_id, key=key)
        with self._lock:
            self._gc()
            entry = self._entries.get(full)
            if entry is None:
                return None
            if entry.fingerprint != fingerprint:
                raise IdempotencyConflict(
                    "idempotency_fingerprint_mismatch"
                )
            return entry.status_code, entry.body

    def store(
        self,
        *,
        agent_id: str,
        key: str,
        fingerprint: str,
        status_code: int,
        body: Any,
    ) -> None:
        if not key:
            return
        full = self._key(agent_id=agent_id, key=key)
        with self._lock:
            self._entries[full] = _Entry(
                status_code=status_code,
                body=body,
                fingerprint=fingerprint,
                expires_at=time.time() + self._ttl,
            )

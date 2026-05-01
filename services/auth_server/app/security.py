"""Security primitives used across the Auth Server.

Currently this exposes bcrypt-backed hashing for client/agent secrets. A
dedicated module keeps the cost factor and algorithm choice in a single place
(previously three copies of ``hashlib.sha256`` were scattered across the code
base, which is not defensible for a delegated-authz thesis PoC).

Design notes
------------

* **bcrypt** is chosen because it is salted, slow by design, and already a
  dependency of the Kepler Twin stack, which means no additional runtime
  moving parts.
* ``hash_client_secret`` returns ``str`` (UTF-8 PHC-style hash) so it can be
  stored directly in the ``Agent.client_secret_hash`` column.
* ``verify_client_secret`` is constant-time by virtue of bcrypt and is
  tolerant of legacy SHA-256 hashes that may still sit in a dev database
  created before this migration (see ``_is_legacy_sha256``). This tolerance
  is opt-in via ``KEPLER_AUTH_LEGACY_HASH_OK`` and is meant purely for
  local developer convenience; production seeds always write bcrypt.
"""

from __future__ import annotations

import hmac
import hashlib
import os
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt

_BCRYPT_COST = 12
"""bcrypt work factor. Balances thesis-PoC CI speed with 2024-era security
guidance (≥10 for interactive logins; 12 is a defensible middle ground
without making the unit-test suite sluggish)."""

_LEGACY_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


def hash_client_secret(secret: str) -> str:
    """Hash a client secret with bcrypt at the configured cost factor."""
    if not isinstance(secret, str) or not secret:
        raise ValueError("client secret must be a non-empty string")
    if len(secret.encode("utf-8")) > 72:
        # bcrypt silently truncates at 72 bytes. Rather than produce a
        # surprising hash of a prefix, we reject it up front. Callers
        # (admin registration + seed) generate secrets well below this.
        raise ValueError("client secret exceeds bcrypt's 72-byte limit")
    hashed = bcrypt.hashpw(secret.encode("utf-8"), bcrypt.gensalt(rounds=_BCRYPT_COST))
    return hashed.decode("utf-8")


def _is_legacy_sha256(stored: str) -> bool:
    return bool(_LEGACY_SHA256_RE.match(stored))


def _legacy_sha256_match(secret: str, stored: str) -> bool:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest() == stored


def verify_client_secret(secret: str, stored_hash: str) -> bool:
    """Constant-time verify of a presented secret against a stored hash.

    Returns ``False`` on any malformed input so callers never have to
    try/except. If ``stored_hash`` is a legacy sha256 hex digest and the
    ``KEPLER_AUTH_LEGACY_HASH_OK=1`` env flag is set, the comparison is done
    with ``hashlib.sha256`` so developers are not locked out after pulling
    the bcrypt migration; production seeds always produce bcrypt.
    """
    if not secret or not stored_hash:
        return False
    if _is_legacy_sha256(stored_hash):
        if os.environ.get("KEPLER_AUTH_LEGACY_HASH_OK") == "1":
            return _legacy_sha256_match(secret, stored_hash)
        return False
    try:
        return bcrypt.checkpw(secret.encode("utf-8"), stored_hash.encode("utf-8"))
    except ValueError:
        return False


def hash_user_password(password: str) -> str:
    """Hash an end-user password with bcrypt.

    The demo credentials are intentionally shared with Kepler Twin, so we keep
    the same bcrypt-based verifier here as well.
    """
    return hash_client_secret(password)


def verify_user_password(password: str, stored_hash: str | None) -> bool:
    if stored_hash is None:
        return False
    return verify_client_secret(password, stored_hash)


def new_mobile_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_mobile_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_mobile_session_token(token: str, stored_hash: str) -> bool:
    if not token or not stored_hash:
        return False
    candidate = hash_mobile_session_token(token)
    return hmac.compare_digest(candidate, stored_hash)


def new_mobile_session_id() -> str:
    return f"ms-{uuid.uuid4()}"


def mobile_session_expiry(ttl_seconds: int) -> datetime:
    return datetime.now(UTC) + timedelta(seconds=ttl_seconds)

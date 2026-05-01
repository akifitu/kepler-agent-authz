"""Ensures the seed path writes bcrypt hashes (never legacy sha256), and
that authentication still succeeds against that stored hash when the
legacy-sha256 backdoor env flag is *not* set.

This is the thesis freeze guarantee: a demo or production deployment
that never touches ``KEPLER_AUTH_LEGACY_HASH_OK`` still has a working
CIBA flow, and at no point does an sha256 hex digest sit in the Agent
table.
"""

from __future__ import annotations

import hashlib
import re

import pytest
from sqlalchemy import select

from services.auth_server.app.domain.models import Agent
from services.auth_server.app.security import verify_client_secret


pytestmark = pytest.mark.asyncio


_SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")


async def _collect_agents(session):
    res = await session.execute(select(Agent))
    return list(res.scalars().all())


async def test_seeded_agents_have_bcrypt_hashes_not_sha256(auth_session):
    """The harness seed file ships two agents; simulate the seed and
    verify neither row carries a sha256 hex."""
    from services.auth_server.app.db.seed import seed_if_empty

    # Build a tiny seed inline so the test is independent of the file on
    # disk (which could change).
    import tempfile
    from pathlib import Path

    import yaml

    seed = {
        "users": [{"user_id": "user-x", "email": "x@uni.edu", "status": "active"}],
        "agents": [
            {
                "client_id": "agent-x",
                "client_secret": "topsecret-demo-viewer",
                "client_name": "X",
                "allowed_scopes": ["schedule.read"],
                "risk_tier_cap": "low",
                "trust_tier": "tier1",
                "is_active": True,
            }
        ],
    }
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as fh:
        yaml.safe_dump(seed, fh)
        seed_path = Path(fh.name)

    await seed_if_empty(auth_session, seed_path)

    agents = await _collect_agents(auth_session)
    assert len(agents) == 1
    stored = agents[0].client_secret_hash
    assert not _SHA256_HEX.match(stored), (
        f"seed must never write sha256 hex digests, got {stored!r}"
    )
    assert stored.startswith("$2"), f"expected bcrypt PHC prefix, got {stored!r}"


async def test_ciba_flow_authenticates_against_seeded_bcrypt_without_backdoor(
    monkeypatch, auth_session
):
    """Full positive check: even with the legacy backdoor explicitly
    disabled (the deployment default), the presented plaintext secret
    still verifies against the stored bcrypt hash."""
    monkeypatch.delenv("KEPLER_AUTH_LEGACY_HASH_OK", raising=False)

    from services.auth_server.app.db.seed import seed_if_empty

    import tempfile
    from pathlib import Path

    import yaml

    plaintext = "production-grade-secret"
    seed = {
        "users": [{"user_id": "user-x", "email": "x@uni.edu", "status": "active"}],
        "agents": [
            {
                "client_id": "agent-x",
                "client_secret": plaintext,
                "client_name": "X",
                "allowed_scopes": ["schedule.read"],
                "risk_tier_cap": "low",
                "trust_tier": "tier1",
                "is_active": True,
            }
        ],
    }
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as fh:
        yaml.safe_dump(seed, fh)
        await seed_if_empty(auth_session, Path(fh.name))

    agents = await _collect_agents(auth_session)
    stored = agents[0].client_secret_hash
    assert verify_client_secret(plaintext, stored) is True
    assert verify_client_secret("wrong", stored) is False
    # Sanity: the stored hash is not an sha256 hex digest, so the
    # backdoor branch is not even evaluated.
    assert not _SHA256_HEX.match(stored)


async def test_sha256_of_seed_secret_would_not_match_stored_bcrypt(auth_session):
    """Negative check: even if someone precomputes the sha256 of a known
    seed secret and tries to use *that* as a password, it must not
    authenticate. This closes the failure mode where a deployment
    accidentally preserves a legacy sha256 row alongside bcrypt rows."""
    from services.auth_server.app.db.seed import seed_if_empty

    import tempfile
    from pathlib import Path

    import yaml

    plaintext = "abc"
    seed = {
        "users": [{"user_id": "user-x", "email": "x@uni.edu", "status": "active"}],
        "agents": [
            {
                "client_id": "agent-x",
                "client_secret": plaintext,
                "client_name": "X",
                "allowed_scopes": ["schedule.read"],
                "risk_tier_cap": "low",
                "trust_tier": "tier1",
                "is_active": True,
            }
        ],
    }
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as fh:
        yaml.safe_dump(seed, fh)
        await seed_if_empty(auth_session, Path(fh.name))

    agents = await _collect_agents(auth_session)
    stored = agents[0].client_secret_hash
    precomputed_sha = hashlib.sha256(plaintext.encode()).hexdigest()
    # Presenting the sha256 hex as if it were a password must not verify.
    assert verify_client_secret(precomputed_sha, stored) is False

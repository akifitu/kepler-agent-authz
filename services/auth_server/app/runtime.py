"""Process-wide singletons for the Auth Server (key manager, minter, managers,
audit writer, action catalog). Kept module-level for simplicity.
"""

from __future__ import annotations

from shared.kepler_common.action_catalog import default_catalog_path, load_catalog
from shared.kepler_common.audit_types import AuditWriter
from shared.kepler_common.dpop import ReplayStore

from .config import settings
from .crypto.keys import KeyManager
from .services.ciba_orchestrator import CIBAOrchestrator
from .services.consent_manager import ConsentManager
from .services.rate_limiter import SlidingWindowRateLimiter
from .services.token_minter import TokenMinter

keys = KeyManager(settings.jwt_signing_key_path, kid=settings.jwt_key_id)
token_minter = TokenMinter(keys, issuer=settings.jwt_issuer)
consent_manager = ConsentManager()
ciba = CIBAOrchestrator(approval_ttl_seconds=settings.approval_request_ttl)
catalog = load_catalog(default_catalog_path())
audit = AuditWriter(settings.audit_log_path, service="auth-server")
rate_limits = SlidingWindowRateLimiter()
dpop_replay = ReplayStore(ttl_seconds=settings.dpop_replay_ttl_seconds)

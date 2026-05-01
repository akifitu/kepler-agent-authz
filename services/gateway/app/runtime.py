"""Gateway runtime singletons."""

from __future__ import annotations

from shared.kepler_common.action_catalog import default_catalog_path, load_catalog
from shared.kepler_common.audit_types import AuditWriter
from shared.kepler_common.dpop import ReplayStore

from .config import settings
from .pep.introspection_client import IntrospectionClient
from .pep.kepler_proxy import KeplerProxy
from .pep.obligations import ObligationExecutor
from .pep.pdp_client import PDPClient, StubPDPClient
from .pep.risk_collector import RegistrationPeriodCache, RiskCollector
from .pep.rate_limiter import SlidingWindowRateLimiter
from .pep.step_up_binding import StepUpBindingChecker
from .pep.token_validator import JWKSCache
from .pep.idempotency import IdempotencyStore

catalog = load_catalog(default_catalog_path())
jwks_cache = JWKSCache(settings.auth_server_url)
introspection = IntrospectionClient(
    settings.auth_server_url,
    service_token=settings.auth_server_service_token,
    cache_ttl=settings.introspection_cache_ttl,
)
pdp = StubPDPClient() if settings.stub_pdp else PDPClient(settings.pdp_url)
kepler = KeplerProxy(settings.kepler_url, service_token=settings.kepler_service_token)
obligations = ObligationExecutor(
    settings.auth_server_url,
    service_token=settings.auth_server_service_token,
)
audit = AuditWriter(settings.audit_log_path, service="gateway")
dpop_replay = ReplayStore(ttl_seconds=settings.dpop_replay_ttl_seconds)
rate_limits = SlidingWindowRateLimiter()

registration_period_cache = RegistrationPeriodCache(
    kepler_url=settings.kepler_url,
    service_token=settings.kepler_service_token,
)
risk_collector = RiskCollector(registration_period_cache)

step_up_binding = StepUpBindingChecker(
    auth_server_url=settings.auth_server_url,
    service_token=settings.auth_server_service_token,
    step_up_freshness_seconds=settings.step_up_freshness_seconds,
)

idempotency = IdempotencyStore(ttl_seconds=settings.idempotency_ttl_seconds)

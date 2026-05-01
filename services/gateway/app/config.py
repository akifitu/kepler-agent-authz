from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class GatewaySettings(BaseSettings):
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    port: int = Field(default=8000, validation_alias="GATEWAY_PORT")
    auth_server_url: str = Field(
        default="http://localhost:8001", validation_alias="GATEWAY_AUTH_SERVER_URL"
    )
    pdp_url: str = Field(default="http://localhost:8002", validation_alias="GATEWAY_PDP_URL")
    kepler_url: str = Field(
        default="http://localhost:9000", validation_alias="GATEWAY_KEPLER_URL"
    )
    # Shared secret presented to Kepler Twin's /internal/* endpoints as the
    # ``X-Service-Token`` header. Must match kepler-twin's KEPLER_TWIN_SERVICE_TOKEN.
    kepler_service_token: str = Field(
        default="dev-service-token-change-me",
        validation_alias="GATEWAY_KEPLER_SERVICE_TOKEN",
    )
    # Shared secret presented to the Auth Server's /v1/internal/* endpoints
    # (currently: approval lookup for step-up binding verification).
    auth_server_service_token: str = Field(
        default="dev-service-token-change-me",
        validation_alias="GATEWAY_AUTH_SERVER_SERVICE_TOKEN",
    )
    # Maximum age of a minted token that we still consider "fresh step-up
    # evidence". Requests using tokens older than this must re-challenge.
    step_up_freshness_seconds: int = Field(
        default=120, validation_alias="GATEWAY_STEP_UP_FRESHNESS_SECONDS"
    )
    # In-memory idempotency window for high-risk writes. A second request
    # carrying the same ``Idempotency-Key`` within this window returns the
    # first response verbatim instead of re-executing. Also the single-use
    # approval guard leans on this to detect accidental agent retries.
    idempotency_ttl_seconds: int = Field(
        default=300, validation_alias="GATEWAY_IDEMPOTENCY_TTL_SECONDS"
    )
    # Expected issuer (``iss``) claim on delegated access tokens. Rejecting
    # tokens from any other issuer is a defence-in-depth control on top of JWKS.
    expected_issuer: str = Field(
        default="http://localhost:8001", validation_alias="GATEWAY_EXPECTED_ISSUER"
    )
    expected_audience: str = Field(
        default="kepler-gateway", validation_alias="GATEWAY_EXPECTED_AUDIENCE"
    )
    introspection_cache_ttl: int = Field(
        default=30, validation_alias="GATEWAY_INTROSPECTION_CACHE_TTL"
    )
    dpop_proof_max_age_seconds: int = Field(
        default=60, validation_alias="GATEWAY_DPOP_PROOF_MAX_AGE_SECONDS"
    )
    dpop_replay_ttl_seconds: int = Field(
        default=120, validation_alias="GATEWAY_DPOP_REPLAY_TTL_SECONDS"
    )
    action_rate_limit_window_seconds: int = Field(
        default=60, validation_alias="GATEWAY_ACTION_RATE_LIMIT_WINDOW_SECONDS"
    )
    action_rate_limit_per_pair: int = Field(
        default=60, validation_alias="GATEWAY_ACTION_RATE_LIMIT_PER_PAIR"
    )
    audit_log_path: str = Field(default="./audit/storage", validation_alias="AUDIT_LOG_PATH")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")
    stub_pdp: bool = Field(default=False, validation_alias="GATEWAY_STUB_PDP")

    @model_validator(mode="after")
    def reject_insecure_production_defaults(self) -> GatewaySettings:
        if self.app_env.lower() not in {"prod", "production"}:
            return self
        problems: list[str] = []
        if self.expected_issuer.startswith(("http://localhost", "http://127.0.0.1")):
            problems.append("GATEWAY_EXPECTED_ISSUER must be public HTTPS in production")
        for name, value in {
            "GATEWAY_KEPLER_SERVICE_TOKEN": self.kepler_service_token,
            "GATEWAY_AUTH_SERVER_SERVICE_TOKEN": self.auth_server_service_token,
        }.items():
            if value in {"dev-service-token-change-me", ""} or value.startswith("CHANGE_ME"):
                problems.append(f"{name} must be replaced")
        if self.stub_pdp:
            problems.append("GATEWAY_STUB_PDP must stay false in production")
        if problems:
            raise ValueError("production config invalid: " + "; ".join(problems))
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = GatewaySettings()

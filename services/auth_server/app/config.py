from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    port: int = Field(default=8001, validation_alias="AUTH_PORT")
    db_path: str = Field(default="./data/auth.sqlite3", validation_alias="AUTH_DB_PATH")
    jwt_issuer: str = Field(default="http://localhost:8001", validation_alias="AUTH_JWT_ISSUER")
    jwt_signing_key_path: str = Field(
        default="./data/keys/ed25519_private.pem",
        validation_alias="AUTH_JWT_SIGNING_KEY_PATH",
    )
    jwt_key_id: str = Field(default="kepler-auth-2025", validation_alias="AUTH_JWT_KEY_ID")
    jwt_alg: str = Field(default="EdDSA", validation_alias="AUTH_JWT_ALG")
    default_token_ttl: int = Field(default=3600, validation_alias="AUTH_DEFAULT_TOKEN_TTL")
    approval_request_ttl: int = Field(default=120, validation_alias="AUTH_APPROVAL_REQUEST_TTL")
    mobile_session_ttl: int = Field(default=43200, validation_alias="AUTH_MOBILE_SESSION_TTL")
    ciba_rate_limit_window_seconds: int = Field(
        default=60, validation_alias="AUTH_CIBA_RATE_LIMIT_WINDOW_SECONDS"
    )
    ciba_rate_limit_per_pair: int = Field(
        default=10, validation_alias="AUTH_CIBA_RATE_LIMIT_PER_PAIR"
    )
    token_rate_limit_window_seconds: int = Field(
        default=10, validation_alias="AUTH_TOKEN_RATE_LIMIT_WINDOW_SECONDS"
    )
    token_rate_limit_per_auth_req: int = Field(
        default=10, validation_alias="AUTH_TOKEN_RATE_LIMIT_PER_AUTH_REQ"
    )
    mobile_login_rate_limit_window_seconds: int = Field(
        default=300, validation_alias="AUTH_MOBILE_LOGIN_RATE_LIMIT_WINDOW_SECONDS"
    )
    mobile_login_rate_limit_per_user: int = Field(
        default=5, validation_alias="AUTH_MOBILE_LOGIN_RATE_LIMIT_PER_USER"
    )
    mobile_decision_rate_limit_window_seconds: int = Field(
        default=60, validation_alias="AUTH_MOBILE_DECISION_RATE_LIMIT_WINDOW_SECONDS"
    )
    mobile_decision_rate_limit_per_device: int = Field(
        default=20, validation_alias="AUTH_MOBILE_DECISION_RATE_LIMIT_PER_DEVICE"
    )
    dpop_proof_max_age_seconds: int = Field(
        default=60, validation_alias="AUTH_DPOP_PROOF_MAX_AGE_SECONDS"
    )
    dpop_replay_ttl_seconds: int = Field(
        default=120, validation_alias="AUTH_DPOP_REPLAY_TTL_SECONDS"
    )
    mobile_push_webhook_url: str = Field(
        default="http://localhost:8005/_webhook/push",
        validation_alias="AUTH_MOBILE_PUSH_WEBHOOK_URL",
    )
    auto_approve: bool = Field(default=False, validation_alias="AUTH_AUTO_APPROVE")
    # Shared secret that the Gateway presents on /v1/internal/* endpoints. These
    # endpoints expose state needed for PEP-layer binding checks (e.g. approval
    # lookup) and therefore must not be reachable from the outside network.
    gateway_service_token: str = Field(
        default="dev-service-token-change-me",
        validation_alias="AUTH_GATEWAY_SERVICE_TOKEN",
    )
    # Separate shared secret used to guard the /v1/users, /v1/agents and
    # /v1/users/{id}/devices admin/registry endpoints. These are used by
    # bootstrap scripts, the mobile simulator's pairing flow, and an operator
    # CLI — never by the Gateway or an external agent. Keeping it distinct
    # from ``gateway_service_token`` means a compromised Gateway secret does
    # not grant the ability to register or mutate agents.
    admin_token: str = Field(
        default="dev-admin-token-change-me",
        validation_alias="AUTH_ADMIN_TOKEN",
    )
    audit_log_path: str = Field(default="./audit/storage", validation_alias="AUDIT_LOG_PATH")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    @model_validator(mode="after")
    def reject_insecure_production_defaults(self) -> AuthSettings:
        if self.app_env.lower() not in {"prod", "production"}:
            return self
        problems: list[str] = []
        if self.jwt_issuer.startswith(("http://localhost", "http://127.0.0.1")):
            problems.append("AUTH_JWT_ISSUER must be public HTTPS in production")
        if (
            self.gateway_service_token in {"dev-service-token-change-me", ""}
            or self.gateway_service_token.startswith("CHANGE_ME")
        ):
            problems.append("AUTH_GATEWAY_SERVICE_TOKEN must be replaced")
        if (
            self.admin_token in {"dev-admin-token-change-me", ""}
            or self.admin_token.startswith("CHANGE_ME")
        ):
            problems.append("AUTH_ADMIN_TOKEN must be replaced")
        if self.auto_approve:
            problems.append("AUTH_AUTO_APPROVE must stay false in production")
        if problems:
            raise ValueError("production config invalid: " + "; ".join(problems))
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = AuthSettings()

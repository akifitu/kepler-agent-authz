from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    port: int = Field(default=9000, validation_alias="KEPLER_TWIN_PORT")
    db_path: str = Field(
        default="./kepler_twin.sqlite3", validation_alias="KEPLER_TWIN_DB_PATH"
    )
    seed_path: str = Field(
        default="./app/data/seed.yaml", validation_alias="KEPLER_TWIN_SEED_PATH"
    )
    session_secret: str = Field(
        default="dev-only-change-me", validation_alias="KEPLER_TWIN_SESSION_SECRET"
    )
    session_cookie_name: str = Field(
        default="kepler_twin_sid", validation_alias="KEPLER_TWIN_COOKIE_NAME"
    )
    session_cookie_secure: bool = Field(
        default=False, validation_alias="KEPLER_TWIN_SESSION_COOKIE_SECURE"
    )
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")
    service_token: str = Field(
        default="dev-service-token-change-me",
        validation_alias="KEPLER_TWIN_SERVICE_TOKEN",
        description="Shared secret used by the Gateway (PEP) to call /internal/* endpoints.",
    )

    @model_validator(mode="after")
    def reject_insecure_production_defaults(self) -> "Settings":
        if self.app_env.lower() not in {"prod", "production"}:
            return self
        problems: list[str] = []
        if self.session_secret in {"dev-only-change-me", ""} or self.session_secret.startswith("CHANGE_ME"):
            problems.append("KEPLER_TWIN_SESSION_SECRET must be replaced")
        if self.service_token in {"dev-service-token-change-me", ""} or self.service_token.startswith("CHANGE_ME"):
            problems.append("KEPLER_TWIN_SERVICE_TOKEN must be replaced")
        if not self.session_cookie_secure:
            problems.append("KEPLER_TWIN_SESSION_COOKIE_SECURE must be true in production")
        if problems:
            raise ValueError("production config invalid: " + "; ".join(problems))
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

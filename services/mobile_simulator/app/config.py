from __future__ import annotations

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class MobileSettings(BaseSettings):
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    port: int = Field(default=8005, validation_alias="MOBILE_PORT")
    auth_server_url: str = Field(
        default="http://localhost:8001", validation_alias="MOBILE_AUTH_SERVER_URL"
    )
    device_key_path: str = Field(
        default="./data/keys/mobile_device.pem",
        validation_alias="MOBILE_DEVICE_KEY_PATH",
    )
    default_user_id: str = Field(default="user-alice", validation_alias="MOBILE_DEFAULT_USER_ID")
    device_id: str = Field(default="device-demo-001", validation_alias="MOBILE_DEVICE_ID")
    # Shared secret used on the Auth Server /v1/users/{id}/devices pairing
    # call at startup. In a real deployment the mobile app would prove user
    # identity (e.g. via a server-side login) before pairing; for the PoC
    # simulator the operator provisions this token out-of-band.
    admin_token: str = Field(
        default="dev-admin-token-change-me",
        validation_alias="MOBILE_AUTH_ADMIN_TOKEN",
    )
    audit_log_path: str = Field(default="./audit/storage", validation_alias="AUDIT_LOG_PATH")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    @model_validator(mode="after")
    def reject_insecure_production_defaults(self) -> MobileSettings:
        if self.app_env.lower() not in {"prod", "production"}:
            return self
        if (
            self.admin_token in {"dev-admin-token-change-me", ""}
            or self.admin_token.startswith("CHANGE_ME")
        ):
            raise ValueError("production config invalid: MOBILE_AUTH_ADMIN_TOKEN must be replaced")
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = MobileSettings()

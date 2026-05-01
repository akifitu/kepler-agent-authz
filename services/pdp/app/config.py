from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class PDPSettings(BaseSettings):
    port: int = Field(default=8002, validation_alias="PDP_PORT")
    auth_server_url: str = Field(
        default="http://localhost:8001", validation_alias="PDP_AUTH_SERVER_URL"
    )
    policy_file_path: str = Field(
        default="./config/policies/default.yaml",
        validation_alias="PDP_POLICY_FILE_PATH",
    )
    risk_config_path: str = Field(
        default="./config/risk-signals.yaml",
        validation_alias="PDP_RISK_CONFIG_PATH",
    )
    audit_log_path: str = Field(default="./audit/storage", validation_alias="AUDIT_LOG_PATH")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = PDPSettings()

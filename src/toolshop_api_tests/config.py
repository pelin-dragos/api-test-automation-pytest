"""Runtime configuration, read from environment variables and an optional `.env` file."""

from __future__ import annotations

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings for the application under test. Every variable has the prefix `TOOLSHOP_`."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="TOOLSHOP_", extra="ignore")

    base_url: str = "http://localhost:8091"
    request_timeout_seconds: float = 10.0
    mailcatcher_url: str = "http://localhost:1080"
    admin_email: str
    admin_password: SecretStr


def load_settings() -> Settings:
    """Load settings; fails with a clear validation error when a required variable is missing."""
    return Settings()

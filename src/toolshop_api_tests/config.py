"""Runtime configuration, read from environment variables and an optional `.env` file."""

from __future__ import annotations

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings for the application under test. Every variable has the prefix `TOOLSHOP_`."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="TOOLSHOP_", extra="ignore")

    # Defaults point at the Docker stack started by `scripts/toolshop.py up`.
    base_url: str = "http://localhost:8091"
    # Every request has a deadline: a hung server must fail a test, not freeze the whole run.
    request_timeout_seconds: float = 10.0
    # The test mail server; registration, password reset and contact flows send e-mail.
    mailcatcher_url: str = "http://localhost:1080"
    # No default on purpose: a missing administrator login must stop the run with a clear
    # message instead of failing later with a confusing 401.
    admin_email: str
    # `SecretStr` prints as "**********", so the password cannot leak into a log or a traceback.
    admin_password: SecretStr


def load_settings() -> Settings:
    """Load settings; fails with a clear validation error when a required variable is missing."""
    return Settings()

import pytest
from pydantic import ValidationError

from toolshop_api_tests.config import Settings, load_settings


def test_settings_are_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOOLSHOP_BASE_URL", "http://example.test:9000")
    monkeypatch.setenv("TOOLSHOP_ADMIN_EMAIL", "admin@example.test")
    monkeypatch.setenv("TOOLSHOP_ADMIN_PASSWORD", "pw-value-456")

    settings = Settings(_env_file=None)

    assert settings.base_url == "http://example.test:9000"
    assert settings.admin_email == "admin@example.test"
    assert settings.admin_password.get_secret_value() == "pw-value-456"


def test_load_settings_reads_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOOLSHOP_ADMIN_EMAIL", "admin@example.test")
    monkeypatch.setenv("TOOLSHOP_ADMIN_PASSWORD", "pw-value-456")

    assert load_settings().admin_email == "admin@example.test"


def test_admin_password_is_not_exposed_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOOLSHOP_ADMIN_EMAIL", "admin@example.test")
    monkeypatch.setenv("TOOLSHOP_ADMIN_PASSWORD", "pw-value-456")

    settings = Settings(_env_file=None)

    assert "pw-value-456" not in repr(settings)


def test_missing_admin_credentials_fail_with_a_validation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TOOLSHOP_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("TOOLSHOP_ADMIN_PASSWORD", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)

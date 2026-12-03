import re

import pytest
from pydantic import ValidationError

from toolshop_api_tests.factories import build_password, build_registration


def test_registrations_have_unique_emails() -> None:
    emails = {build_registration().email for _ in range(50)}

    assert len(emails) == 50


def test_generated_password_meets_the_api_policy() -> None:
    password = build_password()

    assert len(password) >= 8
    assert re.search(r"[a-z]", password)
    assert re.search(r"[A-Z]", password)
    assert re.search(r"\d", password)
    assert re.search(r"[^A-Za-z0-9]", password)


def test_overrides_replace_defaults() -> None:
    registration = build_registration(first_name="Ada", phone="0700000000")

    assert registration.first_name == "Ada"
    assert registration.phone == "0700000000"


def test_overrides_with_a_wrong_type_fail() -> None:
    with pytest.raises(ValidationError):
        build_registration(email=123)


def test_overrides_with_an_unknown_field_name_fail() -> None:
    with pytest.raises(ValidationError):
        build_registration(frist_name="Typo")


def test_registration_dump_omits_unset_optional_fields() -> None:
    body = build_registration().model_dump(mode="json", exclude_none=True)

    assert "phone" not in body
    assert "address" not in body
    assert set(body) == {"first_name", "last_name", "email", "password", "dob"}

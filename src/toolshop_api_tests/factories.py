"""Builders for unique, valid test data."""

from __future__ import annotations

import secrets
import uuid

from toolshop_api_tests.models import UserRegistration


def build_password() -> str:
    """A password that satisfies the API's policy: 8+ chars, mixed case, a digit and a symbol."""
    # Random per user, so no password is ever reused or written down in the repository.
    return f"Qa-{secrets.token_hex(8)}!Z9"


def build_registration(**overrides: object) -> UserRegistration:
    """A valid registration with a unique e-mail. Pass keyword arguments to override fields.

    Overrides are validated, so a typo in a field name or a wrong type fails loudly.
    """
    # Unique e-mail per call: tests must not share users (they run in parallel), and a fixed
    # address that was left behind by an earlier run can make a test pass for the wrong reason.
    # `.test` is a reserved domain, so no real mailbox is ever contacted.
    data: dict[str, object] = {
        "first_name": "Test",
        "last_name": "User",
        "email": f"qa.{uuid.uuid4().hex[:12]}@example.test",
        "password": build_password(),
        "dob": "1990-05-05",
    }
    data.update(overrides)
    return UserRegistration.model_validate(data)

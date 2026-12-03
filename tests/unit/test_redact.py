from toolshop_api_tests.redact import MASK, redact_headers, redact_json


def test_sensitive_headers_are_masked_regardless_of_case() -> None:
    headers = {"authorization": "Bearer abc", "Accept": "application/json"}

    assert redact_headers(headers) == {"authorization": MASK, "Accept": "application/json"}


def test_sensitive_json_keys_are_masked_at_any_depth() -> None:
    body = {
        "email": "a@example.test",
        "password": "secret",
        "nested": {"access_token": "t", "items": [{"Token": "x", "name": "n"}]},
    }

    assert redact_json(body) == {
        "email": "a@example.test",
        "password": MASK,
        "nested": {"access_token": MASK, "items": [{"Token": MASK, "name": "n"}]},
    }


def test_redaction_does_not_modify_its_input() -> None:
    body = {"password": "secret"}

    redact_json(body)

    assert body == {"password": "secret"}


def test_non_container_values_pass_through() -> None:
    assert redact_json("plain text") == "plain text"
    assert redact_json(None) is None

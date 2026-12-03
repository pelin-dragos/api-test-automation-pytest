"""Masking of sensitive values, so logs and reports never carry credentials or tokens."""

from __future__ import annotations

import json
from collections.abc import Mapping

MASK = "***"

# Masking is by key name, at any depth, and case-insensitive (headers are case-insensitive too).
# This list is the single place that decides what never reaches a log, a report or an error
# message. When the API gains a new secret field, add its name here.
_SENSITIVE_KEYS = frozenset(
    {
        "access_token",
        "authorization",
        "current_password",
        "new_password",
        "new_password_confirmation",
        "password",
        "refresh_token",
        "token",
    }
)


def _is_sensitive(key: str) -> bool:
    return key.lower() in _SENSITIVE_KEYS


def redact_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Return a copy of the headers with sensitive values masked."""
    return {k: MASK if _is_sensitive(k) else v for k, v in headers.items()}


def redact_json(value: object) -> object:
    """Return a copy of a JSON-like structure with sensitive values masked, at any depth."""
    if isinstance(value, Mapping):
        return {str(k): MASK if _is_sensitive(str(k)) else redact_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_json(item) for item in value]
    return value


# Long bodies (a catalogue page, an HTML error page) would make logs and reports unreadable.
_MAX_BODY_CHARS = 2000


def parse_body(content: bytes) -> object:
    """A request or response body as JSON when possible, otherwise as text; empty gives None."""
    if not content:
        return None
    try:
        return json.loads(content)
    except ValueError:
        return content.decode("utf-8", errors="replace")


def truncate(text: str, limit: int = _MAX_BODY_CHARS) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]}... [{len(text) - limit} more chars]"

"""What a test report shows about one HTTP exchange.

The functions here are pure: they turn a response into a step title and two attachments (the
request and the response). Every header and body goes through the masking in `redact.py`, so a
report can be published without leaking passwords or tokens. `tests/api/conftest.py` connects them
to Allure.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import httpx

from toolshop_api_tests.redact import parse_body, redact_headers, redact_json, truncate


@dataclass(frozen=True)
class Attachment:
    name: str
    text: str
    is_json: bool


def step_title(response: httpx.Response) -> str:
    request = response.request
    elapsed_ms = int(response.elapsed.total_seconds() * 1000)
    target = request.url.raw_path.decode()
    return f"{request.method} {target} -> {response.status_code} ({elapsed_ms} ms)"


STREAMED_BODY_NOTE = "<streamed body (for example a file upload) is not recorded>"


def request_content(request: httpx.Request) -> bytes | None:
    """The request body, or None when it was sent as a stream that cannot be read afterwards."""
    try:
        return request.content
    except httpx.RequestNotRead:
        return None


def _render(headers: httpx.Headers, content: bytes | None) -> str:
    shown = STREAMED_BODY_NOTE if content is None else redact_json(parse_body(content))
    block = {"headers": redact_headers(dict(headers)), "body": shown}
    return truncate(json.dumps(block, indent=2, ensure_ascii=False, default=str))


def exchange_attachments(response: httpx.Response) -> list[Attachment]:
    """The request and the response of an exchange, ready to attach to a report."""
    request = response.request
    request_text = _render(request.headers, request_content(request))
    response_text = _render(response.headers, response.content)
    return [
        Attachment("request", request_text, True),
        Attachment("response", response_text, True),
    ]

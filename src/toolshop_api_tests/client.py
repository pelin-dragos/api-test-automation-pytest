"""A thin HTTP client for the Toolshop API.

It keeps one responsibility: send requests with sane defaults (base URL, timeout, JSON) and log
every exchange with sensitive values masked. It returns the raw `httpx.Response`, so tests can
assert on status codes and bodies, including for invalid requests.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from types import TracebackType
from typing import Self

import httpx

from toolshop_api_tests.redact import parse_body, redact_headers, redact_json, truncate
from toolshop_api_tests.reporting import request_content

logger = logging.getLogger("toolshop.http")

# A module-level list instead of a constructor argument: the report plugin (tests/api/conftest.py)
# registers itself once per session, and every client created anywhere (fixtures, factories)
# reports to it without having to be wired up.
#: Called with every completed exchange, after it is logged. Test code uses it to feed reports.
EXCHANGE_LISTENERS: list[Callable[[httpx.Response], None]] = []


def log_exchange(response: httpx.Response) -> None:
    """Log one request/response pair. The summary line is INFO; the bodies are DEBUG."""
    response.read()
    request = response.request
    elapsed_ms = int(response.elapsed.total_seconds() * 1000)
    logger.info(
        "%s %s -> %s (%d ms)", request.method, request.url, response.status_code, elapsed_ms
    )
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(
            "request headers=%s body=%s",
            redact_headers(dict(request.headers)),
            truncate(json.dumps(redact_json(parse_body(request_content(request) or b"")))),
        )
        logger.debug(
            "response body=%s", truncate(json.dumps(redact_json(parse_body(response.content))))
        )
    for listener in EXCHANGE_LISTENERS:
        try:
            listener(response)
        except Exception:
            # A broken report must never change the outcome of a test.
            logger.warning("exchange listener %r failed", listener, exc_info=True)


class UnexpectedResponseError(AssertionError):
    """A response did not have the status a precondition relied on."""


def expect_status(response: httpx.Response, expected: int) -> httpx.Response:
    """Return the response if it has the expected status; otherwise raise with a masked body."""
    if response.status_code != expected:
        request = response.request
        body = truncate(json.dumps(redact_json(parse_body(response.content))))
        raise UnexpectedResponseError(
            f"{request.method} {request.url} returned {response.status_code}, "
            f"expected {expected}: {body}"
        )
    return response


class ApiClient:
    """HTTP client bound to one base URL, optionally authenticated.

    Why it returns the raw `httpx.Response` instead of raising on 4xx/5xx: half of the suite
    checks error behaviour (401, 403, 404, 422), so the status code is the thing under test.
    Helpers that prepare data use `expect_status` to fail loudly when a precondition breaks.
    """

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = 10.0,
        auth: httpx.Auth | None = None,
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url,
            timeout=httpx.Timeout(timeout_seconds),
            # Without this header Laravel answers some errors with a redirect or an HTML page
            # (see DEF-004), which would hide the real status code from the tests.
            headers={"Accept": "application/json"},
            auth=auth,
            # The hook runs on every response, so logging and reports cannot be forgotten.
            event_hooks={"response": [log_exchange]},
        )

    def request(
        self,
        method: str,
        url: str,
        *,
        json: object = None,
        params: dict[str, str | int] | None = None,
        headers: dict[str, str] | None = None,
        files: dict[str, tuple[str, bytes, str]] | None = None,
    ) -> httpx.Response:
        return self._http.request(
            method, url, json=json, params=params, headers=headers, files=files
        )

    def get(self, url: str, *, params: dict[str, str | int] | None = None) -> httpx.Response:
        return self.request("GET", url, params=params)

    def post(
        self,
        url: str,
        *,
        json: object = None,
        headers: dict[str, str] | None = None,
        files: dict[str, tuple[str, bytes, str]] | None = None,
    ) -> httpx.Response:
        """POST. `headers` replace the defaults for this request; `files` sends multipart."""
        return self.request("POST", url, json=json, headers=headers, files=files)

    def put(self, url: str, *, json: object = None) -> httpx.Response:
        return self.request("PUT", url, json=json)

    def patch(self, url: str, *, json: object = None) -> httpx.Response:
        return self.request("PATCH", url, json=json)

    def delete(self, url: str) -> httpx.Response:
        return self.request("DELETE", url)

    def close(self) -> None:
        self._http.close()

    # `with ApiClient(...) as api:` closes the connection pool even when the test body raises.

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

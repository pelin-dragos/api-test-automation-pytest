"""Read the e-mails the application sends, through the test mail server (MailCatcher).

Several features report to the user by e-mail (registration, contact messages, password reset).
MailCatcher keeps every message and exposes them over HTTP, so a test can check what was sent.
"""

from __future__ import annotations

import time
from types import TracebackType
from typing import Self

import httpx

from toolshop_api_tests.models import MailMessage


class MailNotReceivedError(AssertionError):
    """No matching e-mail arrived within the time allowed."""


class MailCatcher:
    def __init__(self, base_url: str, *, timeout_seconds: float = 10.0) -> None:
        self._http = httpx.Client(base_url=base_url, timeout=timeout_seconds)

    def messages(self) -> list[MailMessage]:
        response = self._http.get("/messages")
        response.raise_for_status()
        return [MailMessage.model_validate(item) for item in response.json()]

    def plain_body(self, message: MailMessage) -> str:
        response = self._http.get(f"/messages/{message.id}.plain")
        response.raise_for_status()
        return response.text

    def wait_for(
        self,
        recipient: str,
        subject: str,
        *,
        wait_seconds: float = 10.0,
        poll_seconds: float = 0.25,
    ) -> MailMessage:
        """The newest e-mail to `recipient` with exactly this subject; polls until it arrives."""
        deadline = time.monotonic() + wait_seconds
        while True:
            matches = [
                message
                for message in self.messages()
                if message.subject == subject
                and any(recipient.lower() in address.lower() for address in message.recipients)
            ]
            if matches:
                return matches[-1]
            if time.monotonic() >= deadline:
                raise MailNotReceivedError(
                    f"no e-mail {subject!r} for {recipient} within {wait_seconds}s"
                )
            time.sleep(poll_seconds)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

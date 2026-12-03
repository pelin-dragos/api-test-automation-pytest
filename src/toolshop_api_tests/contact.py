"""Contact messages: the contact form, replies and the support workflow."""

from __future__ import annotations

from collections.abc import Mapping

import httpx

from toolshop_api_tests.client import ApiClient, expect_status
from toolshop_api_tests.models import ContactMessage, ContactPage

MESSAGE_STATUSES = ("NEW", "IN_PROGRESS", "RESOLVED")


class ContactApi:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def post(self, body: Mapping[str, object]) -> httpx.Response:
        return self._client.post("/messages", json=dict(body))

    def send(self, subject: str, message: str, **extra: object) -> ContactMessage:
        """Send a message; expects success. Anonymous senders must pass `name` and `email`."""
        body = {"subject": subject, "message": message, **extra}
        return ContactMessage.model_validate_json(expect_status(self.post(body), 200).content)

    def list_messages(self) -> httpx.Response:
        return self._client.get("/messages")

    def messages_page(self) -> ContactPage:
        return ContactPage.model_validate_json(expect_status(self.list_messages(), 200).content)

    def get(self, message_id: str) -> httpx.Response:
        return self._client.get(f"/messages/{message_id}")

    def message(self, message_id: str) -> ContactMessage:
        return ContactMessage.model_validate_json(expect_status(self.get(message_id), 200).content)

    def reply(self, message_id: str, body: Mapping[str, object]) -> httpx.Response:
        return self._client.post(f"/messages/{message_id}/reply", json=dict(body))

    def set_status(self, message_id: str, status: str) -> httpx.Response:
        return self._client.put(f"/messages/{message_id}/status", json={"status": status})

    def attach_file(
        self, message_id: str, *, filename: str, content: bytes, content_type: str = "text/plain"
    ) -> httpx.Response:
        return self._client.post(
            f"/messages/{message_id}/attach-file",
            files={"file": (filename, content, content_type)},
        )

    def attach_nothing(self, message_id: str) -> httpx.Response:
        return self._client.post(f"/messages/{message_id}/attach-file")

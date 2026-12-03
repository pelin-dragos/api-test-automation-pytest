"""Invoices (orders) and payment checks."""

from __future__ import annotations

from collections.abc import Mapping

import httpx

from toolshop_api_tests.client import ApiClient, expect_status
from toolshop_api_tests.models import Invoice, InvoicePage

INVOICE_STATUSES = ("AWAITING_FULFILLMENT", "ON_HOLD", "AWAITING_SHIPMENT", "SHIPPED", "COMPLETED")

PAYMENT_DETAILS: dict[str, dict[str, object]] = {
    "bank-transfer": {
        "bank_name": "ING Bank",
        "account_name": "Jane Doe",
        "account_number": "123456",
    },
    "cash-on-delivery": {},
    "credit-card": {
        "credit_card_number": "1111-2222-3333-4444",
        "expiration_date": "12/2035",
        "cvv": "123",
        "card_holder_name": "Jane Doe",
    },
    "buy-now-pay-later": {"monthly_installments": 6},
    "gift-card": {"gift_card_number": "ABC123", "validation_code": "XYZ789"},
}


def build_invoice_body(cart_id: str, **overrides: object) -> dict[str, object]:
    """A valid `POST /invoices` body (cash on delivery). Keyword arguments replace fields."""
    body: dict[str, object] = {
        "billing_street": "Main Street 1",
        "billing_city": "Amsterdam",
        "billing_state": "NH",
        "billing_country": "NL",
        "billing_postal_code": "1011AB",
        "payment_method": "cash-on-delivery",
        "payment_details": {},
        "cart_id": cart_id,
    }
    body.update(overrides)
    return body


class PaymentApi:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def check(self, body: Mapping[str, object]) -> httpx.Response:
        return self._client.post("/payment/check", json=dict(body))

    def check_method(
        self, payment_method: str, details: Mapping[str, object] | None = None
    ) -> httpx.Response:
        chosen = PAYMENT_DETAILS[payment_method] if details is None else dict(details)
        return self.check({"payment_method": payment_method, "payment_details": chosen})


class InvoiceApi:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def post(self, body: Mapping[str, object]) -> httpx.Response:
        return self._client.post("/invoices", json=dict(body))

    def create(self, cart_id: str, **overrides: object) -> Invoice:
        """Create an invoice from a cart; expects success."""
        response = expect_status(self.post(build_invoice_body(cart_id, **overrides)), 201)
        return Invoice.model_validate_json(response.content)

    def post_guest(self, body: Mapping[str, object]) -> httpx.Response:
        return self._client.post("/invoices/guest", json=dict(body))

    def get(self, invoice_id: str) -> httpx.Response:
        return self._client.get(f"/invoices/{invoice_id}")

    def invoice(self, invoice_id: str) -> Invoice:
        response = expect_status(self.get(invoice_id), 200)
        return Invoice.model_validate_json(response.content)

    def list_invoices(self, **params: str | int) -> httpx.Response:
        return self._client.get("/invoices", params=dict(params) or None)

    def invoices_page(self, **params: str | int) -> InvoicePage:
        response = expect_status(self.list_invoices(**params), 200)
        return InvoicePage.model_validate_json(response.content)

    def search(self, query: str) -> httpx.Response:
        return self._client.get("/invoices/search", params={"q": query})

    def set_status(
        self, invoice_id: str, status: str, message: str | None = None
    ) -> httpx.Response:
        body: dict[str, object] = {"status": status}
        if message is not None:
            body["status_message"] = message
        return self._client.put(f"/invoices/{invoice_id}/status", json=body)

    def patch(self, invoice_id: str, body: Mapping[str, object]) -> httpx.Response:
        return self._client.patch(f"/invoices/{invoice_id}", json=dict(body))

    def pdf_status(self, invoice_id: str) -> httpx.Response:
        return self._client.get(f"/invoices/{invoice_id}/download-pdf-status")

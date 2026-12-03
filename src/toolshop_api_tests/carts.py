"""Cart operations. Carts are anonymous: no login is needed to create or change one."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import httpx

from toolshop_api_tests.client import ApiClient, expect_status
from toolshop_api_tests.models import Cart


class CartApi:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def create(self, *, lat: float | None = None, lng: float | None = None) -> str:
        """Create a cart and return its ID. Coordinates enable location discounts."""
        body = {"lat": lat, "lng": lng} if lat is not None and lng is not None else None
        response = expect_status(self._client.post("/carts", json=body), 201)
        return str(response.json()["id"])

    def post_item(self, cart_id: str, body: Mapping[str, object]) -> httpx.Response:
        """Send an arbitrary body to the add-item endpoint (for invalid-input tests)."""
        return self._client.post(f"/carts/{cart_id}", json=dict(body))

    def add_item(self, cart_id: str, product_id: str, quantity: object = 1) -> httpx.Response:
        return self.post_item(cart_id, {"product_id": product_id, "quantity": quantity})

    def fill(self, cart_id: str, lines: Sequence[tuple[str, int]]) -> None:
        """Add `(product_id, quantity)` lines, each expected to succeed."""
        for product_id, quantity in lines:
            expect_status(self.add_item(cart_id, product_id, quantity), 200)

    def set_quantity(self, cart_id: str, product_id: str, quantity: object) -> httpx.Response:
        return self._client.put(
            f"/carts/{cart_id}/product/quantity",
            json={"product_id": product_id, "quantity": quantity},
        )

    def remove_item(self, cart_id: str, product_id: str) -> httpx.Response:
        return self._client.delete(f"/carts/{cart_id}/product/{product_id}")

    def get(self, cart_id: str) -> httpx.Response:
        return self._client.get(f"/carts/{cart_id}")

    def cart(self, cart_id: str) -> Cart:
        response = expect_status(self.get(cart_id), 200)
        return Cart.model_validate_json(response.content)

    def delete(self, cart_id: str) -> httpx.Response:
        return self._client.delete(f"/carts/{cart_id}")

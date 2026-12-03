"""Creating and removing catalogue data: products, brands and categories.

These endpoints change data every other test reads. Tests that use them clean up after themselves
(see `tracked` in `tests/api/security/conftest.py`) and carry the `mutates_shared_data` marker.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping

import httpx

from toolshop_api_tests.client import ApiClient


def unique_slug() -> str:
    return f"qa-{uuid.uuid4().hex[:10]}"


def build_product_body(
    *, category_id: str, brand_id: str, image_id: str, **overrides: object
) -> dict[str, object]:
    """A valid `POST /products` body for a cheap, clearly marked test product."""
    body: dict[str, object] = {
        "name": f"QA test product {uuid.uuid4().hex[:8]}",
        "description": "Created by the automated tests; safe to delete.",
        "price": 9.99,
        "category_id": category_id,
        "brand_id": brand_id,
        "is_location_offer": False,
        "is_rental": False,
        "product_image_id": image_id,
    }
    body.update(overrides)
    return body


class CatalogueAdminApi:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def create_product(self, body: Mapping[str, object]) -> httpx.Response:
        return self._client.post("/products", json=dict(body))

    def patch_product(self, product_id: str, body: Mapping[str, object]) -> httpx.Response:
        return self._client.patch(f"/products/{product_id}", json=dict(body))

    def delete_product(self, product_id: str) -> httpx.Response:
        return self._client.delete(f"/products/{product_id}")

    def create_brand(self, name: str = "QA test brand", slug: str | None = None) -> httpx.Response:
        return self._client.post("/brands", json={"name": name, "slug": slug or unique_slug()})

    def delete_brand(self, brand_id: str) -> httpx.Response:
        return self._client.delete(f"/brands/{brand_id}")

    def create_category(
        self, name: str = "QA test category", slug: str | None = None
    ) -> httpx.Response:
        return self._client.post("/categories", json={"name": name, "slug": slug or unique_slug()})

    def delete_category(self, category_id: str) -> httpx.Response:
        return self._client.delete(f"/categories/{category_id}")

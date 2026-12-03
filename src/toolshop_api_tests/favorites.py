"""A customer's favourite products."""

from __future__ import annotations

import httpx

from toolshop_api_tests.client import ApiClient, expect_status
from toolshop_api_tests.models import Favorite


class FavoritesApi:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def post(self, product_id: str | None) -> httpx.Response:
        return self._client.post(
            "/favorites", json={"product_id": product_id} if product_id else {}
        )

    def add(self, product_id: str) -> Favorite:
        """Add a favourite; expects success."""
        return Favorite.model_validate_json(expect_status(self.post(product_id), 201).content)

    def list_favorites(self) -> httpx.Response:
        return self._client.get("/favorites")

    def favorite_ids(self) -> set[str]:
        response = expect_status(self.list_favorites(), 200)
        return {str(item["id"]) for item in response.json()}

    def get(self, favorite_id: str) -> httpx.Response:
        return self._client.get(f"/favorites/{favorite_id}")

    def delete(self, favorite_id: str) -> httpx.Response:
        return self._client.delete(f"/favorites/{favorite_id}")

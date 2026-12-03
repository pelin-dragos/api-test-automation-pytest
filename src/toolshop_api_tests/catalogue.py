"""Catalogue operations: products, search, brands and categories.

Methods that end in `page`, or return models, expect success and parse the body; the others
return the raw response so tests can assert on error statuses and unusual input.
"""

from __future__ import annotations

import httpx

from toolshop_api_tests.client import ApiClient, expect_status
from toolshop_api_tests.models import Brand, CategoryNode, Product, ProductPage

Param = str | int


class CatalogueApi:
    def __init__(self, client: ApiClient) -> None:
        self._client = client

    def list_products(self, **params: Param) -> httpx.Response:
        return self._client.get("/products", params=dict(params) or None)

    def products_page(self, **params: Param) -> ProductPage:
        response = expect_status(self.list_products(**params), 200)
        return ProductPage.model_validate_json(response.content)

    def search(self, query: str, **params: Param) -> httpx.Response:
        return self._client.get("/products/search", params={"q": query, **params})

    def search_page(self, query: str, **params: Param) -> ProductPage:
        response = expect_status(self.search(query, **params), 200)
        return ProductPage.model_validate_json(response.content)

    def product(self, product_id: str) -> httpx.Response:
        return self._client.get(f"/products/{product_id}")

    def related_products(self, product_id: str) -> httpx.Response:
        return self._client.get(f"/products/{product_id}/related")

    def brands(self) -> list[Brand]:
        response = expect_status(self._client.get("/brands"), 200)
        return [Brand.model_validate(item) for item in response.json()]

    def category_tree(self) -> list[CategoryNode]:
        response = expect_status(self._client.get("/categories/tree"), 200)
        return [CategoryNode.model_validate(item) for item in response.json()]

    def all_products(self, **params: Param) -> list[Product]:
        """Every product matching the filters, collected by walking all pages."""
        first = self.products_page(**params)
        products = list(first.data)
        for page_number in range(2, first.last_page + 1):
            products.extend(self.products_page(page=page_number, **params).data)
        return products

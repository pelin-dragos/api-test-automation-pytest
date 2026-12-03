"""Fixtures for the catalogue suites.

The catalogue is read-only for customers, so everything here is session-scoped: the data is
fetched once and shared. Tests must treat it as read-only too. (`catalogue` and `all_products`
live one level up, in `tests/api/conftest.py`, because the shop suites use them too.)
"""

from __future__ import annotations

import pytest

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.models import Brand, CategoryNode


@pytest.fixture(scope="session")
def brands(catalogue: CatalogueApi) -> list[Brand]:
    return catalogue.brands()


@pytest.fixture(scope="session")
def category_tree(catalogue: CatalogueApi) -> list[CategoryNode]:
    return catalogue.category_tree()


@pytest.fixture(scope="session")
def leaf_categories(category_tree: list[CategoryNode]) -> list[CategoryNode]:
    """Categories without sub-categories; every product belongs to one of them."""
    return [leaf for root in category_tree for leaf in root.leaves()]

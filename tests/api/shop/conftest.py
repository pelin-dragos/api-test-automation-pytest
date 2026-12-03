"""Fixtures for the shopping suites.

Carts, products and customers are shared building blocks and live in `tests/api/conftest.py`;
this file holds what only the shopping suites need.
"""

from __future__ import annotations

import pytest

from toolshop_api_tests.client import ApiClient
from toolshop_api_tests.invoices import InvoiceApi


@pytest.fixture(scope="session")
def admin_invoices(admin_client: ApiClient) -> InvoiceApi:
    return InvoiceApi(admin_client)


@pytest.fixture(scope="session")
def guest_invoices(client: ApiClient) -> InvoiceApi:
    """Invoice operations without logging in."""
    return InvoiceApi(client)

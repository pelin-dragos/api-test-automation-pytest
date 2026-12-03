"""Fixtures for the security suites: who is asking, and cleanup of anything a test creates.

Some tests here exercise defects that let the wrong person create or change catalogue data. If
the defect is present the data really is created, so everything a test might create is registered
with `tracked` and removed by the administrator afterwards.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

import httpx
import pytest

from tests.api.conftest import Customer
from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.catalogue_admin import CatalogueAdminApi
from toolshop_api_tests.client import ApiClient
from toolshop_api_tests.models import Product


@dataclass
class Actors:
    """The four kinds of caller, for checking who may do what."""

    anonymous: ApiClient
    customer: Customer  # the owner of the resources a test creates
    other: Customer  # a different customer
    admin: ApiClient

    def statuses(
        self,
        method: str,
        path: str,
        *,
        json: object = None,
        only: tuple[str, ...] | None = None,
    ) -> dict[str, int]:
        """Send the same request as each caller; return the status each one got.

        The order matters for requests that change something: the administrator goes last. Use
        `only` to leave callers out, for example when an earlier caller's change would affect
        the next one.
        """
        callers: dict[str, ApiClient] = {
            "anonymous": self.anonymous,
            "other": self.other.client,
            "customer": self.customer.client,
            "admin": self.admin,
        }
        return {
            name: api.request(method, path, json=json).status_code
            for name, api in callers.items()
            if only is None or name in only
        }


@pytest.fixture
def actors(
    client: ApiClient, customer: Customer, other_customer: Customer, admin_client: ApiClient
) -> Actors:
    return Actors(client, customer, other_customer, admin_client)


@dataclass
class Tracked:
    """Catalogue records created during a test, deleted by the administrator afterwards."""

    admin: CatalogueAdminApi
    _created: list[tuple[str, str]] = field(default_factory=list)

    def from_response(self, kind: str, response: httpx.Response) -> None:
        """Remember what a creation request made, if it succeeded."""
        if response.status_code == 201:
            self._created.append((kind, str(response.json()["id"])))

    def cleanup(self) -> None:
        delete = {
            "product": self.admin.delete_product,
            "brand": self.admin.delete_brand,
            "category": self.admin.delete_category,
        }
        for kind, record_id in reversed(self._created):
            delete[kind](record_id)


@pytest.fixture
def tracked(admin_client: ApiClient) -> Iterator[Tracked]:
    records = Tracked(CatalogueAdminApi(admin_client))
    yield records
    records.cleanup()


@pytest.fixture(scope="session")
def admin_catalogue(admin_client: ApiClient) -> CatalogueAdminApi:
    return CatalogueAdminApi(admin_client)


@pytest.fixture(scope="session")
def product_template(all_products: list[Product]) -> dict[str, str]:
    """Ids a new product can reuse: an existing brand, category and image."""
    sample = all_products[0]
    assert sample.product_image is not None
    return {
        "category_id": sample.category.id,
        "brand_id": sample.brand.id,
        "image_id": sample.product_image.id,
    }


@pytest.fixture(scope="session")
def catalogue_reader(catalogue: CatalogueApi) -> CatalogueApi:
    return catalogue

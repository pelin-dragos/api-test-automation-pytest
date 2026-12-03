"""Fixtures for tests that talk to a running Toolshop.

Scopes are chosen on purpose:
- `settings`, `client` and `admin_client` are session-wide: they are stateless or renew their own
  token (`TokenAuth`), so one instance serves the whole run.
- `registered_user` and `user_client` are per test: every test gets its own user, so tests never
  share state and can run in parallel.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import allure
import httpx
import pytest

from toolshop_api_tests.auth import TokenAuth
from toolshop_api_tests.carts import CartApi
from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.client import EXCHANGE_LISTENERS, ApiClient
from toolshop_api_tests.config import Settings, load_settings
from toolshop_api_tests.contact import ContactApi
from toolshop_api_tests.conventions import CaseMetadata, find_violations
from toolshop_api_tests.factories import build_registration
from toolshop_api_tests.invoices import InvoiceApi, PaymentApi
from toolshop_api_tests.mailbox import MailCatcher
from toolshop_api_tests.models import Product, RegisteredUser
from toolshop_api_tests.reporting import exchange_attachments, step_title
from toolshop_api_tests.users import UserApi, delete_user, register_user

API_TESTS_DIR = Path(__file__).parent


def _marker_argument(item: pytest.Item, name: str) -> str | None:
    marker = item.get_closest_marker(name)
    if marker is None or not marker.args:
        return None
    return str(marker.args[0])


def _quarantine(item: pytest.Item) -> tuple[str | None, str | None]:
    marker = item.get_closest_marker("quarantine")
    if marker is None:
        return None, None
    issue = str(marker.args[0]) if marker.args else None
    reason = marker.kwargs.get("reason")
    return issue, str(reason) if reason else None


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Enforce the test conventions, then apply the quarantine policy.

    A test without a valid case ID, risk level, defect reference or quarantine record stops the
    run. Quarantined tests still run, but a failure no longer fails the build (it is reported as
    an expected failure with the tracking issue in the reason).
    """
    api_items = [i for i in items if API_TESTS_DIR in Path(str(i.path)).parents]
    cases: dict[str, CaseMetadata] = {}
    for item in api_items:
        test = item.nodeid.split("[")[0]  # parametrized variants share one case
        issue, reason = _quarantine(item)
        cases[test] = CaseMetadata(
            test,
            _marker_argument(item, "case"),
            _marker_argument(item, "risk"),
            xfail=item.get_closest_marker("xfail") is not None,
            defect=_marker_argument(item, "defect"),
            quarantined=item.get_closest_marker("quarantine") is not None,
            quarantine_issue=issue,
            quarantine_reason=reason,
        )
    violations = find_violations(list(cases.values()))
    if violations:
        raise pytest.UsageError(
            "Test conventions violated:" + "".join(f"\n{line}" for line in violations)
        )

    for item in api_items:
        issue, reason = _quarantine(item)
        if issue is not None:
            item.add_marker(
                pytest.mark.xfail(strict=False, reason=f"QUARANTINED {issue}: {reason}")
            )


# --- reports -------------------------------------------------------------------------------

_SEVERITY = {
    "high": allure.severity_level.CRITICAL,
    "medium": allure.severity_level.NORMAL,
    "low": allure.severity_level.MINOR,
}


def _report_exchange(response: httpx.Response) -> None:
    """Show one HTTP exchange as a report step with the (masked) request and response."""
    with allure.step(step_title(response)):
        for attachment in exchange_attachments(response):
            allure.attach(
                attachment.text, name=attachment.name, attachment_type=allure.attachment_type.JSON
            )


@pytest.fixture(scope="session", autouse=True)
def report_http_exchanges() -> Iterator[None]:
    EXCHANGE_LISTENERS.append(_report_exchange)
    yield
    EXCHANGE_LISTENERS.remove(_report_exchange)


@pytest.fixture(autouse=True)
def describe_test_in_report(request: pytest.FixtureRequest) -> None:
    """Label each test in the report with its area, severity (from the risk) and IDs."""
    node = request.node
    area = Path(str(node.path)).parent.name
    allure.dynamic.feature(area if area != "api" else "core")
    risk = _marker_argument(node, "risk")
    if risk in _SEVERITY:
        allure.dynamic.severity(_SEVERITY[risk])
    tags = [t for t in (_marker_argument(node, "case"), _marker_argument(node, "defect")) if t]
    if node.get_closest_marker("negative"):
        tags.append("negative")
    if tags:
        allure.dynamic.tag(*tags)


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Read once per run. A missing admin login stops the run here with a clear message."""
    return load_settings()


@pytest.fixture(scope="session")
def client(settings: Settings) -> Iterator[ApiClient]:
    """Anonymous client, shared by the whole run.

    Session scope is safe because the client keeps no per-test state, and it saves opening a new
    connection pool for each of the hundreds of tests.
    """
    with ApiClient(settings.base_url, timeout_seconds=settings.request_timeout_seconds) as api:
        yield api


@pytest.fixture(scope="session")
def catalogue(client: ApiClient) -> CatalogueApi:
    return CatalogueApi(client)


@pytest.fixture(scope="session")
def all_products(catalogue: CatalogueApi) -> list[Product]:
    """Every product of the default listing (rentals excluded), read-only."""
    return catalogue.all_products()


@pytest.fixture(scope="session")
def admin_client(settings: Settings) -> Iterator[ApiClient]:
    """Client logged in as the administrator; used for cleanup and admin-only checks.

    One login serves the whole run: `TokenAuth` renews the 5-minute token on its own.
    """
    auth = TokenAuth(settings.admin_email, settings.admin_password.get_secret_value())
    with ApiClient(
        settings.base_url, timeout_seconds=settings.request_timeout_seconds, auth=auth
    ) as api:
        yield api


@pytest.fixture
def registered_user(client: ApiClient, admin_client: ApiClient) -> Iterator[RegisteredUser]:
    """A fresh user, deleted after the test even if the test fails."""
    created = register_user(client, build_registration())
    try:
        yield created
    finally:
        # `finally` matters: a failing test must not leave users behind, or the database
        # fills with leftovers and later runs start from a different state.
        delete_user(admin_client, created.user.id)


@pytest.fixture
def user_client(settings: Settings, registered_user: RegisteredUser) -> Iterator[ApiClient]:
    """Client logged in as `registered_user`. Depends on it, so it gets its own fresh user."""
    credentials = registered_user.credentials
    auth = TokenAuth(credentials.email, credentials.password)
    with ApiClient(
        settings.base_url, timeout_seconds=settings.request_timeout_seconds, auth=auth
    ) as api:
        yield api


@pytest.fixture(scope="session")
def mailbox(settings: Settings) -> Iterator[MailCatcher]:
    """The test mail server, for checking what the application e-mails."""
    with MailCatcher(settings.mailcatcher_url) as mail:
        yield mail


@dataclass
class Customer:
    """A registered customer with a logged-in client and the operations they can use."""

    registered: RegisteredUser
    client: ApiClient
    account: UserApi
    contact: ContactApi
    invoices: InvoiceApi

    @property
    def id(self) -> str:
        return self.registered.user.id

    @property
    def email(self) -> str:
        return self.registered.credentials.email

    @property
    def password(self) -> str:
        return self.registered.credentials.password


class CustomerFactory(Protocol):
    def __call__(self) -> Customer: ...


@pytest.fixture
def make_customer(
    settings: Settings, client: ApiClient, admin_client: ApiClient
) -> Iterator[CustomerFactory]:
    """Registers customers for one test and deletes them afterwards.

    A customer who has an invoice cannot be deleted (the API answers 409), so cleanup tolerates
    that. Such customers have unique e-mail addresses and vanish when the test database is reset.
    """
    created: list[Customer] = []

    def factory() -> Customer:
        registered = register_user(client, build_registration())
        auth = TokenAuth(registered.credentials.email, registered.credentials.password)
        api = ApiClient(
            settings.base_url, timeout_seconds=settings.request_timeout_seconds, auth=auth
        )
        customer = Customer(registered, api, UserApi(api), ContactApi(api), InvoiceApi(api))
        created.append(customer)
        return customer

    yield factory

    for customer in created:
        customer.client.close()
        delete_user(admin_client, customer.id, allow_in_use=True)


@pytest.fixture
def customer(make_customer: CustomerFactory) -> Customer:
    return make_customer()


@pytest.fixture
def other_customer(make_customer: CustomerFactory) -> Customer:
    return make_customer()


@pytest.fixture(scope="session")
def anonymous_account(client: ApiClient) -> UserApi:
    return UserApi(client)


@pytest.fixture(scope="session")
def anonymous_contact(client: ApiClient) -> ContactApi:
    return ContactApi(client)


@pytest.fixture(scope="session")
def admin_account(admin_client: ApiClient) -> UserApi:
    return UserApi(admin_client)


@pytest.fixture(scope="session")
def admin_contact(admin_client: ApiClient) -> ContactApi:
    return ContactApi(admin_client)


ECO_RATINGS = {"A", "B"}


@dataclass(frozen=True)
class ProductPool:
    """Products with the properties the shopping rules depend on, picked from the catalogue."""

    ordinary: Product  # regular, not eco-friendly, no special rule
    other: Product  # a second one, for carts with two lines
    eco: Product  # CO2 rating A or B
    rental: Product
    thor: Product  # "Thor Hammer": at most one per cart
    location_offer: Product  # is_location_offer is true
    not_location_offer: Product  # is_location_offer is false


@pytest.fixture(scope="session")
def carts(client: ApiClient) -> CartApi:
    return CartApi(client)


@pytest.fixture(scope="session")
def payments(client: ApiClient) -> PaymentApi:
    return PaymentApi(client)


@pytest.fixture(scope="session")
def pool(all_products: list[Product], catalogue: CatalogueApi) -> ProductPool:
    regular = [product for product in all_products if product.name != "Thor Hammer"]
    ordinary = [product for product in regular if product.co2_rating not in ECO_RATINGS]
    return ProductPool(
        ordinary=ordinary[0],
        other=ordinary[1],
        eco=next(product for product in regular if product.co2_rating in ECO_RATINGS),
        rental=catalogue.all_products(is_rental="true")[0],
        thor=next(product for product in all_products if product.name == "Thor Hammer"),
        location_offer=next(p for p in ordinary if p.is_location_offer),
        not_location_offer=next(p for p in ordinary if not p.is_location_offer),
    )


class CartFactory:
    """Creates carts for one test and deletes them afterwards."""

    def __init__(self, carts: CartApi) -> None:
        self._carts = carts
        self._created: list[str] = []

    def __call__(
        self, *lines: tuple[Product, int], lat: float | None = None, lng: float | None = None
    ) -> str:
        cart_id = self._carts.create(lat=lat, lng=lng)
        self._created.append(cart_id)
        self._carts.fill(cart_id, [(product.id, quantity) for product, quantity in lines])
        return cart_id

    def cleanup(self) -> None:
        for cart_id in self._created:
            self._carts.delete(cart_id)  # a test may have deleted it already; ignore the answer


@pytest.fixture
def make_cart(carts: CartApi) -> Iterator[CartFactory]:
    factory = CartFactory(carts)
    yield factory
    factory.cleanup()

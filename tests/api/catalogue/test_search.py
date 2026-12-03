"""Text search: `GET /products/search?q=...`."""

from __future__ import annotations

import pytest

from toolshop_api_tests.catalogue import CatalogueApi
from toolshop_api_tests.models import Product, ProductPage

pytestmark = pytest.mark.regression

TERMS = ["hammer", "drill", "screw", "saw"]


def mentions(product: Product, term: str) -> bool:
    text = f"{product.name} {product.description or ''}".casefold()
    return term.casefold() in text


def search_everything(catalogue: CatalogueApi, query: str) -> list[Product]:
    first = catalogue.search_page(query)
    products = list(first.data)
    for page_number in range(2, first.last_page + 1):
        products.extend(catalogue.search_page(query, page=page_number).data)
    return products


@pytest.mark.case("SRC-001")
@pytest.mark.risk("high")
@pytest.mark.parametrize("term", TERMS)
def test_every_result_mentions_the_search_term(catalogue: CatalogueApi, term: str) -> None:
    results = search_everything(catalogue, term)

    assert results
    assert all(mentions(product, term) for product in results)


@pytest.mark.case("SRC-002")
@pytest.mark.risk("high")
@pytest.mark.parametrize("term", TERMS)
def test_search_finds_every_product_whose_name_contains_the_term(
    catalogue: CatalogueApi, all_products: list[Product], term: str
) -> None:
    expected = {p.id for p in all_products if term in p.name.casefold()}

    found = {p.id for p in search_everything(catalogue, term)}

    assert expected, f"no product name contains {term!r}; pick another term"
    assert expected <= found


@pytest.mark.case("SRC-003")
@pytest.mark.smoke
@pytest.mark.risk("medium")
def test_search_ignores_letter_case(catalogue: CatalogueApi) -> None:
    results = {
        variant: {p.id for p in search_everything(catalogue, variant)}
        for variant in ("hammer", "HAMMER", "Hammer")
    }

    assert results["hammer"]
    assert results["HAMMER"] == results["hammer"] == results["Hammer"]


@pytest.mark.case("SRC-004")
@pytest.mark.risk("high")
@pytest.mark.parametrize("fragment", ["ham", "ammer", "mmer", "rench", "ench", "ood"])
def test_a_fragment_of_a_word_finds_the_products_containing_it(
    catalogue: CatalogueApi, fragment: str
) -> None:
    # Regression check for DEF-001 (search missing words that contain the term). It does not
    # reproduce on the pinned Toolshop version, so this runs as a normal test.
    results = search_everything(catalogue, fragment)

    assert results
    assert all(mentions(product, fragment) for product in results)


@pytest.mark.case("SRC-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
def test_a_term_that_matches_nothing_returns_an_empty_page(catalogue: CatalogueApi) -> None:
    page = catalogue.search_page("zzzzqq")

    assert page.data == []
    assert page.total == 0


@pytest.mark.case("SRC-006")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    "hostile_input",
    ["'", '"; DROP TABLE products; --', "<script>alert(1)</script>", "a" * 300, "\\"],
    ids=["quote", "sql-injection", "script-tag", "very-long", "backslash"],
)
def test_unusual_input_never_causes_a_server_error(
    catalogue: CatalogueApi, hostile_input: str
) -> None:
    response = catalogue.search(hostile_input)

    assert response.status_code < 500
    assert isinstance(response.json()["data"], list)


@pytest.mark.case("SRC-007")
@pytest.mark.risk("low")
def test_several_words_are_matched_as_one_phrase(catalogue: CatalogueApi) -> None:
    # Observed behaviour: "hammer pliers" does not mean "hammer OR pliers".
    page = catalogue.search_page("hammer pliers")

    assert page.total == 0


@pytest.mark.case("SRC-008")
@pytest.mark.risk("medium")
def test_search_results_paginate_without_gaps_or_repeats(catalogue: CatalogueApi) -> None:
    first = catalogue.search_page("e")
    assert first.last_page > 1, "pick a broader term so the results span several pages"

    ids = [product.id for product in search_everything(catalogue, "e")]

    assert len(ids) == first.total
    assert len(set(ids)) == first.total


@pytest.mark.case("SRC-009")
@pytest.mark.risk("low")
@pytest.mark.negative
def test_a_search_page_past_the_end_is_empty(catalogue: CatalogueApi) -> None:
    first = catalogue.search_page("hammer")

    page = catalogue.search_page("hammer", page=first.last_page + 1)

    assert page.data == []
    assert page.total == first.total


@pytest.mark.case("SRC-010")
@pytest.mark.risk("low")
def test_searching_for_nothing_covers_the_catalogue_including_rentals(
    catalogue: CatalogueApi, all_products: list[Product]
) -> None:
    # Observed behaviour: the default listing hides rentals, search does not.
    rentals = catalogue.products_page(is_rental="true").total

    page: ProductPage = catalogue.search_page("")

    assert page.total == len(all_products) + rentals


@pytest.mark.case("SRC-011")
@pytest.mark.risk("low")
@pytest.mark.negative
@pytest.mark.defect("DEF-021")
@pytest.mark.xfail(
    strict=True, reason="DEF-021 (candidate): % and _ are treated as SQL wildcards, not text"
)
@pytest.mark.parametrize("symbol", ["%", "_"])
def test_wildcard_characters_are_searched_as_plain_text(
    catalogue: CatalogueApi, symbol: str
) -> None:
    page = catalogue.search_page(symbol)

    assert page.total == 0

"""Payment validation: `POST /payment/check` for each payment method.

The endpoint only validates the details; it moves no money.
"""

from __future__ import annotations

import pytest

from toolshop_api_tests.invoices import PAYMENT_DETAILS, PaymentApi

pytestmark = pytest.mark.regression

SUCCESS_MESSAGE = "Payment was successful"
CARD = PAYMENT_DETAILS["credit-card"]
BANK = PAYMENT_DETAILS["bank-transfer"]
GIFT = PAYMENT_DETAILS["gift-card"]


def with_field(details: dict[str, object], field: str, value: object) -> dict[str, object]:
    return {**details, field: value}


def without_field(details: dict[str, object], field: str) -> dict[str, object]:
    return {key: value for key, value in details.items() if key != field}


def assert_rejected_for(
    response_field: str, payments: PaymentApi, method: str, details: object
) -> None:
    response = payments.check({"payment_method": method, "payment_details": details})

    assert response.status_code == 422
    assert f"payment_details.{response_field}" in response.json()["errors"]


@pytest.mark.case("PAY-001")
@pytest.mark.smoke
@pytest.mark.risk("high")
@pytest.mark.parametrize("method", list(PAYMENT_DETAILS))
def test_valid_details_are_accepted_for_every_payment_method(
    payments: PaymentApi, method: str
) -> None:
    response = payments.check_method(method)

    assert response.status_code == 200
    assert response.json()["message"] == SUCCESS_MESSAGE


@pytest.mark.case("PAY-002")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize(
    "number",
    [
        "1234",
        "1111222233334444",
        "1111-2222-3333-444",
        "1111-2222-3333-444a",
        "1111 2222 3333 4444",
    ],
    ids=["too-short", "no-dashes", "last-group-short", "letter", "spaces"],
)
def test_a_credit_card_number_must_be_four_groups_of_four_digits(
    payments: PaymentApi, number: str
) -> None:
    assert_rejected_for(
        "credit_card_number",
        payments,
        "credit-card",
        with_field(CARD, "credit_card_number", number),
    )


@pytest.mark.case("PAY-003")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("expiry", ["01/2020", "2035-12", "13/2035", "12/35"])
def test_an_expired_or_malformed_expiration_date_is_rejected(
    payments: PaymentApi, expiry: str
) -> None:
    assert_rejected_for(
        "expiration_date", payments, "credit-card", with_field(CARD, "expiration_date", expiry)
    )


@pytest.mark.case("PAY-004")
@pytest.mark.risk("medium")
@pytest.mark.parametrize("cvv", ["123", "1234"])
def test_a_cvv_of_three_or_four_digits_is_accepted(payments: PaymentApi, cvv: str) -> None:
    response = payments.check_method("credit-card", with_field(CARD, "cvv", cvv))

    assert response.status_code == 200


@pytest.mark.case("PAY-005")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("cvv", ["12", "12345", "abc", "12a"])
def test_a_cvv_that_is_not_three_or_four_digits_is_rejected(payments: PaymentApi, cvv: str) -> None:
    assert_rejected_for("cvv", payments, "credit-card", with_field(CARD, "cvv", cvv))


@pytest.mark.case("PAY-006")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("name", ["J4ne", "Jane-Doe", "Jane_Doe", ""])
def test_a_card_holder_name_may_only_contain_letters_and_spaces(
    payments: PaymentApi, name: str
) -> None:
    assert_rejected_for(
        "card_holder_name", payments, "credit-card", with_field(CARD, "card_holder_name", name)
    )


@pytest.mark.case("PAY-007")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("field", list(CARD))
def test_every_credit_card_field_is_required(payments: PaymentApi, field: str) -> None:
    assert_rejected_for(field, payments, "credit-card", without_field(CARD, field))


@pytest.mark.case("PAY-008")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.parametrize("field", list(BANK))
def test_every_bank_transfer_field_is_required(payments: PaymentApi, field: str) -> None:
    assert_rejected_for(field, payments, "bank-transfer", without_field(BANK, field))


@pytest.mark.case("PAY-009")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize(
    ("field", "value"),
    [("bank_name", "ING 2"), ("account_number", "12ab"), ("account_name", "Jane @ Doe")],
)
def test_bank_transfer_details_with_forbidden_characters_are_rejected(
    payments: PaymentApi, field: str, value: str
) -> None:
    assert_rejected_for(field, payments, "bank-transfer", with_field(BANK, field, value))


@pytest.mark.case("PAY-010")
@pytest.mark.risk("medium")
@pytest.mark.parametrize("installments", [6, "12", 1.5])
def test_numeric_monthly_installments_are_accepted(
    payments: PaymentApi, installments: object
) -> None:
    response = payments.check_method("buy-now-pay-later", {"monthly_installments": installments})

    assert response.status_code == 200


@pytest.mark.case("PAY-011")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("details", [{"monthly_installments": "x"}, {}], ids=["text", "missing"])
def test_monthly_installments_must_be_a_number(
    payments: PaymentApi, details: dict[str, object]
) -> None:
    assert_rejected_for("monthly_installments", payments, "buy-now-pay-later", details)


@pytest.mark.case("PAY-012")
@pytest.mark.risk("medium")
@pytest.mark.negative
@pytest.mark.parametrize("field", list(GIFT))
def test_both_gift_card_fields_are_required(payments: PaymentApi, field: str) -> None:
    assert_rejected_for(field, payments, "gift-card", without_field(GIFT, field))


@pytest.mark.case("PAY-013")
@pytest.mark.risk("low")
@pytest.mark.negative
@pytest.mark.parametrize("field", list(GIFT))
def test_gift_card_codes_may_only_contain_letters_and_digits(
    payments: PaymentApi, field: str
) -> None:
    assert_rejected_for(field, payments, "gift-card", with_field(GIFT, field, "AB-12"))


@pytest.mark.case("PAY-014")
@pytest.mark.risk("low")
def test_cash_on_delivery_needs_no_details(payments: PaymentApi) -> None:
    response = payments.check({"payment_method": "cash-on-delivery", "payment_details": {}})

    assert response.status_code == 200


@pytest.mark.case("PAY-015")
@pytest.mark.risk("high")
@pytest.mark.negative
@pytest.mark.defect("DEF-009")
@pytest.mark.xfail(
    strict=True, reason="DEF-009: an unknown or missing payment method is reported as successful"
)
@pytest.mark.parametrize(
    "body",
    [{"payment_method": "bitcoin", "payment_details": {}}, {}],
    ids=["unknown-method", "no-method"],
)
def test_an_unknown_or_missing_payment_method_is_rejected(
    payments: PaymentApi, body: dict[str, object]
) -> None:
    response = payments.check(body)

    assert 400 <= response.status_code < 500

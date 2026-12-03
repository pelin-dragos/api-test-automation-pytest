import pytest

from toolshop_api_tests.selection import Selection


def test_an_empty_selection_wants_everything() -> None:
    selection = Selection.parse(None, None, None)

    assert selection.is_empty
    assert selection.matches("CRT-001", "high", None)
    assert selection.matches(None, None, None)


@pytest.mark.parametrize(
    ("option", "expected"),
    [("CRT-001", True), ("crt-001", True), ("CRT-001, CRT-002", True), ("CRT-003", False)],
)
def test_cases_are_matched_by_id_ignoring_case_and_spaces(option: str, expected: bool) -> None:
    assert Selection.parse(option, None, None).matches("CRT-001", "high", None) is expected


def test_risk_and_defect_filters_work_the_same_way() -> None:
    selection = Selection.parse(None, "HIGH,medium", "DEF-007")

    assert selection.matches("X-001", "high", "DEF-007")
    assert selection.matches("X-001", "medium", "DEF-007")
    assert not selection.matches("X-001", "low", "DEF-007")
    assert not selection.matches("X-001", "high", "DEF-008")
    assert not selection.matches("X-001", "high", None)


def test_the_filters_combine_with_and() -> None:
    selection = Selection.parse("CRT-001", "low", None)

    assert not selection.matches("CRT-001", "high", None)
    assert not selection.matches("CRT-002", "low", None)
    assert selection.matches("CRT-001", "low", None)


def test_blank_parts_are_ignored() -> None:
    assert Selection.parse(" , ,", None, None).is_empty

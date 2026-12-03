import pytest

from toolshop_api_tests.conventions import CaseMetadata, find_violations


def make_case(
    test: str = "t::a",
    case_id: str | None = "CAT-001",
    risk: str | None = "high",
    *,
    xfail: bool = False,
    defect: str | None = None,
    quarantine: tuple[str | None, str | None] | None = None,
) -> CaseMetadata:
    issue, reason = quarantine or (None, None)
    return CaseMetadata(
        test,
        case_id,
        risk,
        xfail=xfail,
        defect=defect,
        quarantined=quarantine is not None,
        quarantine_issue=issue,
        quarantine_reason=reason,
    )


def test_compliant_tests_have_no_violations() -> None:
    cases = [make_case("t::a", "CAT-001", "high"), make_case("t::b", "AUTH-002", "low")]

    assert find_violations(cases) == []


def test_missing_case_id_is_reported() -> None:
    assert find_violations([make_case(case_id=None)]) == ["t::a: missing @pytest.mark.case(...)"]


@pytest.mark.parametrize("bad_id", ["cat-001", "CAT-1", "C-001", "CATALOG-001", "CAT001", ""])
def test_malformed_case_id_is_reported(bad_id: str) -> None:
    violations = find_violations([make_case(case_id=bad_id)])

    assert len(violations) == 1
    assert "does not look like" in violations[0]


def test_duplicate_case_id_names_the_first_test_that_uses_it() -> None:
    cases = [make_case("t::a", "CAT-001"), make_case("t::b", "CAT-001")]

    assert find_violations(cases) == ["t::b: case ID CAT-001 is already used by t::a"]


def test_missing_risk_is_reported() -> None:
    assert find_violations([make_case(risk=None)]) == ["t::a: missing @pytest.mark.risk(...)"]


def test_unknown_risk_is_reported() -> None:
    violations = find_violations([make_case(risk="critical")])

    assert len(violations) == 1
    assert "must be one of" in violations[0]


def test_every_broken_rule_of_every_test_is_reported() -> None:
    cases = [make_case("t::a", None, None), make_case("t::b", "bad", "huge")]

    assert len(find_violations(cases)) == 4


def test_xfail_without_a_defect_id_is_reported() -> None:
    assert find_violations([make_case(xfail=True)]) == [
        "t::a: xfail needs @pytest.mark.defect('DEF-nnn')"
    ]


def test_xfail_with_a_defect_id_is_accepted() -> None:
    assert find_violations([make_case(xfail=True, defect="DEF-007")]) == []


@pytest.mark.parametrize("bad_defect", ["DEF-7", "def-007", "BUG-007", ""])
def test_malformed_defect_id_is_reported(bad_defect: str) -> None:
    violations = find_violations([make_case(defect=bad_defect)])

    assert len(violations) == 1
    assert "defect ID" in violations[0]


def test_a_quarantined_test_with_an_issue_and_a_reason_is_accepted() -> None:
    assert find_violations([make_case(quarantine=("FLAKY-001", "fails 1 run in 10"))]) == []


@pytest.mark.parametrize("issue", [None, "", "flaky", "FLAKY"])
def test_a_quarantine_without_a_valid_tracking_issue_is_reported(issue: str | None) -> None:
    violations = find_violations([make_case(quarantine=(issue, "a reason"))])

    assert violations == ["t::a: quarantine needs a tracking issue such as 'FLAKY-001'"]


def test_a_quarantine_without_a_reason_is_reported() -> None:
    violations = find_violations([make_case(quarantine=("FLAKY-001", None))])

    assert violations == ["t::a: quarantine needs reason='...'"]


def test_the_quarantine_is_capped() -> None:
    cases = [
        make_case(f"t::{n}", f"CAT-00{n}", quarantine=(f"FLAKY-00{n}", "reason"))
        for n in range(1, 5)
    ]

    violations = find_violations(cases)

    assert len(violations) == 1
    assert "4 tests are quarantined, more than the allowed 3" in violations[0]

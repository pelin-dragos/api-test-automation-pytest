"""Rules every API test must follow, checked at collection time.

Each API test carries two markers:

    @pytest.mark.case("CAT-001")   a unique, stable ID: 2-5 capital letters, a dash, 3 digits
    @pytest.mark.risk("high")      how bad it is if this behaviour breaks: low, medium or high

A test that is expected to fail because of a known defect (`xfail`) must also name it:

    @pytest.mark.xfail(strict=True, reason="what is wrong")
    @pytest.mark.defect("DEF-007")

A test that is unstable for a reason nobody has found yet may be quarantined: it still runs and
is still reported, but its failures stop blocking the build. This needs a tracking issue and a
reason, and the number of quarantined tests is capped (see `docs/flaky-test-policy.md`):

    @pytest.mark.quarantine("FLAKY-001", reason="fails about 1 run in 10 when two tests share X")

IDs let a failure in CI be traced to a test case, a requirement and a defect. The check lives
here, as plain functions, so it can be unit-tested; `tests/api/conftest.py` only wires it to pytest.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

RISK_LEVELS = ("low", "medium", "high")
_CASE_ID = re.compile(r"^[A-Z]{2,5}-\d{3}$")
_DEFECT_ID = re.compile(r"^DEF-\d{3}$")
_ISSUE_ID = re.compile(r"^[A-Z]{2,6}-\d{1,4}$")

#: The most tests that may be quarantined at the same time. A growing quarantine is a failing
#: policy, so exceeding the cap stops the run.
MAX_QUARANTINED = 3


@dataclass(frozen=True)
class CaseMetadata:
    """What the markers say about one test function (parametrized variants count once)."""

    test: str
    case_id: str | None
    risk: str | None
    xfail: bool = False
    defect: str | None = None
    quarantined: bool = False
    quarantine_issue: str | None = None
    quarantine_reason: str | None = None


def find_violations(cases: Sequence[CaseMetadata]) -> list[str]:
    """Return one readable message per broken rule; an empty list means all tests comply."""
    violations: list[str] = []
    first_test_by_id: dict[str, str] = {}

    for case in cases:
        if case.case_id is None:
            violations.append(f"{case.test}: missing @pytest.mark.case(...)")
        elif not _CASE_ID.match(case.case_id):
            violations.append(f"{case.test}: case ID {case.case_id!r} does not look like 'CAT-001'")
        elif case.case_id in first_test_by_id:
            violations.append(
                f"{case.test}: case ID {case.case_id} is already used by "
                f"{first_test_by_id[case.case_id]}"
            )
        else:
            first_test_by_id[case.case_id] = case.test

        if case.risk is None:
            violations.append(f"{case.test}: missing @pytest.mark.risk(...)")
        elif case.risk not in RISK_LEVELS:
            violations.append(f"{case.test}: risk {case.risk!r} must be one of {RISK_LEVELS}")

        if case.defect is not None and not _DEFECT_ID.match(case.defect):
            violations.append(
                f"{case.test}: defect ID {case.defect!r} does not look like 'DEF-007'"
            )
        elif case.xfail and case.defect is None:
            violations.append(f"{case.test}: xfail needs @pytest.mark.defect('DEF-nnn')")

        if case.quarantined:
            if case.quarantine_issue is None or not _ISSUE_ID.match(case.quarantine_issue):
                violations.append(
                    f"{case.test}: quarantine needs a tracking issue such as 'FLAKY-001'"
                )
            if not case.quarantine_reason:
                violations.append(f"{case.test}: quarantine needs reason='...'")

    quarantined = [case.test for case in cases if case.quarantined]
    if len(quarantined) > MAX_QUARANTINED:
        violations.append(
            f"{len(quarantined)} tests are quarantined, more than the allowed {MAX_QUARANTINED}: "
            + ", ".join(quarantined)
        )

    return violations

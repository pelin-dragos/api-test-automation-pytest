"""Check that `docs/defects.md` and the tests describe the same defects.

    uv run python scripts/check_defects.py

Three rules, so the register cannot drift away from the code:

1. Every defect ID used in a `@pytest.mark.defect(...)` marker is listed in the register.
2. Every defect in the register names at least one test, and each named test really carries
   that defect's marker.
3. Every test that carries a defect marker is named in that defect's row.

Exit code 0 when all hold, 1 otherwise (with one line per problem).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs" / "defects.md"
ROW = re.compile(r"^\|\s*(DEF-\d{3})\s*\|[^|]*\|[^|]*\|[^|]*\|\s*([^|]*?)\s*\|\s*$")


class Collector:
    def __init__(self) -> None:
        self.items: list[pytest.Item] = []

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.items = list(session.items)


def defects_by_test() -> dict[str, set[str]]:
    """Map case ID -> defect IDs, from the markers on the API tests."""
    collector = Collector()
    pytest.main(["--collect-only", "-q", str(ROOT / "tests" / "api")], plugins=[collector])
    found: dict[str, set[str]] = {}
    for item in collector.items:
        case = item.get_closest_marker("case")
        defect = item.get_closest_marker("defect")
        if case and defect and case.args and defect.args:
            found.setdefault(str(case.args[0]), set()).add(str(defect.args[0]))
    return found


def register() -> dict[str, list[str]]:
    """Map defect ID -> test IDs named in the register."""
    rows: dict[str, list[str]] = {}
    for line in REGISTER.read_text(encoding="utf-8").splitlines():
        match = ROW.match(line)
        if match:
            rows[match.group(1)] = re.findall(r"[A-Z]{2,5}-\d{3}", match.group(2))
    return rows


def main() -> int:
    marked = defects_by_test()
    rows = register()
    problems: list[str] = []

    used = {defect for defects in marked.values() for defect in defects}
    for defect in sorted(used - rows.keys()):
        problems.append(f"{defect} is used by a test but missing from docs/defects.md")

    for defect, tests in sorted(rows.items()):
        if not tests:
            problems.append(f"{defect} names no test in docs/defects.md")
        for case in tests:
            if defect not in marked.get(case, set()):
                problems.append(f"{defect}: test {case} does not carry @pytest.mark.defect")
        if defect not in used and tests:
            problems.append(f"{defect} is in the register but no test uses its marker")

    for case, defects in sorted(marked.items()):
        for defect in sorted(defects & rows.keys()):
            if case not in rows[defect]:
                problems.append(f"{case} carries {defect} but is not named in its register row")

    for problem in problems:
        print(problem)
    print(f"{len(rows)} defects in the register, {len(used)} used by tests.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

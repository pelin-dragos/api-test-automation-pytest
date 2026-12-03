"""Run the API tests in two phases and keep a JUnit report of each.

    uv run python scripts/run_api_tests.py --suite smoke
    uv run python scripts/run_api_tests.py --workers 4 --report-dir reports/run-1 --allure
    uv run python scripts/run_api_tests.py --suite shop -- --risk high

Phase 1 runs every selected test that only reads shared data, in parallel (`pytest-xdist`).
Phase 2 runs the selected tests marked `mutates_shared_data` (they briefly create or change
catalogue records) on their own, so no parallel test can see a half-changed catalogue. The exit
code is non-zero when either phase fails. Anything after `--` is passed on to pytest.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

NO_TESTS_COLLECTED = 5
API = "tests/api"


@dataclass(frozen=True)
class Suite:
    description: str
    path: str = API
    marker: str | None = None  # a pytest marker expression


SUITES: dict[str, Suite] = {
    "smoke": Suite("critical customer paths, run these first (about 20 tests)", marker="smoke"),
    "regression": Suite("the full functional suite", marker="regression"),
    "full": Suite("everything, including the smoke checks and the auth tests"),
    "negative": Suite("invalid input, missing permissions, expected failures", marker="negative"),
    "known-defects": Suite(
        "tests that document a known defect (expected failures)", marker="defect"
    ),
    "catalogue": Suite("products, search, sorting, filters", path=f"{API}/catalogue"),
    "shop": Suite("cart, payments, invoices and pricing", path=f"{API}/shop"),
    "accounts": Suite("registration, profile, sessions, passwords", path=f"{API}/accounts"),
    "contact": Suite("the contact form and support workflow", path=f"{API}/contact"),
    "security": Suite("access control, favourites, catalogue writes", path=f"{API}/security"),
}


def pytest_phase(path: str, marker: str, arguments: list[str]) -> int:
    command = [sys.executable, "-m", "pytest", path, "-p", "no:cacheprovider", "-m", marker]
    command += arguments
    print("+", " ".join(command[2:]), flush=True)
    code = subprocess.run(command, check=False).returncode
    return 0 if code == NO_TESTS_COLLECTED else code


def phase_marker(suite: Suite, *, shared_data: bool) -> str:
    own = "mutates_shared_data" if shared_data else "not mutates_shared_data"
    return f"({suite.marker}) and {own}" if suite.marker else own


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--suite", choices=sorted(SUITES), default="full")
    parser.add_argument("--list-suites", action="store_true", help="show the suites and exit")
    parser.add_argument("--workers", type=int, default=4, help="parallel workers; 0 = no xdist")
    parser.add_argument("--report-dir", type=Path, default=Path("reports/latest"))
    parser.add_argument("--allure", action="store_true", help="also write Allure results")
    parser.add_argument("pytest_args", nargs="*", help="extra pytest arguments, after --")
    options = parser.parse_args()

    if options.list_suites:
        for name, suite in SUITES.items():
            print(f"{name:14} {suite.description}")
        return 0

    suite = SUITES[options.suite]
    options.report_dir.mkdir(parents=True, exist_ok=True)
    allure = [f"--alluredir={options.report_dir / 'allure-results'}"] if options.allure else []
    parallel = ["-n", str(options.workers)] if options.workers > 0 else []

    first = pytest_phase(
        suite.path,
        phase_marker(suite, shared_data=False),
        [
            *parallel,
            f"--junitxml={options.report_dir / 'junit-parallel.xml'}",
            *allure,
            *options.pytest_args,
        ],
    )
    second = pytest_phase(
        suite.path,
        phase_marker(suite, shared_data=True),
        [
            f"--junitxml={options.report_dir / 'junit-serial.xml'}",
            *allure,
            *options.pytest_args,
        ],
    )
    return max(first, second)


if __name__ == "__main__":
    sys.exit(main())

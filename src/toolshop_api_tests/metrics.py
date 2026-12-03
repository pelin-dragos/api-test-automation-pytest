"""Numbers about a test run, read from the JUnit XML files pytest writes.

Used to answer three questions with measurements instead of impressions: how long does the suite
take, which tests and areas are slowest, and are any tests unstable (a different outcome in
repeated runs of the same code against the same application).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

PASSED, FAILED, XFAILED, SKIPPED = "passed", "failed", "xfailed", "skipped"


@dataclass(frozen=True)
class TestResult:
    """One test (a parametrized variant counts on its own) in one run."""

    __test__ = False  # not a pytest test class, despite the name

    name: str
    package: str
    outcome: str
    seconds: float


@dataclass(frozen=True)
class Run:
    results: list[TestResult]
    wall_seconds: float  # elapsed time of the whole run, all phases added up


@dataclass(frozen=True)
class Summary:
    runs: int
    tests: int
    outcomes: dict[str, int]
    wall_seconds: list[float]
    slowest: list[TestResult]
    seconds_by_package: dict[str, float]
    flaky: list[str]

    @property
    def flaky_rate(self) -> float:
        return len(self.flaky) / self.tests if self.tests else 0.0


def _package(classname: str) -> str:
    parts = classname.split(".")
    return parts[2] if len(parts) > 3 and parts[:2] == ["tests", "api"] else "(top level)"


def _outcome(case: ET.Element) -> str:
    if case.find("failure") is not None or case.find("error") is not None:
        return FAILED
    skipped = case.find("skipped")
    if skipped is not None:
        return XFAILED if skipped.get("type") == "pytest.xfail" else SKIPPED
    return PASSED


def parse_junit(path: Path) -> tuple[list[TestResult], float]:
    """The test results in one JUnit file, and the elapsed time it reports."""
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    wall = sum(float(suite.get("time", 0)) for suite in suites)
    results = [
        TestResult(
            name=f"{case.get('classname', '')}::{case.get('name', '')}",
            package=_package(case.get("classname", "")),
            outcome=_outcome(case),
            seconds=float(case.get("time", 0)),
        )
        for case in root.iter("testcase")
    ]
    return results, wall


def load_run(directory: Path) -> Run:
    """A run is every JUnit file in a folder (the phases of one run write one file each)."""
    results: list[TestResult] = []
    wall = 0.0
    for path in sorted(directory.glob("*.xml")):
        part, seconds = parse_junit(path)
        results.extend(part)
        wall += seconds
    return Run(results, wall)


def summarize(runs: Sequence[Run], *, slowest_count: int = 10) -> Summary:
    first = runs[0]
    outcomes = Counter(result.outcome for result in first.results)

    seen: dict[str, set[str]] = defaultdict(set)
    for run in runs:
        for result in run.results:
            seen[result.name].add(result.outcome)
    flaky = sorted(name for name, results in seen.items() if len(results) > 1)

    by_package: dict[str, float] = defaultdict(float)
    for result in first.results:
        by_package[result.package] += result.seconds

    return Summary(
        runs=len(runs),
        tests=len(first.results),
        outcomes=dict(outcomes),
        wall_seconds=[run.wall_seconds for run in runs],
        slowest=sorted(first.results, key=lambda r: r.seconds, reverse=True)[:slowest_count],
        seconds_by_package=dict(sorted(by_package.items(), key=lambda kv: kv[1], reverse=True)),
        flaky=flaky,
    )


def render_markdown(summary: Summary) -> str:
    outcome_line = ", ".join(f"{count} {name}" for name, count in sorted(summary.outcomes.items()))
    wall = ", ".join(f"{seconds:.0f}s" for seconds in summary.wall_seconds)
    lines = [
        "# Test run metrics",
        "",
        f"- Runs compared: {summary.runs}",
        f"- Tests per run: {summary.tests} ({outcome_line})",
        f"- Wall-clock time per run: {wall}",
        f"- Unstable tests (different outcome between runs): {len(summary.flaky)}"
        f" ({summary.flaky_rate:.2%})",
        "",
        "## Time by area (sum of test durations, first run)",
        "",
        "| Area | Seconds |",
        "|---|---|",
        *[f"| {area} | {seconds:.1f} |" for area, seconds in summary.seconds_by_package.items()],
        "",
        "## Slowest tests (first run)",
        "",
        "| Test | Seconds |",
        "|---|---|",
        *[f"| `{result.name}` | {result.seconds:.1f} |" for result in summary.slowest],
    ]
    if summary.flaky:
        lines += ["", "## Unstable tests", "", *[f"- `{name}`" for name in summary.flaky]]
    return "\n".join([*lines, ""])

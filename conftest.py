"""Command-line options that choose API tests by what they mean.

    uv run pytest tests/api --case CRT-001,CRT-002
    uv run pytest tests/api --risk high
    uv run pytest tests/api --defect DEF-007

The options combine with AND and with the usual `-k`, `-m` and paths. Selecting nothing that
exists is an error, so a typo in an ID never looks like a green run.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from toolshop_api_tests.selection import Selection

API_TESTS_DIR = Path(__file__).parent / "tests" / "api"


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("toolshop", "Choose API tests by meaning")
    group.addoption("--case", help="comma-separated case IDs, for example CRT-001,INV-001")
    group.addoption("--risk", help="comma-separated risk levels: low, medium, high")
    group.addoption("--defect", help="comma-separated defect IDs, for example DEF-007")


def _argument(item: pytest.Item, name: str) -> str | None:
    marker = item.get_closest_marker(name)
    return str(marker.args[0]) if marker is not None and marker.args else None


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Deselect the tests that do not match the options (runs after the convention checks)."""
    selection = Selection.parse(
        config.getoption("--case"), config.getoption("--risk"), config.getoption("--defect")
    )
    if selection.is_empty:
        return
    kept: list[pytest.Item] = []
    deselected: list[pytest.Item] = []
    for item in items:
        in_api = API_TESTS_DIR in Path(str(item.path)).parents
        wanted = in_api and selection.matches(
            _argument(item, "case"), _argument(item, "risk"), _argument(item, "defect")
        )
        (kept if wanted else deselected).append(item)
    if not kept and not config.getoption("collectonly"):
        raise pytest.UsageError(
            f"No API test matches the selection: cases={sorted(selection.cases)}, "
            f"risks={sorted(selection.risks)}, defects={sorted(selection.defects)}"
        )
    items[:] = kept
    config.hook.pytest_deselected(items=deselected)

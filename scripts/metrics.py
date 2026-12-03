"""Summarise test runs from their JUnit reports.

    uv run python scripts/metrics.py reports/run-1 [reports/run-2 ...] [--markdown out.md]

Each argument is the report folder of one run (see `scripts/run_api_tests.py`). With two or more
runs it also reports the tests whose outcome changed between runs, which is how unstable tests
are found.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from toolshop_api_tests.metrics import load_run, render_markdown, summarize


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run_dirs", nargs="+", type=Path)
    parser.add_argument("--markdown", type=Path, help="also write the report to this file")
    options = parser.parse_args()

    summary = summarize([load_run(directory) for directory in options.run_dirs])
    report = render_markdown(summary)
    print(report)
    if options.markdown:
        options.markdown.write_text(report, encoding="utf-8")
    return 1 if summary.flaky else 0


if __name__ == "__main__":
    sys.exit(main())

"""Choosing tests by their case ID, risk or defect.

pytest's `-m` only looks at marker *names*, so `-m 'risk("high")'` would silently select
everything. These helpers back the `--case`, `--risk` and `--defect` command-line options
defined in the root `conftest.py`, which are the supported way to pick tests by what they mean.
"""

from __future__ import annotations

from dataclasses import dataclass


def _split(value: str | None) -> frozenset[str]:
    if not value:
        return frozenset()
    return frozenset(part.strip().upper() for part in value.split(",") if part.strip())


@dataclass(frozen=True)
class Selection:
    """What the user asked for. An empty field means "any"; fields combine with AND."""

    cases: frozenset[str] = frozenset()
    risks: frozenset[str] = frozenset()
    defects: frozenset[str] = frozenset()

    @classmethod
    def parse(cls, case: str | None, risk: str | None, defect: str | None) -> Selection:
        """Build a selection from comma-separated option values, ignoring case."""
        return cls(_split(case), _split(risk), _split(defect))

    @property
    def is_empty(self) -> bool:
        return not (self.cases or self.risks or self.defects)

    def matches(self, case: str | None, risk: str | None, defect: str | None) -> bool:
        """Whether a test with these markers is wanted."""
        return (
            (not self.cases or (case or "").upper() in self.cases)
            and (not self.risks or (risk or "").upper() in self.risks)
            and (not self.defects or (defect or "").upper() in self.defects)
        )

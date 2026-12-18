"""Violation reported by a rule."""

import dataclasses as dc
from typing import (
    TYPE_CHECKING,
    override,
)

if TYPE_CHECKING:
    import pathlib


@dc.dataclass(slots=True, frozen=True)
class Violation:
    """Single violation found by a rule."""

    path: "pathlib.Path"
    """File the violation was found in."""

    line: int
    """One-based number of the offending line."""

    code: str
    """Code of the rule that reported the violation."""

    message: str
    """Description of the violation."""

    @override
    def __str__(self) -> str:
        """
        Render the violation for the report.

        Returns
        -------
        str
            Violation in ``path:line: [CODE] message`` form.

        """
        return f"{self.path}:{self.line}: [{self.code}] {self.message}"

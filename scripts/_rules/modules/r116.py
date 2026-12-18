"""Rule R116: a module docstring has no blank line before its closing quotes."""

import ast
from typing import (
    TYPE_CHECKING,
    override,
)

from scripts._rules.base_rule import (
    BaseRule,
)
from scripts._rules.violations import (
    Violation,
)

if TYPE_CHECKING:
    from collections.abc import (
        Iterator,
    )
    from typing import (
        ClassVar,
        Final,
    )

    from scripts._rules.sources import (
        SourceFile,
    )


_MIN_CLOSING_LINES: "Final[int]" = 2
"""Module docstring lines below which no blank line can precede the closing quotes."""


class R116(BaseRule):
    """Blank line before the closing quotes of a multi-line module docstring."""

    __slots__ = ()

    code: "ClassVar[str]" = "R116"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        raw = ast.get_docstring(file.tree, clean=False)

        if raw is None:
            return

        lines = raw.split("\n")

        if len(lines) < _MIN_CLOSING_LINES:
            return

        closing, previous = lines[-1], lines[-2]

        if closing.strip() or previous.strip():
            return

        yield Violation(
            path=file.path,
            line=file.tree.body[0].lineno + len(lines) - 2,
            code=self.code,
            message="module docstring must not end with a blank line",
        )

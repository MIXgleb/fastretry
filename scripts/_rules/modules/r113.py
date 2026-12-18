"""Rule R113: ``from`` imports are wrapped in parentheses."""

import ast
import re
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


_IMPORT_LINE: "Final[re.Pattern[str]]" = re.compile(r"^from [\w.]+ import [^(]")
"""Matcher of an unindented ``from`` import that is not wrapped in parentheses."""


class R113(BaseRule):
    """Parenthesized ``from`` imports."""

    __slots__ = ()

    code: "ClassVar[str]" = "R113"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for node in ast.walk(file.tree):
            if not isinstance(node, ast.ImportFrom):
                continue

            line = file.lines[node.lineno - 1]

            if not _IMPORT_LINE.match(line.lstrip()):
                continue

            yield Violation(
                path=file.path,
                line=node.lineno,
                code=self.code,
                message=f"import must be wrapped in parentheses: {line}",
            )

"""Rule R101: every class has a docstring."""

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
    )

    from scripts._rules.sources import (
        SourceFile,
    )


class R101(BaseRule):
    """Class docstring."""

    __slots__ = ()

    code: "ClassVar[str]" = "R101"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for node in self._walk_classes(file.tree):
            if not self._has_docstring_text(node):
                yield Violation(
                    path=file.path,
                    line=node.lineno,
                    code=self.code,
                    message=f"class {node.name} has no docstring",
                )

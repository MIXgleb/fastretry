"""Rule R106: every global name is documented."""

import ast
from typing import (
    TYPE_CHECKING,
    override,
)

from scripts._rules.base_rule import (
    BaseRule,
)
from scripts._rules.nodes import (
    FUNCTION_NODES,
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


class R106(BaseRule):
    """Docstring of the global names."""

    __slots__ = ()

    code: "ClassVar[str]" = "R106"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for index, node in enumerate(file.tree.body):
            if isinstance(node, (ast.ClassDef, *FUNCTION_NODES)):
                continue

            names = self._bound_names(node)

            if not names or self._is_documented(file.tree.body, index):
                continue

            for name in names:
                if self._is_dunder(name):
                    continue

                yield Violation(
                    path=file.path,
                    line=node.lineno,
                    code=self.code,
                    message=f"{name} has no docstring",
                )

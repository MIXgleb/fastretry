"""Rule R107: every module-level function has a docstring."""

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
    import ast
    from collections.abc import (
        Iterator,
    )
    from typing import (
        ClassVar,
        Final,
    )

    from scripts._rules.nodes import (
        FunctionNode,
    )
    from scripts._rules.sources import (
        SourceFile,
    )


_FUNCTION_EXEMPT_PARTS: "Final[frozenset[str]]" = frozenset({
    "tests",
})
"""Directories where module-level functions are documented by their names."""


class R107(BaseRule):
    """Docstring of the module-level functions."""

    __slots__ = ()

    code: "ClassVar[str]" = "R107"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        if not _FUNCTION_EXEMPT_PARTS & set(file.path.parts):
            for node in self.__module_functions(file.tree):
                if self._has_docstring_text(node):
                    continue

                yield Violation(
                    path=file.path,
                    line=node.lineno,
                    code=self.code,
                    message=f"function {node.name} has no docstring",
                )

    @classmethod
    def __module_functions(
        cls,
        tree: "ast.Module",
    ) -> "Iterator[FunctionNode]":
        for node in tree.body:
            if cls._is_function(node) and not cls._is_mirror(node):
                yield node

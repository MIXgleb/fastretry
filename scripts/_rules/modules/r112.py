"""Rule R112: module constants are annotated ``Final``."""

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
    )

    from scripts._rules.sources import (
        SourceFile,
    )


class R112(BaseRule):
    """``Final`` annotation of the module constants."""

    __slots__ = ()

    code: "ClassVar[str]" = "R112"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for node in file.tree.body:
            if isinstance(node, ast.TypeAlias) or self.__declares_final(node):
                continue

            for name in self._bound_names(node):
                if not self.__is_constant_name(name):
                    continue

                yield Violation(
                    path=file.path,
                    line=node.lineno,
                    code=self.code,
                    message=f"module constant {name} must be annotated Final[...]",
                )

    @classmethod
    def __is_constant_name(
        cls,
        name: str,
    ) -> bool:
        stripped = name.lstrip("_")
        return bool(stripped) and stripped.upper() == stripped and not cls._is_dunder(name)

    @classmethod
    def __declares_final(
        cls,
        node: ast.stmt,
    ) -> bool:
        annotation = cls._annotation_of(node)

        if annotation is None:
            return False
        return annotation == "Final" or annotation.startswith("Final[")

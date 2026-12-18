"""Rule R115: parameters of a multi-parameter signature go one per line."""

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

    from scripts._rules.nodes import (
        FunctionNode,
    )
    from scripts._rules.sources import (
        SourceFile,
    )


_MIN_SPLIT_PARAMETERS: "Final[int]" = 2
"""Number of parameters from which a signature must put each one on its own line."""


class R115(BaseRule):
    """Layout of the multi-parameter signatures."""

    __slots__ = ()

    code: "ClassVar[str]" = "R115"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for node in ast.walk(file.tree):
            if not self._is_function(node):
                continue

            parameters = self.__function_parameters(node)

            if len(parameters) < _MIN_SPLIT_PARAMETERS:
                continue

            lines = [parameter.lineno for parameter in parameters]

            if len(set(lines)) == len(lines):
                continue

            yield Violation(
                path=file.path,
                line=node.lineno,
                code=self.code,
                message=f"function {node.name} must put every parameter on its own line",
            )

    @staticmethod
    def __function_parameters(node: "FunctionNode") -> list[ast.arg]:
        arguments = node.args
        parameters = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
        parameters.extend(
            extra for extra in (arguments.vararg, arguments.kwarg) if extra is not None
        )
        return parameters

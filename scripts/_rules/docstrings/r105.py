"""Rule R105: every class attribute is documented."""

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


class R105(BaseRule):
    """Docstring of the class attributes."""

    __slots__ = ()

    code: "ClassVar[str]" = "R105"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for owner in self._walk_classes(file.tree):
            for index, member in enumerate(owner.body):
                if isinstance(member, (ast.ClassDef, *FUNCTION_NODES)):
                    continue

                if self._is_documented(owner.body, index):
                    continue

                for name in self._bound_names(member):
                    if self._is_dunder(name):
                        continue

                    yield Violation(
                        path=file.path,
                        line=member.lineno,
                        code=self.code,
                        message=f"class attribute {owner.name}.{name} has no docstring",
                    )

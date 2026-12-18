"""Rule R110: static methods of the classes are private."""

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


class R110(BaseRule):
    """Visibility of the static methods."""

    __slots__ = ()

    code: "ClassVar[str]" = "R110"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for owner, member in self._iter_methods(file.tree):
            if member.name.startswith("_"):
                continue

            if "staticmethod" not in self._decorator_functions(member):
                continue

            yield Violation(
                path=file.path,
                line=member.lineno,
                code=self.code,
                message=f"static method {owner.name}.{member.name} must be private",
            )

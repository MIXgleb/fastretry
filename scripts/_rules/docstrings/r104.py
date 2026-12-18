"""Rule R104: every public method has a docstring."""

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


class R104(BaseRule):
    """Docstring of the public methods."""

    __slots__ = ()

    code: "ClassVar[str]" = "R104"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for owner, member in self._iter_methods(file.tree):
            if self._is_dunder(member.name) or member.name.startswith("_"):
                continue

            if self._is_mirror(member) or self._has_docstring_text(member):
                continue

            yield Violation(
                path=file.path,
                line=member.lineno,
                code=self.code,
                message=f"public method {owner.name}.{member.name} has no docstring",
            )

"""Rule R103: ``__init__`` has no docstring of its own."""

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


class R103(BaseRule):
    """Docstring of ``__init__``."""

    __slots__ = ()

    code: "ClassVar[str]" = "R103"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for owner, member in self._iter_methods(file.tree):
            if member.name != "__init__" or not self._has_docstring_text(member):
                continue

            yield Violation(
                path=file.path,
                line=member.lineno,
                code=self.code,
                message=f"{owner.name}.__init__ has its own docstring; document it on the class",
            )

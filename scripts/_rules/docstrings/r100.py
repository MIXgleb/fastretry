"""Rule R100: every module has a docstring."""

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


class R100(BaseRule):
    """Module docstring."""

    __slots__ = ()

    code: "ClassVar[str]" = "R100"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        if not self._has_docstring_text(file.tree):
            yield Violation(
                path=file.path,
                line=1,
                code=self.code,
                message="module has no docstring",
            )

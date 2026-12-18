"""Rule R108: ordinary classes define ``__slots__``."""

import ast
from typing import (
    TYPE_CHECKING,
    override,
)

from scripts._rules.base_rule import (
    BaseRule,
)
from scripts._rules.constants import (
    DATACLASS_DECORATORS,
    EXEMPT_FROM_SLOTS,
)
from scripts._rules.violations import (
    Violation,
)

if TYPE_CHECKING:
    from collections.abc import (
        Iterator,
        Sequence,
    )
    from typing import (
        ClassVar,
    )

    from scripts._rules.sources import (
        SourceFile,
    )


class R108(BaseRule):
    """``__slots__`` of the ordinary classes."""

    __slots__ = ("_exempt",)

    code: "ClassVar[str]" = "R108"
    """Code reported by the rule."""

    def __init__(self) -> None:
        self._exempt: set[str] = set()

    @override
    def prepare(
        self,
        files: "Sequence[SourceFile]",
    ) -> None:
        self._exempt = self.__collect_exempt_classes([file.tree for file in files])

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for node in self._walk_classes(file.tree):
            if self.__declares_slots(node):
                continue

            yield Violation(
                path=file.path,
                line=node.lineno,
                code=self.code,
                message=f"class {node.name} has no __slots__",
            )

    def __declares_slots(
        self,
        node: ast.ClassDef,
    ) -> bool:
        bases = {ast.unparse(base).split("[")[0] for base in node.bases}

        if bases & EXEMPT_FROM_SLOTS or node.name in self._exempt:
            return True

        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue
            if ast.unparse(decorator.func) not in DATACLASS_DECORATORS:
                continue
            if any(
                keyword.arg == "slots" and ast.unparse(keyword.value) == "True"
                for keyword in decorator.keywords
            ):
                return True
        return any("__slots__" in self._bound_names(member) for member in node.body)

    @staticmethod
    def __collect_exempt_classes(trees: "Sequence[ast.Module]") -> set[str]:
        parents: dict[str, list[str]] = {}

        for tree in trees:
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    parents[node.name] = [ast.unparse(base).split("[")[0] for base in node.bases]

        exempt: set[str] = set()

        while True:
            changed = False

            for name, bases in parents.items():
                if name in exempt:
                    continue
                if any(base in EXEMPT_FROM_SLOTS or base in exempt for base in bases):
                    exempt.add(name)
                    changed = True

            if not changed:
                return exempt

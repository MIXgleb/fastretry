"""Rule R117: ordinary modules are imported by their absolute path with ``import``."""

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
        Sequence,
    )
    from typing import (
        ClassVar,
        Final,
    )

    from scripts._rules.sources import (
        SourceFile,
    )


_FROM_IMPORT_MODULES: "Final[frozenset[str]]" = frozenset({
    "abc",
    "collections.abc",
    "concurrent.futures",
    "enum",
    "typing",
    "typing_extensions",
    "importlib",
})
"""Modules whose members are imported with ``from ... import ...``."""

_PACKAGE_PARTS: "Final[int]" = 2
"""Number of path parts of the ``__init__.py`` file of a top-level package."""

_SKIPPED_PARTS: "Final[frozenset[str]]" = frozenset({
    "tests",
})
"""Path parts whose files are never checked."""


class R117(BaseRule):
    """``from`` and relative imports of the modules outside the exception list."""

    __slots__ = ("_project_modules",)

    code: "ClassVar[str]" = "R117"
    """Code reported by the rule."""

    def __init__(self) -> None:
        self._project_modules: frozenset[str] = frozenset()

    @override
    def prepare(
        self,
        files: "Sequence[SourceFile]",
    ) -> None:
        self._project_modules = frozenset(
            file.path.parts[0]
            for file in files
            if file.path.name == "__init__.py" and len(file.path.parts) == _PACKAGE_PARTS
        )

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        if _SKIPPED_PARTS & set(file.path.parts):
            return

        for node in ast.walk(file.tree):
            if not isinstance(node, ast.ImportFrom):
                continue

            if node.level:
                yield Violation(
                    path=file.path,
                    line=node.lineno,
                    code=self.code,
                    message=f"relative import must be absolute: {ast.unparse(node)}",
                )
                continue

            if not self.__is_ordinary(node):
                continue

            yield Violation(
                path=file.path,
                line=node.lineno,
                code=self.code,
                message=f"module {node.module} must be imported as 'import {node.module}'",
            )

    def __is_ordinary(
        self,
        node: ast.ImportFrom,
    ) -> bool:
        module = node.module

        if module is None or node.level:
            return False

        names = (*_FROM_IMPORT_MODULES, *self._project_modules)
        return not any(module == name or module.startswith(f"{name}.") for name in names)

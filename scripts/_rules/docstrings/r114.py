"""Rule R114: docstrings are written on one line or start on a new line."""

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

    from scripts._rules.nodes import (
        DocumentableNode,
    )
    from scripts._rules.sources import (
        SourceFile,
    )


class R114(BaseRule):
    """Layout of the single-line and multi-line docstrings."""

    __slots__ = ()

    code: "ClassVar[str]" = "R114"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for node in self.__documented_nodes(file.tree):
            raw = ast.get_docstring(node, clean=False)

            if raw is None:
                continue

            yield from self.__check_layout(file=file, node=node, raw=raw)

    @classmethod
    def __check_layout(
        cls,
        *,
        file: "SourceFile",
        node: "DocumentableNode",
        raw: str,
    ) -> "Iterator[Violation]":
        line = getattr(node, "lineno", 1)

        if "\n" in raw.strip():
            if not raw.startswith("\n"):
                yield Violation(
                    path=file.path,
                    line=line,
                    code=cls.code,
                    message=f"{cls.__describe_node(node)} must start on a new line",
                )
            return

        if "\n" in raw:
            yield Violation(
                path=file.path,
                line=line,
                code=cls.code,
                message=f'{cls.__describe_node(node)} must be written as """text"""',
            )

    @classmethod
    def __documented_nodes(
        cls,
        tree: ast.Module,
    ) -> "Iterator[DocumentableNode]":
        yield tree

        for member in tree.body:
            if cls._is_function(member):
                yield member
            elif isinstance(member, ast.ClassDef):
                yield from cls.__documented_class(member)

    @classmethod
    def __documented_class(
        cls,
        node: ast.ClassDef,
    ) -> "Iterator[DocumentableNode]":
        yield node

        for member in node.body:
            if cls._is_function(member):
                yield member
            elif isinstance(member, ast.ClassDef):
                yield from cls.__documented_class(member)

    @staticmethod
    def __describe_node(node: "DocumentableNode") -> str:
        if isinstance(node, ast.Module):
            return "module docstring"

        kind = "class" if isinstance(node, ast.ClassDef) else "function"
        return f"{kind} {node.name} docstring"

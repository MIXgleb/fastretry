"""Protocol shared by every documentation and layout rule."""

import ast
from abc import (
    abstractmethod,
)
from typing import (
    TYPE_CHECKING,
    Protocol,
)

from scripts._rules.constants import (
    MIRRORED_DECORATORS,
)
from scripts._rules.nodes import (
    FUNCTION_NODES,
)

if TYPE_CHECKING:
    from collections.abc import (
        Iterator,
        Sequence,
    )
    from typing import (
        ClassVar,
        TypeGuard,
    )

    from scripts._rules.nodes import (
        DecoratedNode,
        DocumentableNode,
        FunctionNode,
    )
    from scripts._rules.sources import (
        SourceFile,
    )
    from scripts._rules.violations import (
        Violation,
    )


class BaseRule(Protocol):
    """Single convention rule applied to every source file."""

    __slots__ = ()

    code: "ClassVar[str]"
    """Code reported by the rule."""

    def prepare(
        self,
        files: "Sequence[SourceFile]",
    ) -> None:
        """
        Collect the project-wide state the rule needs.

        Parameters
        ----------
        files : Sequence[SourceFile]
            Every scanned file.

        """
        ...

    @abstractmethod
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        """
        Check a single file.

        Parameters
        ----------
        file : SourceFile
            Parsed source file.

        Yields
        ------
        Violation
            Every violation found in the file.

        """
        raise NotImplementedError

    @classmethod
    def _iter_methods(
        cls,
        tree: ast.Module,
    ) -> "Iterator[tuple[ast.ClassDef, FunctionNode]]":
        for owner in cls._walk_classes(tree):
            for member in owner.body:
                if isinstance(member, FUNCTION_NODES):
                    yield owner, member

    @classmethod
    def _walk_classes(
        cls,
        node: ast.Module | ast.ClassDef,
    ) -> "Iterator[ast.ClassDef]":
        for member in node.body:
            if isinstance(member, ast.ClassDef):
                yield member
                yield from cls._walk_classes(member)

    @classmethod
    def _is_mirror(
        cls,
        node: "DecoratedNode",
    ) -> bool:
        return any(name.endswith(MIRRORED_DECORATORS) for name in cls._decorator_functions(node))

    @classmethod
    def _bound_names(
        cls,
        node: ast.stmt,
    ) -> list[str]:
        if isinstance(node, ast.Assign):
            names: list[str] = []

            for target in node.targets:
                names.extend(cls.__target_names(target))
            return names
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            return [node.target.id]
        if isinstance(node, ast.TypeAlias):
            return [node.name.id]
        return []

    @classmethod
    def __target_names(
        cls,
        target: ast.expr,
    ) -> list[str]:
        if isinstance(target, ast.Name):
            return [target.id]
        if isinstance(target, (ast.Tuple, ast.List)):
            names: list[str] = []

            for element in target.elts:
                names.extend(cls.__target_names(element))
            return names
        return []

    @staticmethod
    def _has_docstring_text(node: "DocumentableNode") -> bool:
        docstring = ast.get_docstring(node)
        return docstring is not None and bool(docstring.strip())

    @staticmethod
    def _is_documented(
        body: "list[ast.stmt]",
        index: int,
    ) -> bool:
        if index + 1 >= len(body):
            return False

        following = body[index + 1]

        return (
            isinstance(following, ast.Expr)
            and isinstance(following.value, ast.Constant)
            and isinstance(following.value.value, str)
            and bool(following.value.value.strip())
        )

    @staticmethod
    def _decorator_functions(node: "DecoratedNode") -> set[str]:
        names: set[str] = set()

        for decorator in node.decorator_list:
            target = decorator.func if isinstance(decorator, ast.Call) else decorator
            names.add(ast.unparse(target))
        return names

    @staticmethod
    def _is_dunder(name: str) -> bool:
        return name.startswith("__") and name.endswith("__")

    @staticmethod
    def _is_function(node: ast.AST) -> "TypeGuard[FunctionNode]":
        return isinstance(node, FUNCTION_NODES)

    @staticmethod
    def _annotation_of(node: ast.stmt) -> str | None:
        if isinstance(node, ast.AnnAssign):
            return ast.unparse(node.annotation).strip("\"'")
        return None

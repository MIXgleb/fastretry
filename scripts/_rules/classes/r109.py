"""Rule R109: attributes assigned in ``__init__`` are annotated ``Final``."""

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

    from scripts._rules.nodes import (
        FunctionNode,
    )
    from scripts._rules.sources import (
        SourceFile,
    )


class R109(BaseRule):
    """``Final`` annotation of the attributes assigned in ``__init__``."""

    __slots__ = ()

    code: "ClassVar[str]" = "R109"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for owner in self._walk_classes(file.tree):
            mutable = self.__reassigned_attributes(owner)

            for member in owner.body:
                if self._is_function(member) and member.name == "__init__":
                    yield from self.__check_attributes(file=file, init=member, mutable=mutable)

    @classmethod
    def __check_attributes(
        cls,
        *,
        file: "SourceFile",
        init: "FunctionNode",
        mutable: set[str],
    ) -> "Iterator[Violation]":
        for statement in cls.__iter_statements(init.body):
            if isinstance(statement, ast.AnnAssign):
                yield from cls.__check_annotated(file=file, statement=statement, mutable=mutable)
            elif isinstance(statement, ast.Assign):
                yield from cls.__check_plain(file=file, statement=statement, mutable=mutable)

    @classmethod
    def __check_annotated(
        cls,
        *,
        file: "SourceFile",
        statement: ast.AnnAssign,
        mutable: set[str],
    ) -> "Iterator[Violation]":
        name = cls.__self_attribute(statement.target)

        if name is None or cls._is_dunder(name) or name in mutable:
            return

        annotation = ast.unparse(statement.annotation)

        if annotation.startswith("Final["):
            return

        yield Violation(
            path=file.path,
            line=statement.lineno,
            code=cls.code,
            message=f"self.{name} must be annotated Final[...], got {annotation}",
        )

    @classmethod
    def __check_plain(
        cls,
        *,
        file: "SourceFile",
        statement: ast.Assign,
        mutable: set[str],
    ) -> "Iterator[Violation]":
        for target in statement.targets:
            name = cls.__self_attribute(target)

            if name is None or cls._is_dunder(name) or name in mutable:
                continue

            yield Violation(
                path=file.path,
                line=statement.lineno,
                code=cls.code,
                message=f"self.{name} must be annotated Final[...]",
            )

    @classmethod
    def __iter_statements(
        cls,
        body: "list[ast.stmt]",
    ) -> list[ast.stmt]:
        statements: list[ast.stmt] = []

        for statement in body:
            statements.append(statement)

            if isinstance(statement, (ast.ClassDef, *FUNCTION_NODES)):
                continue

            for field_name in ("body", "orelse", "finalbody", "handlers", "cases"):
                nested = getattr(statement, field_name, None)

                if isinstance(nested, list):
                    statements.extend(cls.__iter_statements(cls.__block_statements(nested)))
        return statements

    @classmethod
    def __reassigned_attributes(
        cls,
        node: ast.ClassDef,
    ) -> set[str]:
        names: set[str] = set()

        for member in node.body:
            if not cls._is_function(member) or member.name == "__init__":
                continue

            for statement in ast.walk(member):
                targets: list[ast.expr] = []

                if isinstance(statement, ast.Assign):
                    targets = list(statement.targets)
                elif isinstance(statement, (ast.AnnAssign, ast.AugAssign)):
                    targets = [statement.target]

                names.update(
                    name for target in targets if (name := cls.__self_attribute(target)) is not None
                )
        return names

    @staticmethod
    def __self_attribute(target: ast.expr) -> str | None:
        if (
            isinstance(target, ast.Attribute)
            and isinstance(target.value, ast.Name)
            and target.value.id == "self"
        ):
            return target.attr
        return None

    @staticmethod
    def __block_statements(nodes: "list[ast.AST]") -> list[ast.stmt]:
        statements: list[ast.stmt] = []

        for node in nodes:
            if isinstance(node, ast.stmt):
                statements.append(node)
                continue

            block = getattr(node, "body", None)

            if isinstance(block, list):
                statements.extend(block)
        return statements

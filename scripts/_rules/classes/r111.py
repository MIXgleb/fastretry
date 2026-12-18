"""Rule R111: immutable class attributes are annotated ``ClassVar``."""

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
    )
    from typing import (
        ClassVar,
    )

    from scripts._rules.sources import (
        SourceFile,
    )


class R111(BaseRule):
    """``ClassVar`` annotation of the immutable class attributes."""

    __slots__ = ()

    code: "ClassVar[str]" = "R111"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for node in self._walk_classes(file.tree):
            if self.__is_class_constant_exempt(node):
                continue

            for member in node.body:
                if self.__binds_only_dunders(member) or self.__declares_classvar(member):
                    continue

                value = self.__assignment_value(member)

                if value is None or not self.__is_constant_value(value):
                    continue

                yield from (
                    Violation(
                        path=file.path,
                        line=member.lineno,
                        code=self.code,
                        message=(
                            f"class constant {node.name}.{name} must be annotated ClassVar[...]"
                        ),
                    )
                    for name in self._bound_names(member)
                )

    @classmethod
    def __declares_classvar(
        cls,
        node: ast.stmt,
    ) -> bool:
        annotation = cls._annotation_of(node)
        return annotation is not None and annotation.startswith("ClassVar[")

    @classmethod
    def __is_constant_value(
        cls,
        node: ast.expr,
    ) -> bool:
        if isinstance(node, ast.Constant):
            return True
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return all(cls.__is_constant_value(element) for element in node.elts)
        if isinstance(node, ast.Dict):
            return all(
                key is not None and cls.__is_constant_value(key) and cls.__is_constant_value(value)
                for key, value in zip(node.keys, node.values, strict=True)
            )
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return cls.__is_constant_value(node.operand)
        return False

    @classmethod
    def __is_class_constant_exempt(
        cls,
        node: ast.ClassDef,
    ) -> bool:
        bases = {ast.unparse(base).split("[")[0] for base in node.bases}

        if bases & EXEMPT_FROM_SLOTS:
            return True
        return any(name in DATACLASS_DECORATORS for name in cls._decorator_functions(node))

    @classmethod
    def __binds_only_dunders(
        cls,
        node: ast.stmt,
    ) -> bool:
        names = cls._bound_names(node)
        return bool(names) and all(cls._is_dunder(name) for name in names)

    @staticmethod
    def __assignment_value(node: ast.stmt) -> ast.expr | None:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            return node.value
        if isinstance(node, ast.AnnAssign):
            return node.value
        return None

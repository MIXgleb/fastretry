"""Rule R118: methods of a class are declared in a fixed order."""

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
        Final,
    )

    from scripts._rules.nodes import (
        FunctionNode,
    )
    from scripts._rules.sources import (
        SourceFile,
    )


_PROPERTY_DECORATORS: "Final[tuple[str, ...]]" = (
    "deleter",
    "property",
    "setter",
)
"""Decorator suffixes that turn a method into a property."""

_METHOD_GROUPS: "Final[tuple[str, ...]]" = (
    "magic",
    "property",
    "public",
    "abstract",
    "protected",
    "private",
    "classmethod",
    "staticmethod",
)
"""Groups of the methods, in the order a class declares them."""

_METHOD_VISIBILITIES: "Final[tuple[str, ...]]" = (
    "public",
    "protected",
    "private",
)
"""Visibility of the methods of one group, in the order a class declares them."""


class R118(BaseRule):
    """Order of the methods declared in a class."""

    __slots__ = ()

    code: "ClassVar[str]" = "R118"
    """Code reported by the rule."""

    @override
    def check(
        self,
        file: "SourceFile",
    ) -> "Iterator[Violation]":
        for owner in self._walk_classes(file.tree):
            previous: tuple[tuple[int, int], str] | None = None

            for member in owner.body:
                if not self._is_function(member):
                    continue

                key, label = self.__placement(member)

                if previous is not None and key < previous[0]:
                    yield Violation(
                        path=file.path,
                        line=member.lineno,
                        code=self.code,
                        message=(
                            f"method {owner.name}.{member.name} must be declared "
                            f"before the {previous[1]} methods"
                        ),
                    )

                previous = (key, label)

    @classmethod
    def __placement(
        cls,
        member: "FunctionNode",
    ) -> tuple[tuple[int, int], str]:
        group = cls.__group(member)
        visibility = cls.__visibility(member)
        label = group if visibility in {group, "public"} else f"{visibility} {group}"
        key = (_METHOD_GROUPS.index(group), _METHOD_VISIBILITIES.index(visibility))
        return key, label

    @classmethod
    def __group(
        cls,
        member: "FunctionNode",
    ) -> str:
        decorators = cls._decorator_functions(member)

        if "classmethod" in decorators:
            return "classmethod"
        if "staticmethod" in decorators:
            return "staticmethod"
        if any(name.endswith(_PROPERTY_DECORATORS) for name in decorators):
            return "property"
        if "abstractmethod" in decorators:
            return "abstract"
        if cls._is_dunder(member.name):
            return "magic"
        return cls.__name_group(member.name)

    @classmethod
    def __visibility(
        cls,
        member: "FunctionNode",
    ) -> str:
        if cls._is_dunder(member.name):
            return "public"
        return cls.__name_group(member.name)

    @staticmethod
    def __name_group(name: str) -> str:
        if name.startswith("__"):
            return "private"
        if name.startswith("_"):
            return "protected"
        return "public"

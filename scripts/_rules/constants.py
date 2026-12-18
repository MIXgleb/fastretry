"""Constants shared by several rules."""

from typing import (
    TYPE_CHECKING,
)

if TYPE_CHECKING:
    from typing import (
        Final,
    )


EXEMPT_FROM_SLOTS: "Final[frozenset[str]]" = frozenset({
    "Enum",
    "Flag",
    "IntEnum",
    "IntFlag",
    "NamedTuple",
    "Protocol",
    "StrEnum",
    "TypedDict",
})
"""Base classes whose subclasses never define ``__slots__`` themselves."""

DATACLASS_DECORATORS: "Final[frozenset[str]]" = frozenset({
    "dataclass",
    "dc.dataclass",
    "dataclasses.dataclass",
})
"""Decorators that can add ``__slots__`` through ``slots=True``."""

MIRRORED_DECORATORS: "Final[tuple[str, ...]]" = (
    "overload",
    "setter",
    "deleter",
    "override",
)
"""Decorator suffixes of the functions documented by the declaration they mirror."""

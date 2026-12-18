"""Python source file handed to the rules."""

import ast
import dataclasses as dc
from typing import (
    TYPE_CHECKING,
)

if TYPE_CHECKING:
    import pathlib


@dc.dataclass(slots=True, frozen=True)
class SourceFile:
    """Python source file taken from the repository."""

    path: "pathlib.Path"
    """Path of the file."""

    lines: "tuple[str, ...]"
    """Lines of the file, without line endings."""

    tree: ast.Module
    """Parsed syntax tree of the file."""

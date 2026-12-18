"""Type aliases of the syntax tree nodes the rules work with."""

import ast
from typing import (
    TYPE_CHECKING,
)

if TYPE_CHECKING:
    from typing import (
        Final,
    )


type FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
"""Node of a function or of a method."""

type DecoratedNode = ast.ClassDef | FunctionNode
"""Node that carries decorators."""

type DocumentableNode = ast.Module | DecoratedNode
"""Node that documents itself with a docstring."""

FUNCTION_NODES: "Final[tuple[type[FunctionNode], ...]]" = (
    ast.FunctionDef,
    ast.AsyncFunctionDef,
)
"""Nodes that define a function or a method."""

"""Public facade for retry groups."""

__all__ = (
    "RetryGroupResult",
    "task",
)

from fastretry._groups.results import (
    RetryGroupResult,
)
from fastretry._groups.tasks import (
    task,
)

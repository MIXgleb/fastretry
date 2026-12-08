"""Public facade for the exceptions raised by the retry machinery."""

__all__ = ("RetryIfError",)

from fastretry._compat.exceptions import (
    RetryIfError,
)

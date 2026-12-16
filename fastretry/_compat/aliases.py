"""Shared type aliases."""

from typing import (
    TYPE_CHECKING,
)

if TYPE_CHECKING:
    import types
    from collections.abc import (
        Callable,
        Coroutine,
    )
    from typing import (
        Any,
    )

    from fastretry._compat.sentinels import (
        UnsetType,
    )


type Coro[R] = Coroutine[Any, Any, R]
"""Anything that can be awaited with result ``R``, as accepted by the decorators."""

type CoroType[R] = types.CoroutineType[Any, Any, R]
"""Concrete coroutine object, as returned by calling an ``async def`` function."""

type WrappedCoro[R] = Coroutine[Any, Any, R | UnsetType]
"""
Coroutine returned by a wrapper function.

The result is ``R`` when the call succeeded, or the ``UNSET`` sentinel when the
wrapper returned without a value, e.g. because ``return_default_value`` is not
set.
"""

type RetryOnExceptionType = type[BaseException] | tuple[type[BaseException], ...]
"""Exception type, or a tuple of them, accepted by ``retry_on`` and ``no_retry_on``."""

type RetryIfType[R] = Callable[[R | UnsetType, BaseException | UnsetType], bool]
"""
Predicate deciding whether an attempt must be retried, called with the outcome.

The first argument is the value returned by the call and the second one is the
exception it raised; exactly one of them is set, the other one is ``UNSET``,
because nothing is known about the branch that did not happen. Return ``True``
to make another attempt and ``False`` to accept the outcome.
"""

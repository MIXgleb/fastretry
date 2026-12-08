"""
Retry lifecycle callbacks.

Defines the callback mapping accepted by retry decorators, its resolved
counterpart, and the built-in defaults used when no callback is
provided.
"""

import dataclasses as dc
from typing import (
    TYPE_CHECKING,
)

from fastretry._compat.exceptions import (
    RetryIfError,
)
from fastretry._compat.nodes import (
    TypedDict,
)
from fastretry._compat.sentinels import (
    UnsetType,
)

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
    )
    from typing import (
        Final,
        ReadOnly,
    )

    from fastretry._compat.aliases import (
        CoroType,
    )
    from fastretry._utils.stats import (
        RetryStats,
    )


type CallbackType = Callable[[RetryStats], CoroType[None] | None]
"""
Retry lifecycle callback.

Receives the current :class:`~fastretry.callbacks.RetryStats` and returns
either nothing or a coroutine, in which case it is awaited.
"""

CALLBACK_NAMES: "Final[frozenset[str]]" = frozenset(
    {
        "on_success",
        "on_retry",
        "on_failure",
    },
)
"""Every callback name accepted in a :class:`RetryCallbacks` mapping."""

_PRIMITIVE_TYPES: "Final[tuple[type, ...]]" = (
    int,
    float,
    complex,
    str,
    bool,
    bytes,
    bytearray,
    type(None),
)
"""Types whose value is logged as is; other results are logged by type name."""


class RetryCallbacks(TypedDict, total=False):
    """
    Callbacks invoked during retry processing.

    All callbacks are optional. When a callback is omitted, the
    corresponding built-in default is used. Set a callback explicitly
    to ``None`` to disable it.

    Attributes
    ----------
    on_success : CallbackType, ``optional``
        Called after a successful attempt.
    on_retry : CallbackType, ``optional``
        Called after a failed attempt, before sleeping.
    on_failure : CallbackType, ``optional``
        Called after all attempts have failed.

    """

    on_success: "ReadOnly[CallbackType | None]"
    on_retry: "ReadOnly[CallbackType | None]"
    on_failure: "ReadOnly[CallbackType | None]"


@dc.dataclass(slots=True, frozen=True)
class ResolvedRetryCallbacks:
    """
    Fully resolved retry callbacks.

    All fields are populated: omitted entries are filled with built-in
    defaults, and explicit ``None`` values are replaced with a no-op.

    Attributes
    ----------
    on_success : CallbackType
        Called after a successful attempt.
    on_retry : CallbackType
        Called after a failed attempt, before sleeping.
    on_failure : CallbackType
        Called after all attempts have failed.

    """

    on_success: "CallbackType"
    on_retry: "CallbackType"
    on_failure: "CallbackType"


def default_on_success(stats: "RetryStats") -> None:
    """
    Log the successful attempt.

    Parameters
    ----------
    stats : RetryStats
        Current retry statistics.

    """
    result = stats.attempt.result

    if isinstance(result, _PRIMITIVE_TYPES):
        message = "Function executed successfully. Result: %r."
        args = (result,)
    else:
        message = "Function executed successfully. Result type: %s."
        args = (type(result).__name__,)

    stats.log.record(
        log_kind="success",
        message=message,
        args=args,
        extra=stats.log_extra,
    )


def default_on_retry(stats: "RetryStats") -> None:
    """
    Log the retried attempt and, when a delay is scheduled, the sleep.

    Parameters
    ----------
    stats : RetryStats
        Current retry statistics.

    """
    stats_attempt = stats.attempt
    last_exception = stats_attempt.last_exception

    if isinstance(last_exception, RetryIfError) and last_exception.is_result_rejection:
        message = "Result rejected by retry_if. Try %d of %d."
    else:
        message = "Error executing the function. Try %d of %d."

    stats.log.record(
        log_kind="retry",
        message=message,
        args=(stats_attempt.retry_index, stats.decorator.attempts),
        last_exception=last_exception,
        extra=stats.log_extra,
    )

    if not isinstance(stats_attempt.computed_delay, UnsetType) and stats_attempt.computed_delay > 0:
        stats.log.record(
            log_kind="sleep",
            message="Wait %s seconds between attempts.",
            args=(stats_attempt.computed_delay,),
            extra=stats.log_extra,
        )


def default_on_failure(stats: "RetryStats") -> None:
    """
    Log the final failure.

    Parameters
    ----------
    stats : RetryStats
        Current retry statistics.

    """
    stats_attempt = stats.attempt

    if stats_attempt.retry_aborted:
        message = "Retry aborted after %d attempt(s): exception is not retryable."
    else:
        message = "Failed the execution of the function after %d attempts."

    stats.log.record(
        log_kind="failure",
        message=message,
        args=(stats_attempt.retry_index,),
        last_exception=stats_attempt.last_exception,
        extra=stats.log_extra,
    )


def noop_callback(stats: "RetryStats") -> None:
    """No-op callback used when a callback is disabled."""

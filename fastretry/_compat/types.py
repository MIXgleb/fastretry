"""Shared type definitions for the retry package."""

from typing import (
    TYPE_CHECKING,
)

from fastretry._compat.nodes import (
    TypedDict,
)

if TYPE_CHECKING:
    from concurrent.futures import (
        Executor,
    )
    from typing import (
        ReadOnly,
    )

    from fastretry._compat.aliases import (
        RetryIfType,
        RetryOnExceptionType,
    )
    from fastretry._compat.sentinels import (
        UnsetType,
    )
    from fastretry._utils.callbacks import (
        CallbackType,
        RetryCallbacks,
    )
    from fastretry._utils.delays import (
        Delay,
        JitterStrategy,
    )
    from fastretry._utils.logs import (
        LogLevel,
    )
    from fastretry._utils.shared_loop import (
        AsyncCallbackMode,
    )


class _RetryOptions[R](TypedDict, total=False):
    """Keyword arguments shared by the retry decorators."""

    attempts: "ReadOnly[int | UnsetType]"
    """Number of attempts, the first one included."""

    return_default_value: "ReadOnly[R | UnsetType]"
    """Value returned instead of raising when every attempt failed."""

    delay: "ReadOnly[Delay | UnsetType]"
    """Delay between attempts: seconds, an exponential delay or a callable."""

    jitter: "ReadOnly[JitterStrategy | UnsetType]"
    """Randomization applied to the computed delay."""

    disable_logging: "ReadOnly[bool | UnsetType]"
    """Whether the retry loop stays silent."""

    disable_warnings: "ReadOnly[bool | UnsetType]"
    """Whether the retry loop stops emitting its own warnings."""

    retry_on: "ReadOnly[RetryOnExceptionType | UnsetType]"
    """Exception types that are retried."""

    no_retry_on: "ReadOnly[RetryOnExceptionType | UnsetType]"
    """Exception types that are never retried."""

    retry_if: "ReadOnly[RetryIfType[R] | UnsetType | None]"
    """Predicate that decides whether another attempt is needed."""

    callbacks: "ReadOnly[RetryCallbacks | UnsetType | None]"
    """Lifecycle callbacks of a retry run."""


class _RetryDefaultOptions(TypedDict, total=False):
    """Retry options accepted by the global configuration."""

    attempts: "ReadOnly[int]"
    """Default number of attempts."""

    delay: "ReadOnly[Delay]"
    """Default delay between attempts."""

    disable_logging: "ReadOnly[bool]"
    """Default of the logging switch."""

    disable_warnings: "ReadOnly[bool]"
    """Default of the warnings switch."""

    retry_on: "ReadOnly[RetryOnExceptionType]"
    """Default exception types that are retried."""

    no_retry_on: "ReadOnly[RetryOnExceptionType]"
    """Default exception types that are never retried."""

    retry_if: "ReadOnly[RetryIfType[object] | None]"
    """Default result and exception predicate."""

    unwrap_single_exception: "ReadOnly[bool]"
    """Whether a single collected exception is raised as is, not in a group."""

    on_success: "ReadOnly[CallbackType | None]"
    """Callback called after an attempt succeeded."""

    on_retry: "ReadOnly[CallbackType | None]"
    """Callback called after a failed attempt that will be retried."""

    on_failure: "ReadOnly[CallbackType | None]"
    """Callback called after the last attempt failed."""

    jitter_for_exponential: "ReadOnly[JitterStrategy]"
    """Default jitter of an exponential delay."""

    jitter_for_fixed: "ReadOnly[JitterStrategy]"
    """Default jitter of a fixed or custom delay."""

    async_callback_mode: "ReadOnly[AsyncCallbackMode]"
    """How async callbacks of sync functions are dispatched."""


class _LoggingDefaultOptions(TypedDict, total=False):
    """Logging options accepted by the global configuration."""

    level_success: "ReadOnly[LogLevel]"
    """Level of the message emitted after a successful attempt."""

    level_retry: "ReadOnly[LogLevel]"
    """Level of the message emitted before a retry."""

    level_failure: "ReadOnly[LogLevel]"
    """Level of the message emitted after the last attempt failed."""

    level_sleep: "ReadOnly[LogLevel]"
    """Level of the message emitted before sleeping between attempts."""

    traceback_min_level: "ReadOnly[LogLevel]"
    """Lowest level whose message carries a traceback."""

    install_default_handler: "ReadOnly[bool]"
    """Whether the package installs its own console handler."""


class RetryKwargs[R](
    _RetryOptions[R],
    total=False,
    closed=True,
):
    """Keyword arguments accepted by :func:`~fastretry.retry`."""


class RetryWithExecutorKwargs[R](
    _RetryOptions[R],
    total=False,
    closed=True,
):
    """Keyword arguments accepted by :func:`~fastretry.retry_async`."""

    executor: "ReadOnly[Executor | UnsetType]"
    """Executor used to run sync callables from async code."""


class RetryGroupKwargs[R](
    _RetryOptions[R],
    total=False,
    closed=True,
):
    """Keyword arguments accepted by :func:`~fastretry.retry_group`."""


class RetryDefaultsKwargs(
    _RetryDefaultOptions,
    total=False,
    closed=True,
):
    """Options accepted by :attr:`~fastretry.config.retry`."""


class LoggingDefaultsKwargs(
    _LoggingDefaultOptions,
    total=False,
    closed=True,
):
    """Options related to logging, configured via :attr:`~fastretry.config.logging`."""


class DefaultsKwargs(
    _RetryDefaultOptions,
    _LoggingDefaultOptions,
    total=False,
    closed=True,
):
    """All keyword arguments accepted by :data:`~fastretry.config`."""

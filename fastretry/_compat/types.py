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
    attempts: "ReadOnly[int | UnsetType]"
    return_default_value: "ReadOnly[R | UnsetType]"
    delay: "ReadOnly[Delay | UnsetType]"
    jitter: "ReadOnly[JitterStrategy | UnsetType]"
    disable_logging: "ReadOnly[bool | UnsetType]"
    disable_warnings: "ReadOnly[bool | UnsetType]"
    retry_on: "ReadOnly[RetryOnExceptionType | UnsetType]"
    no_retry_on: "ReadOnly[RetryOnExceptionType | UnsetType]"
    retry_if: "ReadOnly[RetryIfType[R] | UnsetType | None]"
    callbacks: "ReadOnly[RetryCallbacks | UnsetType | None]"


class _RetryDefaultOptions(TypedDict, total=False):
    attempts: "ReadOnly[int]"
    delay: "ReadOnly[Delay]"
    disable_logging: "ReadOnly[bool]"
    disable_warnings: "ReadOnly[bool]"
    retry_on: "ReadOnly[RetryOnExceptionType]"
    no_retry_on: "ReadOnly[RetryOnExceptionType]"
    retry_if: "ReadOnly[RetryIfType[object] | None]"
    unwrap_single_exception: "ReadOnly[bool]"
    on_success: "ReadOnly[CallbackType | None]"
    on_retry: "ReadOnly[CallbackType | None]"
    on_failure: "ReadOnly[CallbackType | None]"
    jitter_for_exponential: "ReadOnly[JitterStrategy]"
    jitter_for_fixed: "ReadOnly[JitterStrategy]"
    async_callback_mode: "ReadOnly[AsyncCallbackMode]"


class _LoggingDefaultOptions(TypedDict, total=False):
    level_success: "ReadOnly[LogLevel]"
    level_retry: "ReadOnly[LogLevel]"
    level_failure: "ReadOnly[LogLevel]"
    level_sleep: "ReadOnly[LogLevel]"
    traceback_min_level: "ReadOnly[LogLevel]"
    install_default_handler: "ReadOnly[bool]"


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

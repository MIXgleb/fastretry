"""Global configuration for retry defaults and logging."""

import contextvars
import dataclasses as dc
from typing import (
    TYPE_CHECKING,
    final,
)

from fastretry._utils.callbacks import (
    default_on_failure,
    default_on_retry,
    default_on_success,
)
from fastretry._utils.logs import (
    LogLevel,
)

if TYPE_CHECKING:
    from typing import (
        Final,
        Unpack,
    )

    from fastretry._compat.aliases import (
        RetryIfType,
        RetryOnExceptionType,
    )
    from fastretry._compat.types import (
        DefaultsKwargs,
    )
    from fastretry._utils.callbacks import (
        CallbackType,
    )
    from fastretry._utils.delays import (
        Delay,
        JitterStrategy,
    )
    from fastretry._utils.shared_loop import (
        AsyncCallbackMode,
    )


@dc.dataclass(slots=True)
class Defaults:
    """
    Container for all default values.

    A fresh instance is created by :attr:`config.context` for every block,
    so writing to a context instance never affects the process-wide one.

    """

    # --- retry options (per-decorator, with global defaults) ---
    attempts: int = 1
    """Default number of attempts."""

    delay: "Delay" = 0
    """Default delay between attempts: seconds, exponential or custom."""

    disable_logging: bool = False
    """Default of the logging switch."""

    disable_warnings: bool = False
    """Default of the warnings switch."""

    on_success: "CallbackType | None" = default_on_success
    """Callback called after an attempt succeeded."""

    on_retry: "CallbackType | None" = default_on_retry
    """Callback called after a failed attempt that will be retried."""

    on_failure: "CallbackType | None" = default_on_failure
    """Callback called after the last attempt failed."""

    retry_on: "RetryOnExceptionType" = Exception
    """Exception types that are retried."""

    no_retry_on: "RetryOnExceptionType" = ()
    """Exception types that are never retried."""

    retry_if: "RetryIfType[object] | None" = None
    """Predicate deciding whether an attempt must be retried."""

    # --- global options (application-wide) ---
    jitter_for_exponential: "JitterStrategy" = "none"
    """Default jitter of an exponential delay."""

    jitter_for_fixed: "JitterStrategy" = "none"
    """Default jitter of a fixed or custom delay."""

    async_callback_mode: "AsyncCallbackMode" = "thread_per_call"
    """How async callbacks of sync functions are dispatched."""

    unwrap_single_exception: bool = False
    """Whether a single collected exception is raised as is, not in a group."""

    # --- logging ---
    level_success: "LogLevel" = LogLevel.OFF
    """Level of the message emitted after a successful attempt."""

    level_retry: "LogLevel" = LogLevel.WARNING
    """Level of the message emitted before a retry."""

    level_failure: "LogLevel" = LogLevel.ERROR
    """Level of the message emitted after the last attempt failed."""

    level_sleep: "LogLevel" = LogLevel.OFF
    """Level of the message emitted before sleeping between attempts."""

    traceback_min_level: "LogLevel" = LogLevel.ERROR
    """Lowest level whose message carries a traceback."""

    install_default_handler: bool = True
    """Whether the package installs its own console handler."""

    @final
    def set(
        self,
        **kwargs: "Unpack[DefaultsKwargs]",
    ) -> None:
        """
        Set one or more defaults by name.

        Raises
        ------
        AttributeError
            Unknown default key

        """
        all_keys = {f.name for f in dc.fields(self)}

        for key, value in kwargs.items():
            if key not in all_keys:
                msg = f"Unknown default: {key!r}"
                raise AttributeError(msg)

            setattr(self, key, value)

    @final
    def reset(self) -> None:
        """Reset all defaults to their factory values."""
        fresh = type(self)()

        for f in dc.fields(self):
            setattr(self, f.name, getattr(fresh, f.name))


global_defaults: "Final[Defaults]" = Defaults()
"""Process-wide defaults, set by ``config.retry`` and ``config.logging``."""

context_defaults: contextvars.ContextVar[Defaults | None] = contextvars.ContextVar(
    "retry_defaults",
    default=None,
)
"""Per-context defaults set by ``config.context``; ``None`` outside of the block."""


def get_defaults() -> "Defaults":
    """
    Return the effective defaults for the current context.

    Returns
    -------
    Defaults
        Effective defaults for the current context.

    """
    current_defaults = context_defaults.get()
    return current_defaults if current_defaults is not None else global_defaults

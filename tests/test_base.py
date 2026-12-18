"""Tests for BaseRetrying internals."""

from typing import (
    TYPE_CHECKING,
)
from unittest.mock import (
    MagicMock,
)

import pytest

from fastretry._compat.sentinels import (
    UNSET,
)
from fastretry._configs.config import (
    config,
)
from fastretry._decorators.retry import (
    retry,
)
from fastretry._retryings.base_retrying import (
    BaseRetrying,
)
from fastretry._retryings.sync_retrying import (
    SyncRetrying,
)
from fastretry._utils.callbacks import (
    default_on_failure,
    default_on_retry,
    default_on_success,
    noop_callback,
)
from fastretry._utils.delays import (
    ExponentialDelay,
)
from fastretry._utils.logs import (
    LogLevel,
)
from fastretry._utils.stats import (
    RetryStats,
)

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
    )
    from typing import (
        NoReturn,
    )


def test_init_subclass_requires_wrapper_kind() -> None:
    with pytest.raises(TypeError, match="must define wrapper_kind"):

        class _Bad(BaseRetrying):
            pass


def test_copy() -> None:
    original = SyncRetrying(attempts=3)
    copy = original.copy()
    assert copy is not original
    assert copy.attempts == 3


def test_resolve_callbacks_unset() -> None:
    r = SyncRetrying(callbacks=UNSET)
    assert r.callbacks.on_success is default_on_success
    assert r.callbacks.on_retry is default_on_retry
    assert r.callbacks.on_failure is default_on_failure


def test_resolve_callbacks_none() -> None:
    r = SyncRetrying(callbacks=None)
    assert r.callbacks.on_success is noop_callback
    assert r.callbacks.on_retry is noop_callback
    assert r.callbacks.on_failure is noop_callback


def test_resolve_callbacks_partial() -> None:
    def cb(_: RetryStats) -> None:
        return None

    r = SyncRetrying(callbacks={"on_retry": cb})
    assert cb(None) is None
    assert r.callbacks.on_retry is cb
    assert r.callbacks.on_success is default_on_success
    assert r.callbacks.on_failure is default_on_failure


def test_resolve_callbacks_explicit_none() -> None:
    r = SyncRetrying(callbacks={"on_retry": None})
    assert r.callbacks.on_retry is noop_callback
    assert r.callbacks.on_success is default_on_success


def test_resolve_callbacks_global_none() -> None:
    config.retry(on_retry=None)
    r = SyncRetrying(callbacks=UNSET)
    assert r.callbacks.on_retry is noop_callback


def test_validate_attempts_below_one() -> None:
    with pytest.warns(UserWarning, match="must be >= 1"):
        r = SyncRetrying(attempts=0)

    assert r.attempts == 1


def test_validate_delay_negative() -> None:
    with pytest.warns(UserWarning, match="must be >= 0"):
        r = SyncRetrying(delay=-1)

    assert r.delay == 0


def test_attempts_is_read_only() -> None:
    r = SyncRetrying(attempts=3)

    with pytest.raises(AttributeError):
        r.attempts = 5

    assert r.attempts == 3


def test_delay_is_read_only() -> None:
    r = SyncRetrying(delay=5)

    with pytest.raises(AttributeError):
        r.delay = 2

    assert r.delay == 5


@pytest.mark.parametrize(
    ("delay", "match"),
    [
        (ExponentialDelay(delay=-1), "delay must be > 0"),
        (ExponentialDelay(delay=1, backoff_factor=0), "backoff factor must be > 0"),
        (ExponentialDelay(delay=1, max_delay=0), "maximum delay must be > 0"),
        (ExponentialDelay(delay=10, max_delay=5), "must be >= base delay"),
    ],
)
def test_validate_exponential_delay(
    delay: ExponentialDelay,
    match: str,
) -> None:
    with pytest.raises(ValueError, match=match):
        SyncRetrying(delay=delay)


def test_validate_exponential_max_delay_valid() -> None:
    r = SyncRetrying(delay=ExponentialDelay(delay=1, max_delay=5))
    assert r.delay.max_delay == 5


def test_validate_custom_delay() -> None:
    wait = MagicMock(return_value=1.0)

    r = SyncRetrying(delay=wait)

    assert r.delay is wait


def test_validate_delay_invalid_type() -> None:
    with pytest.raises(TypeError, match="delay must be a number of seconds"):
        SyncRetrying(delay="1")


def test_derive_jitter_from_fixed_default_for_custom_delay() -> None:
    config.retry(jitter_for_fixed="equal")

    r = SyncRetrying(delay=MagicMock(return_value=1.0))

    assert r.jitter == "equal"


def test_derive_jitter_explicit() -> None:
    r = SyncRetrying(delay=1, jitter="full")
    assert r.jitter == "full"


def test_derive_jitter_from_exponential_default() -> None:
    config.retry(jitter_for_exponential="equal")
    r = SyncRetrying(delay=ExponentialDelay(delay=1))
    assert r.jitter == "equal"


def test_derive_jitter_from_fixed_default() -> None:
    config.retry(jitter_for_fixed="full")
    r = SyncRetrying(delay=1)
    assert r.jitter == "full"


def test_prepare_retry_aborted_no_retry_on() -> None:
    captured = []

    @retry(attempts=3, delay=0, no_retry_on=ValueError, callbacks={"on_failure": captured.append})
    def fn() -> "NoReturn":
        raise ValueError

    with pytest.RaisesGroup(ValueError):
        fn()

    assert captured[0].attempt.retry_aborted is True


def test_prepare_retry_aborted_not_in_retry_on() -> None:
    captured = []

    @retry(attempts=3, delay=0, retry_on=ValueError, callbacks={"on_failure": captured.append})
    def fn() -> "NoReturn":
        raise TypeError

    with pytest.RaisesGroup(TypeError):
        fn()

    assert captured[0].attempt.retry_aborted is True


def test_prepare_retry_exhausted() -> None:
    captured = []

    @retry(attempts=2, delay=0, callbacks={"on_failure": captured.append})
    def fn() -> "NoReturn":
        raise ValueError

    with pytest.RaisesGroup(ValueError, ValueError):
        fn()

    assert captured[0].attempt.retry_aborted is False


def test_repr() -> None:
    r = SyncRetrying(attempts=3)
    text = repr(r)
    assert "SyncRetrying" in text
    assert "attempts=3" in text


def test_abstract_wrap_raises() -> None:
    class _Concrete(BaseRetrying):
        wrapper_kind = "test"

        def wraps(  # ruff: ignore[unused-self]
            self,
            func: object,
        ) -> object:
            return func

        def _sleep(  # ruff: ignore[unused-self]
            self,
            *,
            stats: object,  # ruff: ignore[unused-method-parameter]
        ) -> None:
            return None

        def _call_callback(  # ruff: ignore[unused-self]
            self,
            *,
            callback: "Callable[..., object]",
            stats: object,
        ) -> object:
            return callback(stats)

        def _safe_call_callback(  # ruff: ignore[unused-self]
            self,
            *,
            callback: "Callable[..., object]",
            stats: object,
        ) -> object:
            return callback(stats)

    assert _Concrete().wraps(lambda: None)() is None
    assert _Concrete()._sleep(stats=None) is None
    assert _Concrete()._call_callback(callback=lambda x: x, stats=None) is None
    assert _Concrete()._safe_call_callback(callback=lambda x: x, stats=None) is None

    instance = _Concrete()

    with pytest.raises(NotImplementedError):
        BaseRetrying.wraps(instance, lambda: None)
    with pytest.raises(NotImplementedError):
        BaseRetrying._sleep(instance, stats=None)
    with pytest.raises(NotImplementedError):
        BaseRetrying._call_callback(instance, callback=lambda _: None, stats=None)
    with pytest.raises(NotImplementedError):
        BaseRetrying._safe_call_callback(instance, callback=lambda _: None, stats=None)


def test_disabled_log_swallowed() -> None:
    config.logging(level_failure=LogLevel.OFF)

    with pytest.warns(UserWarning, match="Logging is disabled or the 'failure' log level is OFF"):
        SyncRetrying()._log_swallowed(operation="test call", exc=AssertionError, extra={})


def test_log_swallowed_falls_back_to_warning() -> None:
    r = SyncRetrying(
        disable_warnings=False,
        disable_logging=True,
    )

    with pytest.warns(UserWarning, match="Logging is disabled or the 'failure' log level is OFF"):
        r._log_swallowed(operation="test", exc=ValueError("x"), extra={})


def test_return_default_value_is_not_checked_at_runtime() -> None:
    @retry(attempts=1, return_default_value=None)
    def fn() -> int:
        raise ValueError

    assert fn() is None


@pytest.mark.parametrize(
    ("kwargs", "exception", "match"),
    [
        (
            {"attempts": "3"},
            TypeError,
            "attempts must be an int, got str",
        ),
        (
            {"disable_logging": 1},
            TypeError,
            "disable_logging must be a bool, got int",
        ),
        (
            {"disable_warnings": "no"},
            TypeError,
            "disable_warnings must be a bool, got str",
        ),
        (
            {"jitter": "sometimes"},
            ValueError,
            "jitter must be one of",
        ),
        (
            {"retry_on": "ValueError"},
            TypeError,
            "retry_on must be an exception class",
        ),
        (
            {"retry_on": (ValueError, "TypeError")},
            TypeError,
            "retry_on must be an exception class",
        ),
        (
            {"no_retry_on": 42},
            TypeError,
            "no_retry_on must be an exception class",
        ),
        (
            {"retry_if": 42},
            TypeError,
            "retry_if must be callable or None",
        ),
        (
            {"executor": "pool"},
            TypeError,
            "executor must be a concurrent.futures.Executor",
        ),
        (
            {"callbacks": 42},
            TypeError,
            "callbacks must be a mapping, got int",
        ),
        (
            {"callbacks": {"on_retryy": None}},
            ValueError,
            r"unknown callback name\(s\): 'on_retryy'; expected one of",
        ),
        (
            {"callbacks": {"on_retry": "cb"}},
            TypeError,
            "callback 'on_retry' must be callable or None, got str",
        ),
        (
            {"delay": "1"},
            TypeError,
            "delay must be a number of seconds, an ExponentialDelay or a callable",
        ),
    ],
)
def test_validate_invalid_options(
    kwargs: dict[str, object],
    exception: type[Exception],
    match: str,
) -> None:
    with pytest.raises(exception, match=match):
        SyncRetrying(**kwargs)

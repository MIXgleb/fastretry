"""Tests for SyncRetrying decorator."""

import asyncio
import contextvars
import threading
import time
import warnings
from typing import (
    Literal,
    NoReturn,
)
from unittest.mock import (
    MagicMock,
)

import pytest

from fastretry._compat.exceptions import (
    RetryIfError,
)
from fastretry._compat.sentinels import (
    UnsetType,
)
from fastretry._configs.config import (
    config,
)
from fastretry._decorators.retry import (
    retry,
)
from fastretry._utils.stats import (
    RetryStats,
)


def test_success_no_retry() -> None:
    calls: list[int] = []

    @retry
    def fn() -> Literal["ok"]:
        calls.append(1)
        return "ok"

    assert fn() == "ok"
    assert len(calls) == 1


def test_retry_then_success() -> None:
    calls: list[int] = []

    @retry(attempts=3, delay=0)
    def fn() -> Literal["ok"]:
        calls.append(1)
        if len(calls) < 3:
            msg = "fail"
            raise ValueError(msg)
        return "ok"

    assert fn() == "ok"
    assert len(calls) == 3


def test_all_attempts_fail() -> None:
    @retry(attempts=3, delay=0)
    def fn() -> NoReturn:
        msg = "always"
        raise ValueError(msg)

    with pytest.RaisesGroup(ValueError, ValueError, ValueError):
        fn()


def test_return_default_value() -> None:
    @retry(attempts=2, delay=0, return_default_value=42)
    def fn() -> NoReturn:
        raise ValueError

    assert fn() == 42


def test_no_return_default_raises() -> None:
    @retry(attempts=1, delay=0)
    def fn() -> NoReturn:
        msg = "boom"
        raise RuntimeError(msg)

    with pytest.RaisesGroup(RuntimeError):
        fn()


def test_unwrap_single_exception() -> None:
    config.retry(unwrap_single_exception=True)

    @retry(attempts=1, delay=0)
    def fn() -> NoReturn:
        msg = "boom"
        raise ValueError(msg)

    with pytest.raises(ValueError, match="boom"):
        fn()


def test_unwrap_single_exception_multiple_failures() -> None:
    config.retry(unwrap_single_exception=True)

    @retry(attempts=3, delay=0)
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError, ValueError, ValueError):
        fn()


def test_unwrap_single_exception_aborted() -> None:
    config.retry(unwrap_single_exception=True)

    @retry(attempts=5, delay=0, no_retry_on=ValueError)
    def fn() -> NoReturn:
        msg = "not retryable"
        raise ValueError(msg)

    with pytest.raises(ValueError, match="not retryable"):
        fn()


def test_unwrap_single_exception_disabled_by_default() -> None:
    @retry(attempts=1, delay=0)
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError):
        fn()


def test_args_kwargs_forwarded() -> None:
    @retry(attempts=1, delay=0)
    def fn(
        a: int,
        b: int = 2,
    ) -> int:
        return a + b

    assert fn(a=1, b=3) == 4


def test_functools_wraps() -> None:
    @retry
    def my_func() -> Literal[1]:
        """Docstring."""  # ruff: ignore[missing-docstring-returns-section]
        return 1

    assert my_func() == 1
    assert my_func.__name__ == "my_func"
    assert my_func.__doc__ == "Docstring."


@pytest.mark.parametrize(
    ("retry_on", "no_retry_on", "exc", "expected_calls", "expected_in_group"),
    [
        ((ValueError,), (), TypeError, 1, TypeError),
        ((ValueError,), (), ValueError, 3, ValueError),
        (Exception, (ValueError,), ValueError, 1, ValueError),
        (ValueError, (), ValueError, 3, ValueError),
        (ValueError, (), TypeError, 1, TypeError),
        ((), (ValueError,), ValueError, 1, ValueError),
    ],
)
def test_retry_on_variants(
    retry_on: type[BaseException] | tuple[type[BaseException], ...],
    no_retry_on: type[BaseException] | tuple[type[BaseException], ...],
    exc: type[BaseException],
    expected_calls: int,
    expected_in_group: type[BaseException],
) -> None:
    calls: list[int] = []

    @retry(attempts=3, delay=0, retry_on=retry_on, no_retry_on=no_retry_on)
    def fn() -> NoReturn:
        calls.append(1)
        raise exc

    with pytest.RaisesGroup(*([expected_in_group] * expected_calls)):
        fn()

    assert len(calls) == expected_calls


def test_retry_aborted_flag() -> None:
    captured: list[RetryStats] = []

    @retry(
        attempts=5,
        delay=0,
        no_retry_on=(ValueError,),
        callbacks={"on_failure": captured.append},
    )
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError):
        fn()

    assert len(captured) == 1
    assert captured[0].attempt.retry_aborted is True
    assert captured[0].attempt.retry_index == 1


def test_delay_applied() -> None:
    start = time.monotonic()

    @retry(attempts=2, delay=0.1)
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError, ValueError):
        fn()

    elapsed = time.monotonic() - start
    assert elapsed >= 0.1


def test_on_success_called() -> None:
    cb = MagicMock()

    @retry(attempts=1, delay=0, callbacks={"on_success": cb})
    def fn() -> Literal[1]:
        return 1

    fn()
    cb.assert_called_once()


def test_on_retry_called() -> None:
    cb = MagicMock()

    @retry(attempts=2, delay=0, callbacks={"on_retry": cb})
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError, ValueError):
        fn()

    assert cb.call_count == 2


def test_on_failure_called() -> None:
    cb = MagicMock()

    @retry(attempts=1, delay=0, callbacks={"on_failure": cb})
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError):
        fn()

    cb.assert_called_once()


def test_async_callback_in_sync() -> None:
    results: list[int] = []

    async def async_cb(_: RetryStats) -> None:
        results.append(1)

    @retry(attempts=1, delay=0, callbacks={"on_success": async_cb})
    def fn() -> Literal[1]:
        return 1

    fn()
    assert results == [1]


def test_callback_exception_swallowed() -> None:
    def bad_cb(_: RetryStats) -> NoReturn:
        msg = "callback error"
        raise RuntimeError(msg)

    @retry(attempts=1, delay=0, callbacks={"on_success": bad_cb})
    def fn() -> Literal[1]:
        return 1

    assert fn() == 1


def test_config_retry() -> None:
    config.retry(attempts=3)

    @retry(delay=0)
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError, ValueError, ValueError):
        fn()


def test_context_isolation() -> None:
    config.retry(attempts=1)

    with config.context(attempts=3):

        @retry(delay=0)
        def inner() -> NoReturn:
            raise ValueError

        with pytest.RaisesGroup(ValueError, ValueError, ValueError):
            inner()

    @retry(delay=0)
    def outer() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError):
        outer()


def test_disable_warnings_emits_nothing() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")

        @retry(attempts=0, delay=0, disable_warnings=True)
        def fn() -> Literal[1]:
            return 1

        assert fn() == 1


def test_warnings_emitted_when_not_disabled() -> None:
    with pytest.warns(UserWarning, match="must be >= 1"):

        @retry(attempts=0, delay=0)
        def fn() -> Literal[1]:
            return 1

    assert fn() == 1


def test_async_callback_in_running_loop() -> None:
    async def main() -> None:
        results: list[int] = []

        async def async_cb(_: RetryStats) -> None:
            results.append(1)

        @retry(attempts=1, delay=0, callbacks={"on_success": async_cb})
        def fn() -> Literal[1]:
            return 1

        fn()
        assert results == [1]

    asyncio.run(main())


def test_async_callback_in_running_loop_keeps_contextvars() -> None:
    cv = contextvars.ContextVar("cv", default="<unset>")
    seen: list[str] = []

    async def async_cb(_: RetryStats) -> None:
        seen.append(cv.get())

    @retry(attempts=1, delay=0, callbacks={"on_success": async_cb})
    def fn() -> Literal[1]:
        return 1

    async def main() -> None:
        cv.set("request-42")
        fn()

    asyncio.run(main())

    assert seen == ["request-42"]


def test_shared_loop_when_running_uses_loop_thread() -> None:
    config.retry(async_callback_mode="shared_loop_when_running")
    seen: list[str] = []

    async def async_cb(_: RetryStats) -> None:
        seen.append(threading.current_thread().name)

    @retry(attempts=1, delay=0, callbacks={"on_success": async_cb})
    def fn() -> Literal[1]:
        return 1

    async def main() -> None:
        fn()

    asyncio.run(main())

    assert seen == ["fastretry-callback-loop"]


def test_shared_loop_when_running_skips_without_loop() -> None:
    config.retry(async_callback_mode="shared_loop_when_running")
    seen: list[str] = []

    async def async_cb(_: RetryStats) -> None:
        seen.append(threading.current_thread().name)

    @retry(attempts=1, delay=0, callbacks={"on_success": async_cb})
    def fn() -> Literal[1]:
        return 1

    fn()

    assert seen == [threading.current_thread().name]


def test_shared_loop_always_uses_loop_thread_without_loop() -> None:
    config.retry(async_callback_mode="shared_loop_always")
    seen: list[str] = []

    async def async_cb(_: RetryStats) -> None:
        seen.append(threading.current_thread().name)

    @retry(attempts=1, delay=0, callbacks={"on_success": async_cb})
    def fn() -> Literal[1]:
        return 1

    fn()

    assert seen == ["fastretry-callback-loop"]


def test_shared_loop_reentrant_callback_does_not_deadlock() -> None:
    config.retry(async_callback_mode="shared_loop_always")
    outer: list[int] = []
    inner: list[int] = []

    async def inner_cb(_: RetryStats) -> None:
        inner.append(1)

    async def outer_cb(_: RetryStats) -> None:
        outer.append(1)
        inner_fn()

    @retry(attempts=1, delay=0, callbacks={"on_success": inner_cb})
    def inner_fn() -> Literal[1]:
        return 1

    @retry(attempts=1, delay=0, callbacks={"on_success": outer_cb})
    def outer_fn() -> Literal[1]:
        return 1

    outer_fn()

    assert outer == [1]
    assert inner == [1]


def test_shared_loop_keeps_working_after_base_exception() -> None:
    config.retry(async_callback_mode="shared_loop_always")

    async def stop_cb(_: RetryStats) -> None:
        raise SystemExit(1)

    @retry(attempts=1, delay=0, callbacks={"on_success": stop_cb})
    def fn() -> Literal[1]:
        return 1

    with pytest.raises(SystemExit):
        fn()

    done: list[int] = []

    async def ok_cb(_: RetryStats) -> None:
        done.append(1)

    @retry(attempts=1, delay=0, callbacks={"on_success": ok_cb})
    def ok_fn() -> Literal[1]:
        return 1

    ok_fn()

    assert done == [1]


def test_attempt_durations_are_recorded() -> None:
    calls: list[int] = []
    retries: list[tuple[float, int, float]] = []
    successes: list[tuple[float, int, float]] = []

    def on_retry(stats: RetryStats) -> None:
        attempt = stats.attempt
        retries.append(
            (attempt.attempt_duration, len(attempt.attempt_durations), attempt.total_elapsed),
        )

    def on_success(stats: RetryStats) -> None:
        attempt = stats.attempt
        successes.append(
            (attempt.attempt_duration, len(attempt.attempt_durations), attempt.total_elapsed),
        )

    @retry(attempts=3, delay=0, callbacks={"on_retry": on_retry, "on_success": on_success})
    def fn() -> Literal[1]:
        calls.append(1)
        time.sleep(0.01)
        if len(calls) < 3:
            msg = "fail"
            raise ValueError(msg)
        return 1

    assert fn() == 1

    assert len(retries) == 2
    assert [count for _, count, _ in retries] == [1, 2]
    assert all(duration > 0 for duration, _, _ in retries)
    assert all(total > 0 for _, _, total in retries)

    duration, count, total = successes[0]
    assert count == 3
    assert duration > 0
    assert total > duration


def test_attempt_durations_on_failure() -> None:
    seen: list[tuple[int, float, float]] = []

    def on_failure(stats: RetryStats) -> None:
        attempt = stats.attempt
        durations = attempt.attempt_durations
        seen.append((len(durations), attempt.attempt_duration, durations[-1]))

    @retry(attempts=2, delay=0, callbacks={"on_failure": on_failure})
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError, ValueError):
        fn()

    assert len(seen) == 1
    count, current, last = seen[0]
    assert count == 2
    assert current == last
    assert current >= 0


def test_retry_if_retries_rejected_result() -> None:
    calls: list[int] = []
    retried: list[int] = []

    def on_retry(stats: RetryStats) -> None:
        retried.append(stats.attempt.retry_index)

    @retry(
        attempts=3,
        delay=0,
        retry_if=lambda result, _exc: result is None,
        callbacks={"on_retry": on_retry},
    )
    def fn() -> str | None:
        calls.append(1)
        return None if len(calls) < 3 else "done"

    assert fn() == "done"
    assert len(calls) == 3
    assert retried == [1, 2]


def test_retry_if_receives_unset_on_success() -> None:
    seen: list[tuple[object, object]] = []

    def predicate(
        result: object,
        exc: object,
    ) -> bool:
        seen.append((result, exc))
        return False

    @retry(attempts=2, delay=0, retry_if=predicate)
    def fn() -> str:
        return "value"

    assert fn() == "value"
    assert len(seen) == 1
    result, exc = seen[0]
    assert result == "value"
    assert isinstance(exc, UnsetType)


def test_retry_if_receives_the_exception_on_failure() -> None:
    seen: list[object] = []

    def predicate(
        _result: object,
        exc: object,
    ) -> bool:
        seen.append(exc)
        return False

    @retry(attempts=2, delay=0, retry_if=predicate)
    def fn() -> NoReturn:
        msg = "boom"
        raise ValueError(msg)

    with pytest.RaisesGroup(ValueError):
        fn()

    assert len(seen) == 1
    assert isinstance(seen[0], ValueError)


def test_retry_if_raises_the_markers_when_every_result_is_rejected() -> None:
    calls: list[int] = []

    @retry(attempts=2, delay=0, retry_if=lambda _result, _exc: True)
    def fn() -> int:
        calls.append(1)
        return len(calls)

    with pytest.RaisesGroup(RetryIfError, RetryIfError) as exc_info:
        fn()

    assert len(calls) == 2

    for index, item in enumerate(exc_info.value.exceptions, start=1):
        assert item.is_result_rejection is True
        assert item.result == index
        assert item.__cause__ is None


def test_retry_if_returns_default_value_when_every_result_is_rejected() -> None:
    @retry(attempts=2, delay=0, retry_if=lambda _result, _exc: True, return_default_value=-1)
    def fn() -> int:
        return 0

    assert fn() == -1


def test_retry_if_aborts_retries_on_exception() -> None:
    calls: list[int] = []

    @retry(attempts=5, delay=0, retry_if=lambda _result, _exc: False)
    def fn() -> NoReturn:
        calls.append(1)
        raise ValueError

    with pytest.RaisesGroup(ValueError):
        fn()

    assert len(calls) == 1


def test_retry_if_keeps_retrying_exceptions() -> None:
    calls: list[int] = []

    @retry(attempts=3, delay=0, retry_if=lambda _result, _exc: True)
    def fn() -> NoReturn:
        calls.append(1)
        raise ValueError

    with pytest.RaisesGroup(RetryIfError, RetryIfError, RetryIfError) as exc_info:
        fn()

    assert len(calls) == 3

    for item in exc_info.value.exceptions:
        assert isinstance(item.exception, ValueError)
        assert item.__cause__ is item.exception


def test_retry_if_is_not_called_for_a_rejected_exception_type() -> None:
    predicate = MagicMock(return_value=True)

    @retry(attempts=3, delay=0, retry_on=TypeError, retry_if=predicate)
    def fn() -> NoReturn:
        raise ValueError

    with pytest.RaisesGroup(ValueError):
        fn()

    predicate.assert_not_called()


def test_retry_if_rejected_result_on_the_last_attempt_is_reported() -> None:
    calls: list[int] = []
    invoked: list[str] = []

    @retry(
        attempts=2,
        delay=0,
        retry_if=lambda _result, _exc: True,
        callbacks={
            "on_success": lambda _stats: invoked.append("success"),
            "on_retry": lambda _stats: invoked.append("retry"),
            "on_failure": lambda _stats: invoked.append("failure"),
        },
    )
    def fn() -> int:
        calls.append(1)
        return len(calls)

    with pytest.RaisesGroup(RetryIfError, RetryIfError):
        fn()

    assert len(calls) == 2
    assert invoked == ["retry", "retry", "failure"]


def test_retry_if_accepted_result_clears_the_previous_rejection() -> None:
    calls: list[int] = []
    seen: list[tuple[int, object]] = []

    def on_success(stats: RetryStats) -> None:
        seen.append((stats.attempt.retry_index, stats.attempt.last_exception))

    @retry(
        attempts=3,
        delay=0,
        retry_if=lambda result, _exc: result is None,
        callbacks={"on_success": on_success},
    )
    def fn() -> str | None:
        calls.append(1)
        return None if len(calls) < 2 else "done"

    assert fn() == "done"
    assert len(calls) == 2
    assert seen == [(2, None)]


def test_retry_if_records_the_rejected_result() -> None:
    calls: list[int] = []
    rejected: list[object] = []

    def on_retry(stats: RetryStats) -> None:
        rejected.append(stats.attempt.last_exception)

    @retry(
        attempts=2,
        delay=0,
        retry_if=lambda result, _exc: result is None,
        callbacks={"on_retry": on_retry},
    )
    def fn() -> str | None:
        calls.append(1)
        return None if len(calls) < 2 else "done"

    assert fn() == "done"
    assert len(rejected) == 1

    marker = rejected[0]
    assert isinstance(marker, RetryIfError)
    assert marker.is_result_rejection is True
    assert marker.result is None


def test_retry_if_none_disables_global_default() -> None:
    config.retry(retry_if=lambda _result, _exc: True)
    calls: list[int] = []

    @retry(attempts=2, delay=0)
    def inherited() -> int:
        calls.append(1)
        return len(calls)

    with pytest.RaisesGroup(RetryIfError, RetryIfError):
        inherited()

    assert len(calls) == 2

    calls.clear()

    @retry(attempts=2, delay=0, retry_if=None)
    def disabled() -> int:
        calls.append(1)
        return len(calls)

    assert disabled() == 1
    assert len(calls) == 1

"""Tests for the retry_group decorator."""

import asyncio
import contextlib
import functools
import threading
from typing import (
    NoReturn,
)

import pytest

from fastretry._compat.exceptions import (
    RetryIfError,
)
from fastretry._configs.config import (
    config,
)
from fastretry._decorators.retry import (
    retry,
)
from fastretry._decorators.retry_group import (
    retry_group,
)
from fastretry._groups.async_group import (
    AsyncRetryGroup,
)
from fastretry._groups.base_group import (
    RetryGroup,
)
from fastretry._groups.results import (
    RetryGroupResult,
)
from fastretry._groups.sync_group import (
    SyncRetryGroup,
)
from fastretry._groups.tasks import (
    GroupTaskValidator,
    TaskCall,
)
from fastretry._utils.validations import (
    _GROUP_CONCURRENCY_MODES,
    _GROUP_ON_ERROR_MODES,
)
from fastretry.groups import (
    RetryGroupResult as FacadeRetryGroupResult,
)
from fastretry.groups import (
    task,
)


def ok_one() -> int:
    return 1


def ok_two() -> str:
    return "two"


def with_args(
    value: str = "x",
    times: int = 1,
) -> str:
    return value * times


def failing() -> NoReturn:
    msg = "boom"
    raise ValueError(msg)


def never_called() -> str:
    msg = "must not run"
    raise AssertionError(msg)


async def async_ok() -> str:
    await asyncio.sleep(0)
    return "async"


async def async_failing() -> NoReturn:
    await asyncio.sleep(0)
    msg = "async boom"
    raise ValueError(msg)


async def async_never_called() -> str:
    msg = "must not run"
    raise AssertionError(msg)


async def async_with_args(
    value: str = "x",
    times: int = 1,
) -> str:
    return value * times


def test_guard_tasks_raise_when_invoked() -> None:
    with pytest.raises(AssertionError, match="must not run"):
        never_called()

    with pytest.raises(AssertionError, match="must not run"):
        asyncio.run(async_never_called())


def test_run_returns_results_in_declaration_order() -> None:
    result = retry_group(ok_one, ok_two).run()

    assert result.ok is True
    assert bool(result) is True
    assert list(result.results) == ["ok_one", "ok_two"]
    assert result.results == {"ok_one": 1, "ok_two": "two"}
    assert result.errors == {}
    assert result.failed is None
    assert result.error is None


def test_group_properties() -> None:
    tasks = (ok_one, (with_args, "ab", 2))
    group = retry_group(*tasks)

    assert isinstance(group, SyncRetryGroup)
    assert isinstance(group, RetryGroup)
    assert group.task_kind == "sync"
    assert len(group) == 2
    assert group.tasks == tasks
    assert group.names == ("ok_one", with_args.__qualname__)
    assert "ok_one" in repr(group)
    assert group.run().results == {"ok_one": 1, with_args.__qualname__: "abab"}


def test_task_receives_its_arguments_on_every_attempt() -> None:
    calls: list[str] = []

    def flaky(
        value: str,
        times: int,
    ) -> str:
        calls.append(value)

        if len(calls) < 3:
            raise ValueError

        return value * times

    group = retry_group((flaky, "a", 2), attempts=3, disable_logging=True)

    result = group.run()

    assert result.ok is True
    assert calls == ["a", "a", "a"]
    assert result.results == {flaky.__qualname__: "aa"}


def test_repeated_callable_gets_indexed_names() -> None:
    group = retry_group((with_args, "a", 2), (with_args, "b", 1))

    assert group.names == (with_args.__qualname__, f"{with_args.__qualname__}#2")
    assert group.run().results == {
        with_args.__qualname__: "aa",
        f"{with_args.__qualname__}#2": "b",
    }


def test_partial_task_uses_the_wrapped_name() -> None:
    group = retry_group(functools.partial(with_args, "z", 2))

    assert group.names == (with_args.__qualname__,)
    assert group.run().results == {with_args.__qualname__: "zz"}


def test_task_without_a_name_is_reported_as_anonymous() -> None:
    class Task:
        def __call__(self) -> int:
            return 7

    group = retry_group(Task())

    assert group.names == ("<anonymous>",)
    assert group.run().results == {"<anonymous>": 7}


def test_run_retries_every_task() -> None:
    calls: list[str] = []

    def flaky() -> str:
        calls.append("flaky")

        if len(calls) < 3:
            raise ValueError

        return "flaky"

    group = retry_group(flaky, ok_one, attempts=3)

    result = group.run()

    assert result.ok is True
    assert len(calls) == 3
    assert result.results == {flaky.__qualname__: "flaky", "ok_one": 1}


def test_run_stops_at_first_failure() -> None:
    group = retry_group(ok_one, failing, never_called, attempts=2, disable_logging=True)

    result = group.run()

    assert result.ok is False
    assert bool(result) is False
    assert result.results == {"ok_one": 1}
    assert result.failed == "failing"
    assert isinstance(result.error, ExceptionGroup)
    assert len(result.error.exceptions) == 2
    assert list(result.errors) == ["failing"]


def test_run_collects_every_outcome() -> None:
    group = retry_group(ok_one, failing, ok_two, attempts=2, disable_logging=True)

    result = group.run(on_error="collect")

    assert result.ok is False
    assert list(result.results) == ["ok_one", "failing", "ok_two"]
    assert result.results["ok_one"] == 1
    assert result.results["ok_two"] == "two"
    assert isinstance(result.results["failing"], ExceptionGroup)
    assert list(result.errors) == ["failing"]
    assert result.error is result.results["failing"]
    assert result.failed == "failing"


def test_run_reports_the_first_failure_in_declaration_order() -> None:
    def second_failure() -> NoReturn:
        msg = "second"
        raise RuntimeError(msg)

    group = retry_group(failing, second_failure, attempts=1, disable_logging=True)

    result = group.run(on_error="collect")

    assert result.failed == "failing"
    assert list(result.errors) == ["failing", second_failure.__qualname__]
    assert isinstance(result.error, ExceptionGroup)


def test_run_forwards_retry_if_markers() -> None:
    def rejected() -> str:
        return "not ready"

    group = retry_group(
        rejected,
        attempts=2,
        disable_logging=True,
        retry_if=lambda _result, _exception: True,
    )

    result = group.run()

    assert result.ok is False
    assert isinstance(result.error, ExceptionGroup)
    assert all(isinstance(marker, RetryIfError) for marker in result.error.exceptions)


def test_run_keeps_return_default_value() -> None:
    group = retry_group(
        ok_one,
        failing,
        attempts=2,
        disable_logging=True,
        return_default_value="default",
    )

    result = group.run()

    assert result.ok is True
    assert result.results == {"ok_one": 1, "failing": "default"}


def test_run_propagates_control_flow() -> None:
    def interrupted() -> NoReturn:
        raise KeyboardInterrupt

    group = retry_group(ok_one, interrupted, disable_logging=True)

    with pytest.RaisesGroup(KeyboardInterrupt):
        group.run(on_error="collect")


def test_run_propagates_unwrapped_control_flow() -> None:
    config.retry(unwrap_single_exception=True)

    def interrupted() -> NoReturn:
        raise KeyboardInterrupt

    group = retry_group(interrupted)

    with pytest.raises(KeyboardInterrupt):
        group.run()


def test_run_is_reusable() -> None:
    group = retry_group(ok_one)

    assert group.run().results == {"ok_one": 1}
    assert group.run().results == {"ok_one": 1}


def test_run_validates_on_error() -> None:
    group = retry_group(ok_one)

    with pytest.raises(ValueError, match="on_error must be one of "):
        group.run(on_error="ignore")  # type: ignore[arg-type]


def test_raise_for_error_reraises_the_group_error() -> None:
    failed = retry_group(failing, attempts=1, disable_logging=True).run()
    succeeded = retry_group(ok_one).run()

    with pytest.RaisesGroup(ValueError):
        failed.raise_for_error()

    assert succeeded.raise_for_error() is None


def test_results_object_is_truthy_only_when_ok() -> None:
    result = RetryGroupResult(
        ok=True,
        results={"task": 1},
        errors={},
        failed=None,
        error=None,
    )

    assert bool(result) is True
    assert result.results == {"task": 1}


async def test_sync_run_result_can_be_awaited() -> None:
    result = await retry_group(ok_one).run()

    assert result.ok is True
    assert result.results == {"ok_one": 1}


async def test_async_run_is_reusable() -> None:
    group = retry_group(async_ok)

    first = await group.run()
    second = await group.run()

    assert first.results == {"async_ok": "async"}
    assert second.results == {"async_ok": "async"}


async def test_async_runs_can_be_gathered() -> None:
    group = retry_group(async_ok, ok_one)

    results = await asyncio.gather(group.run(), group.run())

    assert [result.results for result in results] == [
        {"async_ok": "async", "ok_one": 1},
        {"async_ok": "async", "ok_one": 1},
    ]


def test_async_run_result_is_empty_until_it_is_awaited() -> None:
    result = retry_group(async_ok).run()

    assert result.ok is False
    assert result.results == {}
    assert result.raise_for_error() is None

    result.coro.close()


def test_public_facade_exports_the_same_objects() -> None:
    assert FacadeRetryGroupResult is RetryGroupResult
    assert task(with_args).function is with_args
    assert frozenset({"concurrent", "sequential"}) == _GROUP_CONCURRENCY_MODES
    assert frozenset({"collect", "stop"}) == _GROUP_ON_ERROR_MODES


def test_no_tasks_rejected() -> None:
    with pytest.raises(ValueError, match="requires at least one callable"):
        retry_group()


def test_non_callable_task_rejected() -> None:
    with pytest.raises(TypeError, match="task 1 must be callable, got int"):
        retry_group(ok_one, 5)  # type: ignore[arg-type]


def test_empty_task_tuple_rejected() -> None:
    with pytest.raises(ValueError, match="got an empty tuple"):
        retry_group(())  # type: ignore[arg-type]


def test_task_tuple_without_a_callable_rejected() -> None:
    with pytest.raises(TypeError, match="task 0 must be callable, got str"):
        retry_group(("not callable", 1))  # type: ignore[arg-type]


def test_any_coroutine_function_makes_the_group_asynchronous() -> None:
    group = retry_group(ok_one, async_ok)

    assert isinstance(group, AsyncRetryGroup)
    assert isinstance(group, RetryGroup)
    assert group.task_kind == "async"
    assert group.names == ("ok_one", async_ok.__qualname__)


async def test_sync_task_of_an_async_group_runs_in_an_executor() -> None:
    loop_thread = threading.current_thread()
    seen: list[threading.Thread] = []

    def blocking() -> str:
        seen.append(threading.current_thread())
        return "blocking"

    group = retry_group(async_ok, blocking)

    result = await group.run()

    assert result.ok is True
    assert result.results == {
        "async_ok": "async",
        blocking.__qualname__: "blocking",
    }
    assert seen
    assert loop_thread not in seen


async def test_sync_tasks_of_an_async_group_overlap() -> None:
    barrier = threading.Barrier(2, timeout=5)

    def first() -> str:
        barrier.wait()
        return "first"

    def second() -> str:
        barrier.wait()
        return "second"

    group = retry_group(async_ok, first, second)

    result = await asyncio.wait_for(group.run(), timeout=10)

    assert result.ok is True
    assert result.results == {
        "async_ok": "async",
        first.__qualname__: "first",
        second.__qualname__: "second",
    }


async def test_sequential_mode_runs_mixed_tasks_in_order() -> None:
    order: list[str] = []

    def first() -> str:
        order.append("first")
        return "first"

    async def second() -> str:
        order.append("second")
        return "second"

    group = retry_group(first, second)

    assert isinstance(group, AsyncRetryGroup)

    result = await group.run(concurrency="sequential")

    assert order == ["first", "second"]
    assert result.ok is True


def test_task_call_passes_keyword_arguments() -> None:
    group = retry_group(task(with_args, value="ab", times=2))

    assert isinstance(group, SyncRetryGroup)
    assert group.run().results == {with_args.__qualname__: "abab"}


def test_task_helper_builds_a_call() -> None:
    call = task(with_args, "a", times=2)

    assert isinstance(call, TaskCall)
    assert call.function is with_args
    assert call.args == ("a",)
    assert call.kwargs == {"times": 2}


def test_task_call_mixes_with_tuples_and_callables() -> None:
    group = retry_group(task(with_args, times=2), (with_args, "b"), ok_one)

    assert group.names == (
        with_args.__qualname__,
        f"{with_args.__qualname__}#2",
        "ok_one",
    )
    assert group.run().results == {
        with_args.__qualname__: "xx",
        f"{with_args.__qualname__}#2": "b",
        "ok_one": 1,
    }


def test_task_call_repeats_its_arguments_on_every_attempt() -> None:
    calls: list[str] = []

    def flaky(
        value: str,
        *,
        suffix: str,
    ) -> str:
        calls.append(value)

        if len(calls) < 3:
            raise ValueError

        return f"{value}{suffix}"

    group = retry_group(task(flaky, "a", suffix="!"), attempts=3, disable_logging=True)

    result = group.run()

    assert result.ok is True
    assert calls == ["a", "a", "a"]
    assert result.results == {flaky.__qualname__: "a!"}


async def test_task_call_works_in_an_async_group() -> None:
    group = retry_group(task(async_with_args, value="c", times=2))

    assert isinstance(group, AsyncRetryGroup)

    result = await group.run()

    assert result.results == {async_with_args.__qualname__: "cc"}


def test_non_callable_task_call_rejected() -> None:
    with pytest.raises(TypeError, match="task 0 must be callable, got str"):
        retry_group(task("not callable"))  # type: ignore[arg-type]


def test_group_rejects_tasks_of_another_kind() -> None:
    group_kind, prepared_tasks = GroupTaskValidator((async_ok,)).validate()

    with pytest.raises(TypeError, match="SyncRetryGroup runs only sync tasks, got async ones"):
        SyncRetryGroup(
            async_ok,
            group_kind=group_kind,
            prepared_tasks=prepared_tasks,
        )


def test_group_subclass_must_declare_its_task_kind() -> None:
    with pytest.raises(TypeError, match="NoKindRetryGroup must define task_kind"):

        class NoKindRetryGroup(RetryGroup[int]): ...


def test_unknown_keyword_argument_suggests_the_option() -> None:
    with pytest.raises(TypeError, match="did you mean `attempts`"):
        retry_group(ok_one, attempt=3)  # type: ignore[call-arg]


def test_concurrency_is_rejected_by_retry() -> None:
    with pytest.raises(
        TypeError,
        match=r"`concurrency` is only supported by `run\(\.\.\.\)` of a retry group$",
    ):
        retry(concurrency="sequential")  # type: ignore[call-arg]


def test_on_error_is_rejected_by_retry() -> None:
    with pytest.raises(
        TypeError,
        match=r"`on_error` is only supported by `run\(\.\.\.\)` of a retry group$",
    ):
        retry(on_error="collect")  # type: ignore[call-arg]


def test_run_option_is_rejected_by_the_group() -> None:
    with pytest.raises(TypeError, match=r"only supported by `run\(\.\.\.\)` of a retry group"):
        retry_group(ok_one, concurrency="sequential")  # type: ignore[call-arg]

    with pytest.raises(TypeError, match=r"only supported by `run\(\.\.\.\)` of a retry group"):
        retry_group(ok_one, on_error="collect")  # type: ignore[call-arg]


def test_sync_run_accepts_concurrency_and_keeps_the_order() -> None:
    order: list[str] = []

    def first() -> str:
        order.append("first")
        return "first"

    def second() -> str:
        order.append("second")
        return "second"

    group = retry_group(first, second)

    result = group.run(concurrency="sequential")

    assert order == ["first", "second"]
    assert result.results == {
        first.__qualname__: "first",
        second.__qualname__: "second",
    }


def test_sync_run_validates_concurrency() -> None:
    group = retry_group(ok_one)

    with pytest.raises(ValueError, match="concurrency must be one of "):
        group.run(concurrency="parallel")  # type: ignore[arg-type]


def test_executor_is_rejected_by_the_group() -> None:
    with pytest.raises(TypeError, match="only supported by `retry_async"):
        retry_group(ok_one, executor=None)  # type: ignore[call-arg]


def test_option_values_are_validated_when_the_group_is_created() -> None:
    with pytest.raises(TypeError, match="attempts must be an int, got str"):
        retry_group(ok_one, attempts="3")  # type: ignore[arg-type]


async def test_run_overlaps_coroutine_tasks() -> None:
    started: list[str] = []
    both_started = asyncio.Event()

    def mark(name: str) -> None:
        started.append(name)

        if len(started) == 2:
            both_started.set()

    async def first() -> str:
        mark("first")
        await asyncio.wait_for(both_started.wait(), timeout=1)
        return "first"

    async def second() -> str:
        mark("second")
        await asyncio.wait_for(both_started.wait(), timeout=1)
        return "second"

    group = retry_group(first, second)

    assert isinstance(group, AsyncRetryGroup)
    assert isinstance(group, RetryGroup)
    assert group.task_kind == "async"

    result = await group.run()

    assert started == ["first", "second"]
    assert result.ok is True
    assert result.results == {first.__qualname__: "first", second.__qualname__: "second"}


async def test_run_uses_the_arguments_of_every_task() -> None:
    group = retry_group((async_with_args, "b", 2), (async_with_args, "c", 1))

    result = await group.run()

    assert result.results == {
        async_with_args.__qualname__: "bb",
        f"{async_with_args.__qualname__}#2": "c",
    }


async def test_run_sequential_runs_tasks_in_order() -> None:
    order: list[str] = []

    async def first() -> str:
        order.append("first:start")
        await asyncio.sleep(0)
        order.append("first:end")
        return "first"

    async def second() -> str:
        order.append("second:start")
        return "second"

    group = retry_group(first, second)

    result = await group.run(concurrency="sequential")

    assert order == ["first:start", "first:end", "second:start"]
    assert result.results == {first.__qualname__: "first", second.__qualname__: "second"}


async def test_run_stops_at_first_failure_and_cancels_siblings() -> None:
    cancelled = asyncio.Event()

    async def slow() -> str:
        while True:
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                cancelled.set()
                raise

    group = retry_group(slow, async_failing, attempts=1, disable_logging=True)

    result = await asyncio.wait_for(group.run(), timeout=2)

    assert result.ok is False
    assert result.failed == "async_failing"
    assert isinstance(result.error, ExceptionGroup)
    assert result.results == {}
    assert cancelled.is_set() is True


async def test_run_concurrent_collects_every_outcome() -> None:
    group = retry_group(async_failing, async_ok, attempts=1, disable_logging=True)

    result = await group.run(on_error="collect")

    assert result.ok is False
    assert list(result.results) == ["async_failing", "async_ok"]
    assert result.results["async_ok"] == "async"
    assert isinstance(result.results["async_failing"], ExceptionGroup)
    assert list(result.errors) == ["async_failing"]


async def test_run_sequential_stops_at_first_failure() -> None:
    calls: list[str] = []

    async def first() -> NoReturn:
        calls.append("first")
        raise ValueError

    group = retry_group(first, async_never_called, attempts=1, disable_logging=True)

    result = await group.run(concurrency="sequential")

    assert calls == ["first"]
    assert result.ok is False
    assert result.failed == first.__qualname__
    assert list(result.errors) == [first.__qualname__]


async def test_run_sequential_collects_every_outcome() -> None:
    group = retry_group(async_failing, async_ok, attempts=1, disable_logging=True)

    result = await group.run(concurrency="sequential", on_error="collect")

    assert result.ok is False
    assert isinstance(result.results["async_failing"], ExceptionGroup)
    assert result.results["async_ok"] == "async"


async def test_run_validates_concurrency() -> None:
    group = retry_group(async_ok)

    with pytest.raises(ValueError, match="concurrency must be one of "):
        await group.run(concurrency="parallel")  # type: ignore[arg-type]


async def test_run_concurrent_propagates_control_flow() -> None:
    async def cancelling() -> NoReturn:
        raise asyncio.CancelledError

    group = retry_group(async_ok, cancelling, attempts=1, disable_logging=True)

    with pytest.RaisesGroup(asyncio.CancelledError):
        await group.run()


async def test_run_sequential_propagates_control_flow() -> None:
    async def cancelling() -> NoReturn:
        raise asyncio.CancelledError

    group = retry_group(cancelling, async_ok, attempts=1, disable_logging=True)

    with pytest.RaisesGroup(asyncio.CancelledError):
        await group.run(concurrency="sequential")


async def test_run_propagates_cancellation_of_the_caller() -> None:
    gate = asyncio.Event()

    async def slow() -> str:
        gate.set()
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.Event().wait()
        return "slow"

    group = retry_group(slow, attempts=1, disable_logging=True)
    run = asyncio.ensure_future(group.run())

    await gate.wait()
    run.cancel()

    with pytest.raises(asyncio.CancelledError):
        await run


async def test_task_outcome_reports_cancellation() -> None:
    async def never() -> None:
        await asyncio.sleep(10)

    task = asyncio.ensure_future(never())
    await asyncio.sleep(0)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    value, error = AsyncRetryGroup._AsyncRetryGroup__get_task_outcome(task)

    assert value is None
    assert isinstance(error, asyncio.CancelledError)

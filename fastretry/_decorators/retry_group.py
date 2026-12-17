"""
Retry group: run several callables, each of them with its own retries.

Exposes :func:`retry_group`, which collects callables into a group where every
task carries the same retry options, so a group behaves like several
independent :func:`~fastretry.retry` calls::

    group = retry_group(fetch_profile, fetch_flags, attempts=3, delay=1.0)
    result = group.run()

    if not result:
        print(f"{result.failed} failed: {result.error!r}")
"""

from typing import (
    TYPE_CHECKING,
    overload,
)

from fastretry._compat.sentinels import (
    UNSET,
)
from fastretry._groups.async_group import (
    AsyncRetryGroup,
)
from fastretry._groups.sync_group import (
    SyncRetryGroup,
)
from fastretry._groups.tasks import (
    GroupTaskValidator,
)
from fastretry._utils.validations import (
    validate_decorator_kwargs,
)

if TYPE_CHECKING:
    from typing import (
        Any,
        Unpack,
    )

    from fastretry._compat.aliases import (
        RetryIfType,
        RetryOnExceptionType,
    )
    from fastretry._compat.sentinels import (
        UnsetType,
    )
    from fastretry._compat.types import (
        RetryGroupKwargs,
    )
    from fastretry._groups.base_group import (
        RetryGroup,
    )
    from fastretry._groups.tasks import (
        AsyncGroupTask,
        GroupTask,
        SyncGroupTask,
    )
    from fastretry._utils.callbacks import (
        RetryCallbacks,
    )
    from fastretry._utils.delays import (
        Delay,
        JitterStrategy,
    )


@overload
def retry_group[R, D](
    *tasks: "AsyncGroupTask[R]",
    return_default_value: D,
    attempts: "int | UnsetType" = UNSET,
    delay: "Delay | UnsetType" = UNSET,
    jitter: "JitterStrategy | UnsetType" = UNSET,
    disable_logging: "bool | UnsetType" = UNSET,
    disable_warnings: "bool | UnsetType" = UNSET,
    retry_on: "RetryOnExceptionType | UnsetType" = UNSET,
    no_retry_on: "RetryOnExceptionType | UnsetType" = UNSET,
    retry_if: "RetryIfType[object] | UnsetType | None" = UNSET,
    callbacks: "RetryCallbacks | UnsetType | None" = UNSET,
) -> "RetryGroup[R | D]": ...


@overload
def retry_group[R](
    *tasks: "AsyncGroupTask[R]",
    attempts: "int | UnsetType" = UNSET,
    return_default_value: "UnsetType" = UNSET,
    delay: "Delay | UnsetType" = UNSET,
    jitter: "JitterStrategy | UnsetType" = UNSET,
    disable_logging: "bool | UnsetType" = UNSET,
    disable_warnings: "bool | UnsetType" = UNSET,
    retry_on: "RetryOnExceptionType | UnsetType" = UNSET,
    no_retry_on: "RetryOnExceptionType | UnsetType" = UNSET,
    retry_if: "RetryIfType[object] | UnsetType | None" = UNSET,
    callbacks: "RetryCallbacks | UnsetType | None" = UNSET,
) -> "RetryGroup[R]": ...


@overload
def retry_group[R, D](
    *tasks: "SyncGroupTask[R]",
    return_default_value: D,
    attempts: "int | UnsetType" = UNSET,
    delay: "Delay | UnsetType" = UNSET,
    jitter: "JitterStrategy | UnsetType" = UNSET,
    disable_logging: "bool | UnsetType" = UNSET,
    disable_warnings: "bool | UnsetType" = UNSET,
    retry_on: "RetryOnExceptionType | UnsetType" = UNSET,
    no_retry_on: "RetryOnExceptionType | UnsetType" = UNSET,
    retry_if: "RetryIfType[object] | UnsetType | None" = UNSET,
    callbacks: "RetryCallbacks | UnsetType | None" = UNSET,
) -> "RetryGroup[R | D]": ...


@overload
def retry_group[R](
    *tasks: "SyncGroupTask[R]",
    attempts: "int | UnsetType" = UNSET,
    return_default_value: "UnsetType" = UNSET,
    delay: "Delay | UnsetType" = UNSET,
    jitter: "JitterStrategy | UnsetType" = UNSET,
    disable_logging: "bool | UnsetType" = UNSET,
    disable_warnings: "bool | UnsetType" = UNSET,
    retry_on: "RetryOnExceptionType | UnsetType" = UNSET,
    no_retry_on: "RetryOnExceptionType | UnsetType" = UNSET,
    retry_if: "RetryIfType[object] | UnsetType | None" = UNSET,
    callbacks: "RetryCallbacks | UnsetType | None" = UNSET,
) -> "RetryGroup[R]": ...


def retry_group(
    *tasks: "GroupTask[Any]",
    **kwargs: "Unpack[RetryGroupKwargs[Any]]",
) -> object:
    """
    Collect callables into a group that runs each of them with retries.

    A group runs every task with its own retry loop, and one ``run()`` gives the
    outcome of all of them. **A group with at least one coroutine function must
    be awaited, a group of plain callables is read at once**::

        group = retry_group(fetch_profile, fetch_flags, attempts=3)
        result = group.run()  # plain callables

        group = retry_group(fetch_profile, fetch_remote, attempts=3)
        result = await group.run()  # at least one coroutine function

    ``run()`` returns a :class:`~fastretry.groups.RetryGroupResult` in both
    cases. Awaiting the outcome of a group of plain callables is allowed and
    changes nothing, while the tasks of a group with a coroutine function start
    only when their run is awaited: an outcome that was never awaited is empty,
    and Python reports its coroutine as never awaited.

    Every task is wrapped exactly like :func:`~fastretry.retry` wraps a single
    callable, so attempts, delays, jitter, ``retry_if``, callbacks and logging
    work per task. A failed task fails the way a single retried call fails:
    after the last attempt its wrapper raises an exception group holding every
    attempt, unless ``return_default_value`` turns the failure into a value::

        group = retry_group(fetch_profile, fetch_flags, attempts=3, delay=1.0)
        result = group.run()

        if result:
            profile = result.results["fetch_profile"]
            flags = result.results["fetch_flags"]

    A task is either a callable that is invoked without arguments, a tuple with
    the callable and the positional arguments it is invoked with, or
    :func:`~fastretry.groups.task`, which also takes keyword arguments. The
    forms can be mixed, and one callable can be run several times::

        group = retry_group((fetch, "profile"), task(fetch, key="flags"), attempts=3)
        result = group.run()

        assert list(result.results) == ["fetch", "fetch#2"]

    A group with at least one coroutine function runs its plain callables in the
    event loop's executor, so they never block the loop and overlap with the
    coroutine tasks. Every task starts at once by default; ask
    ``run(concurrency="sequential")`` to await them in declaration order
    instead.

    The default strategy stops at the first failure, so a group behaves like a
    short circuit and reports which task broke it::

        result = group.run()

        if not result:
            print(f"{result.failed} failed: {result.error!r}")

    With ``on_error="collect"`` every task runs to completion and its outcome
    is collected, so a partially working group still delivers what it managed
    to produce::

        result = group.run(on_error="collect")

        for name, outcome in result.results.items():
            if isinstance(outcome, BaseException):
                print(f"{name} failed: {outcome!r}")

    Parameters
    ----------
    *tasks : GroupTask
        Callables to run, tuples with a callable and its positional arguments,
        or :func:`~fastretry.groups.task` calls that also take keyword
        arguments. A group with at least one coroutine function is run with
        ``await group.run()``; the plain callables of such a group run in the
        event loop's executor.
    **kwargs : Unpack[RetryKwargs[R]]
        Retry options applied to every task, the same as in
        :func:`~fastretry.retry`: ``attempts``, ``delay``, ``jitter``,
        ``disable_logging``, ``disable_warnings``, ``retry_on``,
        ``no_retry_on``, ``retry_if``, ``callbacks`` and
        ``return_default_value``.

    Returns
    -------
    RetryGroup
        Group with one retry loop per task. Call ``run()`` on it: a group of
        plain callables returns a
        :class:`~fastretry.groups.RetryGroupResult` directly, and a group with
        at least one coroutine function returns it through an awaitable result.

    Notes
    -----
    **Awaiting**

    A group becomes asynchronous as soon as one of its tasks is a coroutine
    function, even when every other task is a plain callable, because a
    coroutine can only be awaited from a running event loop. Both cases return
    the same class, so a type checker cannot tell them apart and accepts both
    ``group.run()`` and ``await group.run()``; whether the ``await`` belongs
    there is decided by the tasks, and an outcome that is never awaited stays
    empty.

    **Names**

    Tasks are reported under their qualified names, the value callbacks see
    as ``stats.attempt.fname``. Those names key
    :attr:`~fastretry.groups.RetryGroupResult.results` and
    :attr:`~fastretry.groups.RetryGroupResult.errors`, so a callable passed
    twice — with different arguments, for example — is reported as ``name``,
    ``name#2`` and so on. A ``functools.partial`` contributes the name of
    the callable it wraps.

    **Failures**

    A task that exhausts its attempts is recorded with the exception its retry
    loop raised, which is usually an exception group holding one exception per
    attempt. With ``retry_if`` it holds the
    :class:`~fastretry.exceptions.RetryIfError` markers instead.

    Control-flow outcomes — :exc:`KeyboardInterrupt`, :exc:`SystemExit`,
    :exc:`GeneratorExit` and :exc:`asyncio.CancelledError` — are never
    collected: the group aborts and re-raises the outcome unchanged, so
    pressing Ctrl+C or cancelling the caller is never swallowed. Because a
    retry loop wraps everything it catches, a ``KeyboardInterrupt`` inside a
    task surfaces as the same ``BaseExceptionGroup`` a single retried call
    raises; the group looks through such a group when it decides whether an
    outcome is control flow.

    **Validation**

    A group has no "apply the decorator" step, so option values are validated
    when the group is created, not when it is run: an invalid value, an unknown
    keyword argument, a task that is not callable or a group without tasks
    raise :exc:`TypeError` or :exc:`ValueError` instead of failing inside a
    run. The arguments of a run are validated in the same way.

    """
    validate_decorator_kwargs(
        kwargs=kwargs,
        decorator_name="retry_group",
    )

    validator = GroupTaskValidator(tasks)
    group_kind, prepared_tasks = validator.validate()

    if group_kind == "async":
        return AsyncRetryGroup(
            *tasks,
            group_kind=group_kind,
            prepared_tasks=prepared_tasks,
            **kwargs,
        )
    return SyncRetryGroup(
        *tasks,
        group_kind=group_kind,
        prepared_tasks=prepared_tasks,
        **kwargs,
    )

"""Asynchronous retry group."""

import asyncio
from typing import (
    TYPE_CHECKING,
    override,
)

from fastretry._groups.base_group import (
    RetryGroup,
)
from fastretry._groups.results import (
    PendingGroupResult,
)
from fastretry._retryings.async_retrying import (
    AsyncRetrying,
)
from fastretry._utils.validations import (
    validate_group_options,
)

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Iterable,
    )
    from typing import (
        Any,
        ClassVar,
        Final,
        Unpack,
    )

    from fastretry._compat.aliases import (
        WrappedCoro,
    )
    from fastretry._compat.types import (
        RetryGroupKwargs,
    )
    from fastretry._groups.base_group import (
        GroupConcurrencyType,
        GroupOnErrorType,
    )
    from fastretry._groups.results import (
        RetryGroupResult,
    )
    from fastretry._groups.tasks import (
        GroupTask,
        GroupTaskKind,
        PreparedTask,
    )


class AsyncRetryGroup[R](RetryGroup[R]):
    """
    Retry group with at least one coroutine function.

    Created by :func:`~fastretry.retry_group` when at least one task is a
    coroutine function. A plain callable of such a group runs in the event
    loop's executor, so it never blocks the loop. :meth:`run` starts the tasks
    and returns the outcome through an awaitable result, so it must be awaited:
    ``result = await group.run()``. Every task starts at once by default, and
    ``concurrency="sequential"`` awaits them in declaration order instead.

    Parameters
    ----------
    *tasks : GroupTask
        Coroutine functions to run, tuples with a coroutine function and its
        positional arguments, or ``TaskCall`` objects that also carry keyword
        arguments. Plain callables are allowed as well; they run in an executor.
    group_kind : GroupTaskKind
        Kind detected for ``tasks`` by :func:`~fastretry.retry_group`, which
        passes it on so the group never runs tasks it cannot await.
    prepared_tasks : tuple[PreparedTask, ...]
        Tasks normalized by :func:`~fastretry.retry_group`, which passes them
        on so the tasks are not validated and named a second time.
    **kwargs : Unpack[RetryKwargs]
        Retry options applied to every task, the same as in
        :func:`~fastretry.retry_async`.

    """

    __slots__ = ("_wrappers",)

    task_kind: "ClassVar[str]" = "async"
    """Kind of the tasks this group accepts."""

    @override
    def __init__(
        self,
        *tasks: "GroupTask[R]",
        group_kind: "GroupTaskKind",
        prepared_tasks: "tuple[PreparedTask[R], ...]",
        **kwargs: "Unpack[RetryGroupKwargs[R]]",
    ) -> None:
        super().__init__(
            *tasks,
            group_kind=group_kind,
            prepared_tasks=prepared_tasks,
        )

        self._wrappers: Final[dict[str, Callable[..., WrappedCoro[R]]]] = {
            task.name: AsyncRetrying[..., R](**kwargs).wraps(task.function)
            for task in self._prepared
        }

    @override
    def run(
        self,
        *,
        on_error: "GroupOnErrorType" = "stop",
        concurrency: "GroupConcurrencyType" = "concurrent",
    ) -> "RetryGroupResult":
        """
        Start a run of every task of the group.

        The outcome is ready to be read once the returned object is awaited::

            result = await group.run()

        Awaiting runs the tasks in the current event loop. Reading the outcome
        before the await shows an empty run, because the tasks start only then,
        and a run that is never awaited leaves its coroutine unstarted, which
        Python reports as never awaited.

        Parameters
        ----------
        on_error : GroupOnErrorType, ``optional``
            What to do when a task fails, by default ``"stop"``: the run stops
            at the first failure, the tasks that have not started yet are
            skipped and the tasks that are already running are cancelled.
            ``"collect"`` runs every task to completion and collects the
            outcome of each one instead.
        concurrency : GroupConcurrencyType, ``optional``
            How the tasks are started, by default ``"concurrent"``: every task
            is started at once, so their retries overlap. ``"sequential"``
            awaits the tasks in declaration order, one at a time.

        Returns
        -------
        RetryGroupResult
            Outcome of the run, to be awaited.

        Notes
        -----
        A task that runs in an executor cannot be interrupted: when the run
        stops at the first failure, the outcome of a cancelled executor task is
        dropped, but its thread finishes on its own.

        """
        validate_group_options(
            on_error=on_error,
            concurrency=concurrency,
        )

        coro = (
            self._run_sequential(on_error=on_error)
            if concurrency == "sequential"
            else self._run_concurrent(on_error=on_error)
        )

        return PendingGroupResult(
            ok=False,
            results={},
            errors={},
            failed=None,
            error=None,
            coro=coro,
        )

    async def _run_sequential(
        self,
        *,
        on_error: "GroupOnErrorType",
    ) -> "RetryGroupResult":
        successes: dict[str, object] = {}
        errors: dict[str, BaseException] = {}

        for task in self._prepared:
            try:
                successes[task.name] = await self._wrappers[task.name](*task.args, **task.kwargs)
            except BaseException as exc:
                if self._is_control_flow(exc):
                    raise

                errors[task.name] = exc

                if on_error == "stop":
                    break

        return self._build_result(
            successes=successes,
            errors=errors,
            on_error=on_error,
        )

    async def _run_concurrent(
        self,
        *,
        on_error: "GroupOnErrorType",
    ) -> "RetryGroupResult":
        tasks = {
            task.name: asyncio.ensure_future(self._wrappers[task.name](*task.args, **task.kwargs))
            for task in self._prepared
        }
        return_when = asyncio.FIRST_EXCEPTION if on_error == "stop" else asyncio.ALL_COMPLETED

        try:
            await asyncio.wait(tasks.values(), return_when=return_when)
        except BaseException:
            await self.__cancel_tasks(tasks.values())
            raise

        successes: dict[str, object] = {}
        errors: dict[str, BaseException] = {}

        for name, task in tasks.items():
            if not task.done():
                continue

            value, error = self.__get_task_outcome(task)

            if error is None:
                successes[name] = value
            else:
                errors[name] = error

        await self.__cancel_tasks(tasks.values())

        first = next((name for name in self._names if name in errors), None)

        if first is not None and self._is_control_flow(errors[first]):
            raise errors[first]

        return self._build_result(
            successes=successes,
            errors=errors,
            on_error=on_error,
        )

    @staticmethod
    async def __cancel_tasks(tasks: "Iterable[asyncio.Future[Any]]") -> None:
        pending = [task for task in tasks if not task.done()]

        for task in pending:
            task.cancel()

        if not pending:
            return

        await asyncio.gather(*pending, return_exceptions=True)

    @staticmethod
    def __get_task_outcome(task: "asyncio.Future[Any]") -> "tuple[object, BaseException | None]":
        if task.cancelled():
            return None, asyncio.CancelledError()

        error = task.exception()

        if error is not None:
            return None, error

        return task.result(), None

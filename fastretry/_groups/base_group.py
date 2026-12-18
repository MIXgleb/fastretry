"""Common class of a retry group and the run it performs."""

import asyncio
from abc import (
    ABC,
    abstractmethod,
)
from typing import (
    TYPE_CHECKING,
    assert_never,
    final,
    override,
)

from fastretry._groups.results import (
    RetryGroupResult,
)

if TYPE_CHECKING:
    from collections.abc import (
        Mapping,
    )
    from typing import (
        ClassVar,
        Final,
        Literal,
    )

    from fastretry._groups.tasks import (
        GroupTask,
        GroupTaskKind,
        PreparedTask,
    )


type GroupOnErrorType = Literal["stop", "collect"]
"""
What a retry group does when a task fails.

- ``"stop"`` — the run stops at the first failure: the tasks that have not
  started yet are skipped and the coroutine tasks that are already running are
  cancelled.
- ``"collect"`` — every task runs to completion and its outcome is collected.
"""

type GroupConcurrencyType = Literal["concurrent", "sequential"]
"""
How the coroutine tasks of a retry group are started.

- ``"concurrent"`` — every task is started at once, so their retries overlap.
- ``"sequential"`` — tasks are awaited one after another, in declaration order.
"""

_CONTROL_FLOW: "Final[tuple[type[BaseException], ...]]" = (
    asyncio.CancelledError,
    GeneratorExit,
    KeyboardInterrupt,
    SystemExit,
)
"""Exceptions that abort a group instead of being reported as an outcome."""


class RetryGroup[R](ABC):
    """
    Tasks of a retry group, each of them wrapped by its own retry loop.

    Created by :func:`~fastretry.retry_group`, which normalizes the tasks and
    picks the variant that matches them: a group of plain callables runs the
    tasks one after another and returns the outcome of a run directly, a group
    with at least one coroutine function awaits the tasks, runs its plain
    callables in the event loop's executor, and returns the outcome of a run
    through an awaitable result::

        result = group.run()  # a group of plain callables

        result = await group.run()  # a group with coroutine functions

    Wrapping happens when the group is created, so the retry options are
    validated once and each task keeps its own callbacks, statistics and log
    records.

    Parameters
    ----------
    *tasks : GroupTask
        Callables to run, tuples with a callable and its positional arguments,
        or ``TaskCall`` objects that also carry keyword arguments.
    group_kind : GroupTaskKind
        Kind detected for ``tasks`` by :func:`~fastretry.retry_group`, which
        passes it on, so a group never runs tasks it cannot call.
    prepared_tasks : tuple[PreparedTask, ...]
        Tasks normalized by :func:`~fastretry.retry_group`, which passes them
        on, so the tasks are not validated and named a second time.

    Raises
    ------
    TypeError
        If the tasks do not match the kind of the group.

    Notes
    -----
    Task names are the qualified names of the callables — the same value
    callbacks see as ``stats.attempt.fname``. They key
    :attr:`~fastretry.groups.RetryGroupResult.results` and
    :attr:`~fastretry.groups.RetryGroupResult.errors`, so a callable repeated in
    the group is reported as ``name``, ``name#2`` and so on.

    A group is reusable: every run starts fresh retry loops, so callbacks and
    statistics do not leak between runs.

    """

    __slots__ = (
        "_names",
        "_prepared",
        "_tasks",
    )

    task_kind: "ClassVar[str]" = "base"
    """Kind of the tasks the group runs, checked when the group is created."""

    @override
    def __init_subclass__(cls) -> None:
        """
        Reject a subclass that does not say which tasks it runs.

        Raises
        ------
        TypeError
            If the subclass does not override :attr:`task_kind`.

        """
        super().__init_subclass__()

        if cls.task_kind == "base":
            msg = f"{cls.__name__} must define task_kind"
            raise TypeError(msg)

    def __init__(
        self,
        *tasks: "GroupTask[R]",
        group_kind: "GroupTaskKind",
        prepared_tasks: "tuple[PreparedTask[R], ...]",
    ) -> None:
        if group_kind != self.task_kind:
            msg = (
                f"{type(self).__name__} runs only {self.task_kind} tasks, "
                f"got {group_kind} ones; create the group with retry_group()"
            )
            raise TypeError(msg)

        self._tasks: Final[tuple[GroupTask[R], ...]] = tasks
        self._prepared: Final[tuple[PreparedTask[R], ...]] = prepared_tasks
        self._names: Final[tuple[str, ...]] = tuple(task.name for task in prepared_tasks)

    @final
    def __len__(self) -> int:
        """
        Return the number of tasks in the group.

        Returns
        -------
        int
            Number of tasks.

        """
        return len(self._names)

    @override
    def __repr__(self) -> str:
        """
        Return a concise representation of the group.

        Returns
        -------
        str
            Representation with the task names.

        """
        return f"{type(self).__name__}(\n\ttasks={list(self._names)!r},\n\t)"

    @final
    @property
    def tasks(self) -> "tuple[GroupTask[R], ...]":
        """
        Tasks the group was created with.

        Returns
        -------
        tuple[GroupTask, ...]
            Callables and task tuples, in declaration order.

        """
        return self._tasks

    @final
    @property
    def names(self) -> tuple[str, ...]:
        """
        Names of the tasks, in declaration order.

        Returns
        -------
        tuple[str, ...]
            Unique names used as keys of :attr:`RetryGroupResult.results`.

        """
        return self._names

    @abstractmethod
    def run(
        self,
        *,
        on_error: "GroupOnErrorType" = "stop",
        concurrency: "GroupConcurrencyType" = "concurrent",
    ) -> "RetryGroupResult":
        """
        Run every task of the group, each of them with its own retries.

        A group of plain callables runs the tasks one after another and returns
        the outcome at once. A group with at least one coroutine function
        returns the outcome through an awaitable result, so its run must be
        awaited::

            result = group.run()  # a group of plain callables

            result = await group.run()  # a group with coroutine functions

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
            awaits the tasks in declaration order, one at a time. Only a group
            with coroutine functions can start its tasks together, so the value
            changes nothing for a group of plain callables, which always runs
            them one after another.

        Returns
        -------
        RetryGroupResult
            Outcome of the run, ready to be read after a synchronous run and to
            be awaited after an asynchronous one.

        """
        raise NotImplementedError

    @final
    def _build_result(
        self,
        *,
        successes: "Mapping[str, object]",
        errors: "Mapping[str, BaseException]",
        on_error: "GroupOnErrorType",
    ) -> "RetryGroupResult":
        results: dict[str, object] = {}

        match on_error:
            case "stop":
                results.update(successes)
            case "collect":
                for name in self._names:
                    results[name] = successes[name] if name in successes else errors[name]
            case _:
                assert_never(on_error)

        if not errors:
            return RetryGroupResult(
                ok=True,
                results=results,
                errors={},
                failed=None,
                error=None,
            )

        failed = next(name for name in self._names if name in errors)

        return RetryGroupResult(
            ok=False,
            results=results,
            errors=dict(errors),
            failed=failed,
            error=errors[failed],
        )

    @classmethod
    def _is_control_flow(
        cls,
        exc: BaseException,
    ) -> bool:
        if isinstance(exc, _CONTROL_FLOW):
            return True
        if isinstance(exc, BaseExceptionGroup):
            return any(cls._is_control_flow(inner) for inner in exc.exceptions)
        return False

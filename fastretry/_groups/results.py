"""Outcome of a single retry group run."""

import dataclasses as dc
from typing import (
    TYPE_CHECKING,
    override,
)

if TYPE_CHECKING:
    from collections.abc import (
        Generator,
        Mapping,
    )

    from fastretry._compat.aliases import (
        Coro,
    )


@dc.dataclass(slots=True, frozen=True, eq=False)
class RetryGroupResult:
    """
    Outcome of a single run of a retry group.

    A group of plain callables returns the outcome of the run directly, and a
    group with at least one coroutine function returns it when the run is
    awaited. The object is awaitable in both cases, so ``await`` is allowed
    everywhere and only a group that runs coroutine functions requires it::

        result = group.run()  # a group of plain callables

        result = await group.run()  # a group with coroutine functions

    The tasks of such a group start only when the run is awaited, so an outcome
    that was never awaited stays empty and Python reports its coroutine as never
    awaited when it is collected.

    Outcomes compare and hash by identity: two runs are never equal, and the
    object can be given to :func:`asyncio.gather`, which keys outcomes by
    themselves while waiting for them.

    Attributes
    ----------
    ok : bool
        ``True`` when every task returned a result. The object is truthy in
        that case as well, so ``if result:`` reads naturally.
    results : Mapping[str, object]
        Values returned by the tasks, keyed by task name. With
        ``on_error="collect"`` it also holds the exception of every
        failed task, the way :func:`asyncio.gather` reports outcomes;
        otherwise it holds only the tasks that succeeded.
    errors : Mapping[str, BaseException]
        Exception of every failed task, keyed by task name. When the run was
        stopped by the first failure, this holds only that failure.
    failed : str | None
        Name of the first failed task in declaration order, or ``None`` when
        every task succeeded.
    error : BaseException | None
        Exception raised by the task named in :attr:`failed`, or ``None``
        when every task succeeded. It is the object the task's retry loop
        raised, so it is usually an exception group holding every attempt.

    """

    ok: bool
    results: "Mapping[str, object]"
    errors: "Mapping[str, BaseException]"
    failed: str | None
    error: BaseException | None

    def __await__(self) -> "Generator[object, None, RetryGroupResult]":
        """
        Return the outcome itself, so a synchronous run can be awaited too.

        Returns
        -------
        Generator[object, None, RetryGroupResult]
            Awaitable that completes at once with the outcome.

        Yields
        ------
        Generator[object, None, RetryGroupResult]
            Awaitable that completes at once with the outcome.

        """
        yield from ()
        return self

    def __bool__(self) -> bool:
        """
        Report whether every task succeeded.

        Returns
        -------
        bool
            Value of :attr:`ok`, so ``if result:`` means "nothing failed".

        """
        return self.ok

    def raise_for_error(self) -> None:
        """
        Re-raise the failure reported by the group.

        Handy for a caller that inspected :attr:`results` and then wants the
        group to behave like a single retried call. The exception named by
        :attr:`error` is raised unchanged, so control flow such as
        :exc:`KeyboardInterrupt` is not wrapped.

        """
        if self.error is not None:
            raise self.error


@dc.dataclass(slots=True, frozen=True, repr=False, eq=False)
class PendingGroupResult(RetryGroupResult):
    """
    Outcome of a group with coroutine functions, before the run is awaited.

    Awaiting the object runs the group and gives the real outcome. Until then
    the object carries no data — ``ok`` is ``False`` and ``results`` is empty —
    because the tasks start only when the run is awaited.

    Attributes
    ----------
    coro : Coro[RetryGroupResult]
        Coroutine that runs the group, started by ``await``.

    """

    coro: "Coro[RetryGroupResult]"

    @override
    def __await__(self) -> "Generator[object, None, RetryGroupResult]":
        """
        Run the group and give its outcome.

        Returns
        -------
        Generator[object, None, RetryGroupResult]
            Awaitable that completes with the outcome of the run.

        """
        return self.coro.__await__()

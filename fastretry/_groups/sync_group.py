"""Synchronous retry group."""

from typing import (
    TYPE_CHECKING,
    override,
)

from fastretry._groups.base_group import (
    RetryGroup,
)
from fastretry._retryings.sync_retrying import (
    SyncRetrying,
)
from fastretry._utils.validations import (
    validate_group_options,
)

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
    )
    from typing import (
        ClassVar,
        Final,
        Unpack,
    )

    from fastretry._compat.sentinels import (
        UnsetType,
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


class SyncRetryGroup[R](RetryGroup[R]):
    """
    Retry group of plain callables.

    Created by :func:`~fastretry.retry_group` when no task is a coroutine
    function. Every task is a plain callable, so :meth:`run` calls them one after
    another, in declaration order, and returns the outcome at once.

    Parameters
    ----------
    *tasks : GroupTask
        Callables to run, tuples with a callable and its positional arguments,
        or ``TaskCall`` objects that also carry keyword arguments.
    group_kind : GroupTaskKind
        Kind detected for ``tasks`` by :func:`~fastretry.retry_group`, which
        passes it on so the group never runs tasks it cannot call.
    prepared_tasks : tuple[PreparedTask, ...]
        Tasks normalized by :func:`~fastretry.retry_group`, which passes them
        on so the tasks are not validated and named a second time.
    **kwargs : Unpack[RetryKwargs]
        Retry options applied to every task, the same as in
        :func:`~fastretry.retry`.

    """

    __slots__ = ("_wrappers",)

    task_kind: "ClassVar[str]" = "sync"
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

        self._wrappers: Final[dict[str, Callable[..., R | UnsetType]]] = {
            task.name: SyncRetrying[..., R](**kwargs).wraps(task.function)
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
        Run every task of the group, in declaration order.

        Parameters
        ----------
        on_error : GroupOnErrorType, ``optional``
            What to do when a task fails, by default ``"stop"``: the run stops
            at the first failure and the tasks that have not started yet are
            skipped. ``"collect"`` runs every task to completion and collects
            the outcome of each one instead.
        concurrency : GroupConcurrencyType, ``optional``
            Validated for symmetry with a group of coroutine functions, which
            starts its tasks together by default. Plain callables always run one
            after another, so the value changes nothing here.

        Returns
        -------
        RetryGroupResult
            Outcome of the run, ready to be read at once.

        """
        validate_group_options(
            on_error=on_error,
            concurrency=concurrency,
        )

        successes: dict[str, object] = {}
        errors: dict[str, BaseException] = {}

        for task in self._prepared:
            try:
                successes[task.name] = self._wrappers[task.name](*task.args, **task.kwargs)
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

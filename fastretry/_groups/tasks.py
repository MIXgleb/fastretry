"""Tasks of a retry group: the accepted forms and how they are prepared."""

import dataclasses as dc
import functools
from typing import (
    TYPE_CHECKING,
    cast,
)

from fastretry._compat.functions import (
    is_coroutine_function,
)

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Mapping,
    )
    from typing import (
        Final,
        Literal,
    )

    from fastretry._compat.aliases import (
        Coro,
    )


type GroupTaskKind = Literal["sync", "async"]
"""How the tasks of a retry group are called."""

type SyncGroupTask[R] = Callable[[], R] | tuple[Callable[..., R], *tuple[object, ...]] | TaskCall[R]
"""
Synchronous task of a retry group.

Either a callable that is invoked without arguments, a tuple with the callable
and the positional arguments it is invoked with, or a ``TaskCall`` with
the positional and keyword arguments it is invoked with.
"""

type AsyncGroupTask[R] = (
    Callable[[], Coro[R]] | tuple[Callable[..., Coro[R]], *tuple[object, ...]] | TaskCall[Coro[R]]
)
"""
Asynchronous task of a retry group, awaited like a coroutine function.

Either a coroutine function that is invoked without arguments, a tuple with the
coroutine function and the positional arguments it is invoked with, or a
``TaskCall`` with the positional and keyword arguments it is invoked with.
"""

type GroupTask[R] = AsyncGroupTask[R] | SyncGroupTask[R]
"""Task accepted by :func:`~fastretry.retry_group`."""


def task[R](
    function: "Callable[..., R]",
    /,
    *args: object,
    **kwargs: object,
) -> "TaskCall[R]":
    """
    Package a callable with the arguments every attempt is invoked with.

    Parameters
    ----------
    function : Callable[..., R]
        Callable to run.
    *args : object
        Positional arguments the callable is invoked with.
    **kwargs : object
        Keyword arguments the callable is invoked with.

    Returns
    -------
    TaskCall
        Task of a retry group that passes the arguments on every attempt.

    Notes
    -----
    A task tuple ``(function, *args)`` passes positional arguments only, so a
    call with keywords needs this helper::

        group = retry_group(task(fetch, key="profile"), task(fetch, key="flags"))

    """
    return TaskCall(
        function=function,
        args=args,
        kwargs=kwargs,
    )


@dc.dataclass(slots=True, frozen=True)
class TaskCall[R]:
    """
    Callable of a group task together with the arguments of every attempt.

    Attributes
    ----------
    function : Callable[..., R]
        Callable to run.
    args : tuple[object, ...]
        Positional arguments the callable is invoked with.
    kwargs : Mapping[str, object]
        Keyword arguments the callable is invoked with.

    """

    function: "Callable[..., R]"
    args: "tuple[object, ...]" = ()
    kwargs: "Mapping[str, object]" = dc.field(default_factory=dict)


@dc.dataclass(slots=True, frozen=True)
class PreparedTask[R]:
    """
    Task of a retry group, ready to be called.

    Attributes
    ----------
    name : str
        Unique name of the task, used as the key of the group result.
    function : Callable[..., R]
        Callable to run.
    args : tuple[object, ...]
        Positional arguments the callable is invoked with.
    kwargs : Mapping[str, object]
        Keyword arguments the callable is invoked with.

    """

    name: str
    function: "Callable[..., R]"
    args: "tuple[object, ...]"
    kwargs: "Mapping[str, object]"


class GroupTaskValidator[R]:
    """
    Normalize the tasks of a retry group and detect how they must be called.

    Parameters
    ----------
    tasks : tuple[GroupTask, ...]
        Tasks as they were passed to :func:`~fastretry.retry_group`.

    """

    __slots__ = ("_tasks",)

    def __init__(
        self,
        tasks: "tuple[GroupTask[R], ...]",
    ) -> None:
        self._tasks: Final[tuple[GroupTask[R], ...]] = tasks

    def validate(self) -> "tuple[GroupTaskKind, tuple[PreparedTask[R], ...]]":
        """
        Normalize the tasks of a retry group and detect how they must be run.

        Returns
        -------
        tuple[GroupTaskKind, tuple[PreparedTask, ...]]
            Kind the group must run — ``"async"`` when at least one task is a
            coroutine function, ``"sync"`` otherwise — and the tasks with a
            unique name and their arguments in declaration order.

        Raises
        ------
        ValueError
            If no task is passed, or a task tuple holds no callable.

        Notes
        -----
        A task that is not callable raises :exc:`TypeError`. Names are the
        qualified names of the callables, so a callable repeated with different
        arguments is reported as ``name``, ``name#2`` and so on. A synchronous
        task of an asynchronous group runs in an executor.

        """
        tasks = self._tasks

        if not tasks:
            msg = "retry_group() requires at least one callable"
            raise ValueError(msg)

        prepared: list[PreparedTask[R]] = []
        counts: dict[str, int] = {}
        has_async = False

        for position, raw_task in enumerate(tasks):
            function, args, kwargs = self.__unpack_task(raw_task, position=position)
            base_name = self.__get_task_name(function)
            count = counts[base_name] = counts.get(base_name, 0) + 1
            name = base_name if count == 1 else f"{base_name}#{count}"
            prepared.append(
                PreparedTask[R](
                    name=name,
                    function=function,
                    args=args,
                    kwargs=kwargs,
                ),
            )

            if is_coroutine_function(function):
                has_async = True

        return ("async" if has_async else "sync"), tuple(prepared)

    @staticmethod
    def __unpack_task(
        task: object,
        *,
        position: int,
    ) -> "tuple[Callable[..., R], tuple[object, ...], Mapping[str, object]]":
        kwargs: Mapping[str, object] = {}

        if isinstance(task, TaskCall):
            function: object = task.function
            args = task.args
            kwargs = task.kwargs
        elif isinstance(task, tuple):
            if not task:
                msg = (
                    f"retry_group() task {position} must be a callable or a tuple "
                    "with a callable and its arguments, got an empty tuple"
                )
                raise ValueError(msg)

            function, args = task[0], task[1:]
        else:
            function, args = task, ()

        if not callable(function):
            msg = f"retry_group() task {position} must be callable, got {type(function).__name__}"
            raise TypeError(msg)

        return cast("Callable[..., R]", function), args, kwargs

    @staticmethod
    def __get_task_name(function: "Callable[..., R]") -> str:
        while isinstance(function, functools.partial):
            function = function.func

        name = getattr(function, "__qualname__", None)
        return name if isinstance(name, str) else "<anonymous>"

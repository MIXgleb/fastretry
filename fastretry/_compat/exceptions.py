"""Custom exceptions raised by the retry machinery."""

from typing import (
    TYPE_CHECKING,
)

from fastretry._compat.sentinels import (
    UNSET,
    UnsetType,
)

if TYPE_CHECKING:
    from typing import (
        Final,
    )


class RetryIfError(Exception):
    """
    Synthetic failure describing an outcome that ``retry_if`` asked to repeat.

    The retry decorators never raise it on their own: they create it, so a
    rejected result travels through the same bookkeeping as a raised
    exception. It therefore appears as
    :attr:`~fastretry.callbacks.RetryStats.attempt` ``last_exception`` and in
    the exception group raised after the last attempt.

    An error created for an exception is chained to it through ``__cause__``,
    exactly as ``raise RetryIfError(...) from exc`` would do, so the original
    traceback is preserved.

    Parameters
    ----------
    result : object | UnsetType, ``optional``
        Result returned by the attempt and rejected by the predicate. Pass
        either ``result`` or ``exc``.
    exc : BaseException | UnsetType, ``optional``
        Exception raised by the attempt and accepted for a retry by the
        predicate. Pass either ``result`` or ``exc``.

    Raises
    ------
    TypeError
        If ``result`` and ``exc`` are both omitted or both given.

    """

    __slots__ = (
        "_exception",
        "_result",
    )

    def __init__(
        self,
        *,
        result: object | UnsetType = UNSET,
        exc: BaseException | UnsetType = UNSET,
    ) -> None:
        self._result: Final[object | UnsetType] = result
        self._exception: Final[BaseException | UnsetType] = exc

        if not isinstance(result, UnsetType) and not isinstance(exc, UnsetType):
            msg = "RetryIfError accepts either a result or an exception, not both"
            raise TypeError(msg)

        if not isinstance(result, UnsetType):
            super().__init__(f"retry_if rejected the result: {result!r}")
            return

        if not isinstance(exc, UnsetType):
            super().__init__(f"retry_if asked to retry the exception: {exc!r}")
            self.__cause__ = exc
            return

        msg = "RetryIfError requires either a result or an exception"
        raise TypeError(msg)

    @property
    def result(self) -> object | UnsetType:
        """
        Result rejected by ``retry_if``.

        Returns
        -------
        object | UnsetType
            The rejected value, or ``UNSET`` when the error describes an
            exception instead.

        """
        return self._result

    @property
    def exception(self) -> BaseException | UnsetType:
        """
        Exception that ``retry_if`` asked to retry.

        Returns
        -------
        BaseException | UnsetType
            The accepted exception, or ``UNSET`` when the error describes a
            rejected result instead.

        """
        return self._exception

    @property
    def is_result_rejection(self) -> bool:
        """
        Whether the error describes a rejected result.

        Returns
        -------
        bool
            ``True`` when ``retry_if`` rejected a returned value, ``False``
            when it asked to retry a raised exception.

        """
        return not isinstance(self._result, UnsetType)

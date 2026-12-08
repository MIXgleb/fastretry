"""Tests for the exceptions raised by the retry machinery."""

import traceback

import pytest

from fastretry._compat.exceptions import (
    RetryIfError,
)
from fastretry._compat.sentinels import (
    UnsetType,
)
from fastretry.exceptions import (
    RetryIfError as PublicRetryIfError,
)


def test_public_import() -> None:
    assert PublicRetryIfError is RetryIfError


def test_result_rejection() -> None:
    exc = RetryIfError(result=None)

    assert str(exc) == "retry_if rejected the result: None"
    assert exc.result is None
    assert isinstance(exc.exception, UnsetType)
    assert exc.is_result_rejection is True
    assert exc.__cause__ is None


def test_exception_retry_is_chained_to_the_cause() -> None:
    cause = ValueError("boom")
    exc = RetryIfError(exc=cause)

    assert str(exc) == "retry_if asked to retry the exception: ValueError('boom')"
    assert isinstance(exc.result, UnsetType)
    assert exc.exception is cause
    assert exc.__cause__ is cause
    assert exc.is_result_rejection is False


def test_cause_chain_is_formatted() -> None:
    cause = ValueError("boom")
    exc = RetryIfError(exc=cause)

    text = "".join(traceback.format_exception(exc))

    assert "The above exception was the direct cause" in text
    assert "ValueError: boom" in text


def test_requires_an_outcome() -> None:
    with pytest.raises(TypeError, match="requires either a result or an exception"):
        RetryIfError()


def test_rejects_both_outcomes() -> None:
    with pytest.raises(TypeError, match="not both"):
        RetryIfError(result=1, exc=ValueError())

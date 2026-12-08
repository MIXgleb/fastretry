"""Tests for TypedDict definitions."""

from fastretry._compat.nodes import (
    is_typeddict,
)
from fastretry._compat.types import (
    DefaultsKwargs,
    LoggingDefaultsKwargs,
    RetryDefaultsKwargs,
    RetryKwargs,
    RetryWithExecutorKwargs,
    _LoggingDefaultOptions,
    _RetryDefaultOptions,
    _RetryOptions,
)


def test_retry_options_is_typeddict() -> None:
    assert is_typeddict(_RetryOptions)


def test_retry_kwargs_is_typeddict() -> None:
    assert is_typeddict(RetryKwargs)


def test_retry_defaults_kwargs_is_typeddict() -> None:
    assert is_typeddict(RetryDefaultsKwargs)


def test_logging_kwargs_is_typeddict() -> None:
    assert is_typeddict(LoggingDefaultsKwargs)


def test_defaults_kwargs_is_typeddict() -> None:
    assert is_typeddict(DefaultsKwargs)


def test_retry_kwargs_inherits_options() -> None:
    assert RetryKwargs.__optional_keys__ == frozenset({
        "attempts",
        "return_default_value",
        "delay",
        "jitter",
        "disable_logging",
        "disable_warnings",
        "retry_on",
        "no_retry_on",
        "retry_if",
        "callbacks",
    })


def test_retry_with_executor_kwargs_inherits_options() -> None:
    assert RetryWithExecutorKwargs.__optional_keys__ == frozenset({
        "attempts",
        "return_default_value",
        "delay",
        "jitter",
        "disable_logging",
        "disable_warnings",
        "retry_on",
        "no_retry_on",
        "retry_if",
        "callbacks",
        "executor",
    })


def test_retry_defaults_kwargs_keys() -> None:
    assert RetryDefaultsKwargs.__optional_keys__ == frozenset({
        "attempts",
        "delay",
        "disable_logging",
        "disable_warnings",
        "retry_on",
        "no_retry_on",
        "retry_if",
        "unwrap_single_exception",
        "on_success",
        "on_retry",
        "on_failure",
        "jitter_for_exponential",
        "jitter_for_fixed",
        "async_callback_mode",
    })


def test_logging_kwargs_keys() -> None:
    assert LoggingDefaultsKwargs.__optional_keys__ == frozenset({
        "level_success",
        "level_retry",
        "level_failure",
        "level_sleep",
        "traceback_min_level",
        "install_default_handler",
    })


def test_defaults_kwargs_combines() -> None:
    assert DefaultsKwargs.__optional_keys__ == frozenset({
        "attempts",
        "delay",
        "disable_logging",
        "disable_warnings",
        "retry_on",
        "no_retry_on",
        "retry_if",
        "unwrap_single_exception",
        "on_success",
        "on_retry",
        "on_failure",
        "jitter_for_exponential",
        "jitter_for_fixed",
        "async_callback_mode",
        "level_success",
        "level_retry",
        "level_failure",
        "level_sleep",
        "traceback_min_level",
        "install_default_handler",
    })


def test_retry_options_all_keys_readonly() -> None:
    assert _RetryOptions.__optional_keys__ == frozenset({
        "attempts",
        "return_default_value",
        "delay",
        "jitter",
        "disable_logging",
        "disable_warnings",
        "retry_on",
        "no_retry_on",
        "retry_if",
        "callbacks",
    })


def test_retry_default_options_all_keys_readonly() -> None:
    assert _RetryDefaultOptions.__optional_keys__ == frozenset({
        "attempts",
        "delay",
        "disable_logging",
        "disable_warnings",
        "retry_on",
        "no_retry_on",
        "retry_if",
        "unwrap_single_exception",
        "on_success",
        "on_retry",
        "on_failure",
        "jitter_for_exponential",
        "jitter_for_fixed",
        "async_callback_mode",
    })


def test_logging_default_options_all_keys_readonly() -> None:
    assert _LoggingDefaultOptions.__optional_keys__ == frozenset({
        "level_success",
        "level_retry",
        "level_failure",
        "level_sleep",
        "traceback_min_level",
        "install_default_handler",
    })

"""Tests for the public API surface of the package."""

import importlib
from typing import (
    Final,
)

import pytest

import fastretry

PUBLIC_MODULES: Final[tuple[str, ...]] = (
    "fastretry.callbacks",
    "fastretry.delays",
    "fastretry.groups",
    "fastretry.introspection",
    "fastretry.logging",
)
"""Facade modules that expose part of the API next to the root package."""

RE_EXPORTS: Final[tuple[tuple[str, str, tuple[str, ...]], ...]] = (
    (
        "fastretry.callbacks",
        "fastretry._utils.callbacks",
        (
            "RetryCallbacks",
            "default_on_failure",
            "default_on_retry",
            "default_on_success",
        ),
    ),
    (
        "fastretry.callbacks",
        "fastretry._utils.stats",
        ("RetryStats",),
    ),
    (
        "fastretry.delays",
        "fastretry._utils.delays",
        (
            "Delay",
            "ExponentialDelay",
            "WaitCallable",
        ),
    ),
    (
        "fastretry.groups",
        "fastretry._groups.tasks",
        ("task",),
    ),
    (
        "fastretry.groups",
        "fastretry._groups.results",
        ("RetryGroupResult",),
    ),
    (
        "fastretry.introspection",
        "fastretry._utils.introspection",
        (
            "get_active_runs",
            "get_current_run_id",
            "get_current_stats",
            "get_stats_by_run_id",
            "get_stats_for",
            "is_retrying",
        ),
    ),
    (
        "fastretry.introspection",
        "fastretry._utils.stats",
        ("RetryStats",),
    ),
    (
        "fastretry.logging",
        "fastretry._utils.logs",
        (
            "FASTRETRY_LOGGER_NAME",
            "LogLevel",
        ),
    ),
)
"""Facade module, implementation module and the names forwarded between them."""


def test_root_exports_core_api_only() -> None:
    """The root package exposes only the decorators and the global config."""
    assert set(fastretry.__all__) == {"config", "retry", "retry_async", "retry_group"}


@pytest.mark.parametrize("module_name", PUBLIC_MODULES)
def test_public_module_exports_every_listed_name(module_name: str) -> None:
    """Every name listed in ``__all__`` is present on the module."""
    module = importlib.import_module(module_name)

    assert module.__all__

    for name in module.__all__:
        assert hasattr(module, name), f"{module_name}.{name} is missing"


@pytest.mark.parametrize(("facade_name", "impl_name", "names"), RE_EXPORTS)
def test_facade_forwards_implementation(
    facade_name: str,
    impl_name: str,
    names: tuple[str, ...],
) -> None:
    """Facades re-export the very objects defined by the internal modules."""
    facade = importlib.import_module(facade_name)
    impl = importlib.import_module(impl_name)

    for name in names:
        forwarded = getattr(facade, name)

        assert forwarded is getattr(impl, name), f"{facade_name}.{name} is not forwarded"

"""Tests for the shared type aliases."""

from typing import (
    TypeAliasType,
    get_args,
)

from fastretry._compat import (
    aliases,
)


def test_aliases_are_type_alias_objects() -> None:
    assert isinstance(aliases.Coro, TypeAliasType)
    assert isinstance(aliases.CoroType, TypeAliasType)
    assert isinstance(aliases.WrappedCoro, TypeAliasType)
    assert isinstance(aliases.RetryIfType, TypeAliasType)
    assert isinstance(aliases.RetryOnExceptionType, TypeAliasType)


def test_retry_if_type_is_generic_over_the_result() -> None:
    assert len(aliases.RetryIfType.__type_params__) == 1
    assert get_args(aliases.RetryIfType[int]) == (int,)


def test_typing_only_names_are_not_imported_at_runtime() -> None:
    assert "Coroutine" not in vars(aliases)
    assert "UnsetType" not in vars(aliases)
    assert "types" not in vars(aliases)

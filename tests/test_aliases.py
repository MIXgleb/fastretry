"""Tests for the shared type aliases."""

from typing import (
    TypeAliasType,
)

from fastretry._compat import (
    aliases,
)


def test_aliases_are_type_alias_objects() -> None:
    assert isinstance(aliases.Coro, TypeAliasType)
    assert isinstance(aliases.CoroType, TypeAliasType)
    assert isinstance(aliases.WrappedCoro, TypeAliasType)
    assert isinstance(aliases.RetryOnExceptionType, TypeAliasType)


def test_typing_only_names_are_not_imported_at_runtime() -> None:
    assert "Coroutine" not in vars(aliases)
    assert "UnsetType" not in vars(aliases)
    assert "types" not in vars(aliases)

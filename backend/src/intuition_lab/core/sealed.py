"""`SealedOutcome`: an unrevealed outcome that cannot be logged or serialized by accident.

This guards against accidental leaks (logging, f-strings, pickling). It is not a security
boundary against code that deliberately imports `VAULT_TOKEN`; the architecture test restricts
which modules may do so.
"""

from __future__ import annotations

from typing import NoReturn

from .types import Label

_TOKEN = object()
VAULT_TOKEN = _TOKEN  # only `storage.vault` may import this name (architecture test)


class SealedOutcome:
    __slots__ = ("_value",)

    def __init__(self, value: Label) -> None:
        if value not in ("RED", "BLACK"):
            raise ValueError("outcome must be RED or BLACK")
        self._value: Label = value

    def unwrap(self, token: object) -> Label:
        if token is not _TOKEN:
            raise PermissionError("a sealed outcome can only be opened by the outcome vault")
        return self._value

    def __repr__(self) -> str:
        return "<sealed>"

    def __str__(self) -> str:
        return "<sealed>"

    def __format__(self, format_spec: str) -> str:
        return "<sealed>"

    def __reduce__(self) -> NoReturn:
        raise TypeError("a sealed outcome cannot be pickled")

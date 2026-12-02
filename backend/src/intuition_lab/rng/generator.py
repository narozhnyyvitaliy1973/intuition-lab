"""CSPRNG outcome generator: one bit, 0 -> RED, 1 -> BLACK. No seeds, no caching."""

from __future__ import annotations

import secrets
from collections.abc import Callable

from ..core.sealed import SealedOutcome


def _os_bit() -> int:
    return secrets.randbits(1)


def jitter_seconds(low_s: float, high_s: float) -> float:
    """Inter-trial interval drawn uniformly in [low, high] (1 ms steps) from the OS CSPRNG.

    Separate calls to `secrets`; it shares nothing with the outcome draw.
    """
    span_ms = max(0, round((high_s - low_s) * 1000))
    return low_s + secrets.randbelow(span_ms + 1) / 1000


class CsprngGenerator:
    def __init__(self, bit_source: Callable[[], int] = _os_bit) -> None:
        self._bit_source = bit_source

    def draw(self) -> SealedOutcome:
        bit = self._bit_source()
        if bit not in (0, 1):
            raise ValueError("bit source must return 0 or 1")
        return SealedOutcome("RED" if bit == 0 else "BLACK")

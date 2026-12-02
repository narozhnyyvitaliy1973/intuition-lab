"""Per-capture marker nonce (design section 6.4, requirement 8).

The firmware marker is one byte, so a nonce is NOT globally unique. The rule "differs from the
immediately preceding capture's nonce" deterministically detects the only stale buffer the device
can hold (the previous capture), unless another controller shares the device.
"""

from __future__ import annotations

import random


class NonceAllocator:
    def __init__(
        self,
        low: int = 1,
        high: int = 254,
        previous: int | None = None,
        rng: random.Random | None = None,
    ) -> None:
        if not 0 <= low < high <= 255:
            raise ValueError("nonce range must satisfy 0 <= low < high <= 255")
        self._low = low
        self._high = high
        self._previous = previous
        self._rng = rng or random.Random()

    @property
    def previous(self) -> int | None:
        return self._previous

    def next(self) -> int:
        while True:
            candidate = self._rng.randint(self._low, self._high)
            if candidate != self._previous:
                self._previous = candidate
                return candidate

"""Clocks: the only module allowed to read `time` / `datetime` (design section 3.2).

* `SystemClock`  - real time, real sleeping.
* `VirtualClock` - deterministic accelerated time for tests and simulations; `sleep` never waits.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol

ClockKind = Literal["system", "virtual"]
VIRTUAL_UTC_BASE = "2000-01-01T00:00:00.000Z"


def format_utc(moment: datetime) -> str:
    """UTC ISO-8601 with millisecond precision and a trailing Z."""
    moment = moment.astimezone(UTC)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


def parse_utc(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=UTC)


class Clock(Protocol):
    @property
    def kind(self) -> ClockKind: ...

    @property
    def run_id(self) -> str: ...

    def utc_iso(self) -> str: ...

    def mono_ns(self) -> int: ...

    async def sleep(self, seconds: float) -> None: ...


class SystemClock:
    def __init__(self) -> None:
        self._run_id = uuid.uuid4().hex[:16]

    @property
    def kind(self) -> ClockKind:
        return "system"

    @property
    def run_id(self) -> str:
        return self._run_id

    def utc_iso(self) -> str:
        return format_utc(datetime.now(UTC))

    def mono_ns(self) -> int:
        return time.monotonic_ns()

    async def sleep(self, seconds: float) -> None:
        if seconds > 0:
            await asyncio.sleep(seconds)


class VirtualClock:
    """Deterministic clock. Every `mono_ns()` read advances time by `tick_ns` so readings are
    strictly increasing; `sleep(s)` advances time by `s` seconds without waiting."""

    def __init__(
        self,
        utc_base: str = VIRTUAL_UTC_BASE,
        tick_ns: int = 1_000_000,
        run_id: str | None = None,
    ) -> None:
        if tick_ns <= 0:
            raise ValueError("tick_ns must be positive")
        self._base = parse_utc(utc_base)
        self._tick_ns = tick_ns
        self._m = 0
        self._run_id = run_id or uuid.uuid4().hex[:16]

    @property
    def kind(self) -> ClockKind:
        return "virtual"

    @property
    def run_id(self) -> str:
        return self._run_id

    def peek_ns(self) -> int:
        """Current virtual monotonic time without advancing it."""
        return self._m

    def mono_ns(self) -> int:
        value = self._m
        self._m += self._tick_ns
        return value

    def utc_iso(self) -> str:
        return format_utc(self._base + timedelta(microseconds=self._m // 1000))

    async def sleep(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("seconds must be non-negative")
        self._m += round(seconds * 1_000_000_000)

    def new_run(self, downtime_s: float = 0.0) -> None:
        """Simulate a restart/reboot: new run id, monotonic origin reset, UTC keeps flowing."""
        if downtime_s < 0:
            raise ValueError("downtime_s must be non-negative")
        elapsed_us = self._m // 1000 + round(downtime_s * 1_000_000)
        self._base = self._base + timedelta(microseconds=elapsed_us)
        self._m = 0
        self._run_id = uuid.uuid4().hex[:16]

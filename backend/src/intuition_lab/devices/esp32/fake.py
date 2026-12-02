"""In-process FAKE of the ESP32 firmware behavior, for tests and hardware-free CLI checks.

This is a software simulation of the documented protocol. Data produced through it are NEVER real
measurements; `Esp32Source` labels them `simulated`.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from ...core.clock import Clock
from ...core.errors import DeviceError
from ...signal.payload import Row, build_payload
from .transport import TransportKind

_INTERVAL_NS = 20_000_000  # firmware: 50 Hz nominal
_BUFFER_ROWS = 600  # firmware: 600-sample buffer


@dataclass(slots=True)
class FakeFaults:
    drop_s: bool = False  # lost `S`: device keeps the previous buffer (stale payload)
    drop_e: bool = False  # lost `E`: device keeps recording until the buffer is full
    drop_m: bool = False  # lost marker commands
    fail_tcp: str | None = None  # "timeout" | "unreachable"
    corrupt_every: int = 0  # replace every k-th line with garbage
    truncate_rows: int | None = None  # deliver only the first k rows


@dataclass(slots=True)
class FakeEsp32Transport:
    clock: Clock
    faults: FakeFaults = field(default_factory=FakeFaults)
    seed: int = 7
    sent: list[bytes] = field(default_factory=list)

    _t_start: int | None = None
    _t_stop: int | None = None
    _recording: bool = False
    _marker_events: list[tuple[int, int]] = field(default_factory=list)

    @property
    def kind(self) -> TransportKind:
        return "fake"

    async def send_udp(self, data: bytes) -> None:
        now = self.clock.mono_ns()
        self.sent.append(data)
        command = data[:1]
        if command == b"S" and not self.faults.drop_s:
            self._t_start = now  # firmware: `S` resets the buffer and restarts recording
            self._t_stop = None
            self._recording = True
            self._marker_events = [(now, 0)]
        elif command == b"E" and not self.faults.drop_e:
            if self._recording:
                self._t_stop = now
            self._recording = False
        elif data.startswith(b"M:") and not self.faults.drop_m and self._recording:
            try:
                marker = int(data[2:].decode("ascii")) & 0xFF
            except ValueError:
                return
            self._marker_events.append((now, marker))

    def _rows(self, now: int) -> list[Row]:
        if self._t_start is None:
            return []
        end = now if self._recording else (self._t_stop if self._t_stop is not None else now)
        count = min(_BUFFER_ROWS, max(0, (end - self._t_start) // _INTERVAL_NS))
        rng = random.Random(f"{self.seed}:{self._t_start}")
        level = 2000
        rows: list[Row] = []
        for index in range(count):
            level += rng.randint(-2, 2)
            level = max(100, min(4000, level))
            sample_time = self._t_start + (index + 1) * _INTERVAL_NS
            marker = 0
            for event_time, event_marker in self._marker_events:
                if event_time <= sample_time:
                    marker = event_marker
            rows.append(Row(ms=index * 20, value=level, marker=marker))
        return rows

    async def fetch_tcp(self, timeout_s: float) -> bytes:
        if self.faults.fail_tcp == "timeout":
            raise DeviceError("timeout", "TCP connect timed out (fake)")
        if self.faults.fail_tcp == "unreachable":
            raise DeviceError("unreachable", "TCP connect failed (fake)")
        rows = self._rows(self.clock.mono_ns())
        if self.faults.truncate_rows is not None:
            rows = rows[: self.faults.truncate_rows]
        payload = build_payload(rows)
        step = self.faults.corrupt_every
        if step > 0:
            lines = payload.split(b"\n")
            for i in range(step - 1, len(lines) - 1, step):
                lines[i] = b"garbage"
            payload = b"\n".join(lines)
        return payload

    async def close(self) -> None:
        return None

from __future__ import annotations

import asyncio

from hypothesis import given
from hypothesis import strategies as st

from intuition_lab.core.clock import SystemClock, VirtualClock, parse_utc


def test_system_clock_monotonic_and_utc_format() -> None:
    clock = SystemClock()
    a, b = clock.mono_ns(), clock.mono_ns()
    assert b >= a
    assert clock.kind == "system" and len(clock.run_id) == 16
    assert clock.utc_iso().endswith("Z")
    parse_utc(clock.utc_iso())


@given(st.lists(st.floats(min_value=0, max_value=100, allow_nan=False), max_size=30))
def test_virtual_clock_strictly_increasing_and_sleep_exact(sleeps: list[float]) -> None:
    clock = VirtualClock(tick_ns=1000)
    last = -1
    for seconds in sleeps:
        before = clock.peek_ns()
        asyncio.run(clock.sleep(seconds))
        assert clock.peek_ns() - before == round(seconds * 1_000_000_000)
        reading = clock.mono_ns()
        assert reading > last
        last = reading


def test_virtual_sleep_does_not_wait() -> None:
    clock = VirtualClock()
    real = SystemClock()
    start = real.mono_ns()
    asyncio.run(clock.sleep(3600))
    assert real.mono_ns() - start < 1_000_000_000
    assert clock.peek_ns() == 3600 * 1_000_000_000


def test_new_run_resets_monotonic_and_keeps_utc_flowing() -> None:
    clock = VirtualClock()
    asyncio.run(clock.sleep(10))
    utc_before = parse_utc(clock.utc_iso())
    run_before = clock.run_id
    clock.new_run(downtime_s=5)
    assert clock.run_id != run_before
    assert clock.peek_ns() == 0
    assert (parse_utc(clock.utc_iso()) - utc_before).total_seconds() == 5

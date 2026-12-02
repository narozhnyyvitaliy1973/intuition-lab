"""Adapter behavior against the in-process fake firmware (no hardware)."""

from __future__ import annotations

import asyncio
from itertools import pairwise

import pytest

from intuition_lab.core.clock import VirtualClock
from intuition_lab.core.errors import DeviceError
from intuition_lab.core.hashing import sha256_hex
from intuition_lab.core.types import CaptureSpec
from intuition_lab.devices.esp32.adapter import Esp32Source
from intuition_lab.devices.esp32.config import Esp32Config
from intuition_lab.devices.esp32.fake import FakeEsp32Transport, FakeFaults
from intuition_lab.devices.esp32.nonce import NonceAllocator
from intuition_lab.signal.payload import parse_payload
from intuition_lab.signal.quality import CaptureMeta, QcParams, evaluate_qc

SPEC = CaptureSpec.from_seconds(6.0)


def _setup(
    faults: FakeFaults | None = None,
) -> tuple[Esp32Source, FakeEsp32Transport, VirtualClock]:
    clock = VirtualClock()
    transport = FakeEsp32Transport(clock=clock, faults=faults or FakeFaults())
    source = Esp32Source(Esp32Config(host="fake"), transport, clock)
    return source, transport, clock


def _qc(raw, prev=None):  # type: ignore[no-untyped-def]
    meta = CaptureMeta(
        payload_sha256=sha256_hex(raw.payload),
        prev_payload_sha256=prev,
        nonce=raw.nonce,
        t_start_mono_ns=raw.t_start_mono_ns,
        t_stop_mono_ns=raw.t_stop_mono_ns,
    )
    return evaluate_qc(parse_payload(raw.payload), meta, QcParams(n_samples=SPEC.n_samples))


def test_nominal_capture_passes_qc_and_command_order() -> None:
    source, transport, _ = _setup()
    raw = asyncio.run(source.acquire(SPEC))
    result = _qc(raw)
    assert result.verdict == "pass", result.reasons
    commands = [c[:1] for c in transport.sent]
    assert commands == [b"S"] * 3 + [b"M"] * 3 + [b"E"] * 3
    assert transport.sent[3] == f"M:{raw.nonce}".encode()
    assert raw.t_stop_mono_ns - raw.t_start_mono_ns >= 6.5e9


def test_fake_transport_never_labelled_as_real() -> None:
    source, _, _ = _setup()
    assert source.provenance == "simulated"


def test_stale_buffer_when_start_is_lost_is_rejected() -> None:
    source, transport, _ = _setup()
    first = asyncio.run(source.acquire(SPEC))
    transport.faults.drop_s = True
    second = asyncio.run(source.acquire(SPEC))
    reasons = _qc(second, prev=sha256_hex(first.payload)).reasons
    assert "stale_payload" in reasons
    assert "nonce_fraction_low" in reasons  # the old buffer carries the previous nonce


def test_lost_stop_gives_extra_rows_but_first_n_window() -> None:
    source, _, _ = _setup(FakeFaults(drop_e=True))
    raw = asyncio.run(source.acquire(SPEC))
    parsed = parse_payload(raw.payload)
    assert len(parsed.rows) >= SPEC.n_samples


def test_lost_marker_detected() -> None:
    source, _, _ = _setup(FakeFaults(drop_m=True))
    raw = asyncio.run(source.acquire(SPEC))
    assert "nonce_fraction_low" in _qc(raw).reasons


def test_corrupt_and_truncated_payloads_fail_qc() -> None:
    source, _, _ = _setup(FakeFaults(corrupt_every=50))
    assert "malformed_lines" in _qc(asyncio.run(source.acquire(SPEC))).reasons
    source, _, _ = _setup(FakeFaults(truncate_rows=100))
    assert "too_few_rows" in _qc(asyncio.run(source.acquire(SPEC))).reasons


def test_download_retried_without_resending_start() -> None:
    source, transport, _ = _setup(FakeFaults(fail_tcp="timeout"))
    with pytest.raises(DeviceError) as info:
        asyncio.run(source.acquire(SPEC))
    assert info.value.kind == "timeout"
    assert sum(1 for c in transport.sent if c == b"S") == 3  # only the initial burst


def test_nonce_differs_from_previous() -> None:
    allocator = NonceAllocator(previous=5)
    values = [allocator.next() for _ in range(500)]
    assert values[0] != 5
    assert all(a != b for a, b in pairwise(values))
    assert all(1 <= v <= 254 for v in values)


def test_config_validation() -> None:
    from intuition_lab.core.errors import ConfigError

    with pytest.raises(ConfigError):
        Esp32Config(host="")
    with pytest.raises(ConfigError):
        Esp32Config(host="dev ice")
    with pytest.raises(ConfigError):
        Esp32Config(host="device", udp_port=0)
    assert Esp32Config(host="device").start_uncertainty_ms == 60

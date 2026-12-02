"""Real-device test. Skipped unless IL_RUN_HARDWARE=1 and IL_ESP32_HOST (or .env.local) is set."""

from __future__ import annotations

import asyncio

import pytest

from intuition_lab.config import load_settings
from intuition_lab.core.clock import SystemClock
from intuition_lab.core.types import CaptureSpec
from intuition_lab.device_cli import evaluate_capture
from intuition_lab.devices.esp32.adapter import Esp32Source
from intuition_lab.devices.esp32.config import Esp32Config
from intuition_lab.devices.esp32.transport import SocketTransport


@pytest.mark.hardware
def test_real_esp32_short_capture() -> None:
    settings = load_settings()
    assert settings.esp32_host, "set IL_ESP32_HOST"
    cfg = Esp32Config(
        host=settings.esp32_host,
        udp_port=settings.esp32_udp_port,
        tcp_port=settings.esp32_tcp_port,
    )
    source = Esp32Source(cfg, SocketTransport(cfg.host, cfg.udp_port, cfg.tcp_port), SystemClock())
    spec = CaptureSpec.from_seconds(2.0)
    raw = asyncio.run(source.acquire(spec))
    assert source.provenance == "esp32"
    _, qc, _ = evaluate_capture(raw, spec, None)
    assert qc.verdict == "pass", qc.reasons

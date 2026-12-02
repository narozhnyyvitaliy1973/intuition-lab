"""ESP32 connection and timing configuration."""

from __future__ import annotations

from dataclasses import dataclass

from ...core.errors import ConfigError


@dataclass(frozen=True, slots=True)
class Esp32Config:
    host: str
    udp_port: int = 4210
    tcp_port: int = 12345
    udp_repeats: int = 3
    udp_repeat_gap_s: float = 0.03
    settle_s: float = 0.35
    stop_margin_s: float = 0.5
    tcp_timeout_s: float = 4.0
    download_retries: int = 2

    def __post_init__(self) -> None:
        if not self.host or any(ch.isspace() for ch in self.host):
            raise ConfigError("ESP32 host must be a non-empty address without whitespace")
        for name, port in (("UDP", self.udp_port), ("TCP", self.tcp_port)):
            if not 1 <= port <= 65535:
                raise ConfigError(f"{name} port must be between 1 and 65535")
        if self.udp_repeats < 1 or self.download_retries < 0:
            raise ConfigError("udp_repeats must be >= 1 and download_retries >= 0")
        if min(self.udp_repeat_gap_s, self.settle_s, self.stop_margin_s) < 0:
            raise ConfigError("timing values must be non-negative")
        if self.tcp_timeout_s <= 0:
            raise ConfigError("tcp_timeout_s must be positive")

    @property
    def start_uncertainty_ms(self) -> int:
        """Upper bound of the start-time uncertainty caused by repeated `S` commands."""
        return round((self.udp_repeats - 1) * self.udp_repeat_gap_s * 1000)

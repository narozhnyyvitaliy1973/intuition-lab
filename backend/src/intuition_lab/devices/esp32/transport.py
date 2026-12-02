"""Network transport to the ESP32: UDP commands and TCP payload download."""

from __future__ import annotations

import asyncio
import contextlib
import socket
from typing import Literal, Protocol

from ...core.errors import DeviceError

TransportKind = Literal["socket", "fake"]


class Esp32Transport(Protocol):
    @property
    def kind(self) -> TransportKind: ...

    async def send_udp(self, data: bytes) -> None: ...

    async def fetch_tcp(self, timeout_s: float) -> bytes: ...

    async def close(self) -> None: ...


class SocketTransport:
    """Real sockets. Error messages never contain the device address."""

    def __init__(self, host: str, udp_port: int, tcp_port: int) -> None:
        self._host = host
        self._udp_port = udp_port
        self._tcp_port = tcp_port
        self._udp: socket.socket | None = None

    @property
    def kind(self) -> TransportKind:
        return "socket"

    async def send_udp(self, data: bytes) -> None:
        try:
            if self._udp is None:
                self._udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._udp.sendto(data, (self._host, self._udp_port))
        except OSError as exc:
            raise DeviceError(
                "unreachable",
                f"UDP send failed: {exc.strerror or type(exc).__name__}",
                hint="Check the device power, the Wi-Fi network and IL_ESP32_HOST.",
            ) from exc

    async def fetch_tcp(self, timeout_s: float) -> bytes:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self._host, self._tcp_port), timeout_s
            )
        except TimeoutError as exc:  # must precede OSError: TimeoutError is an OSError subclass
            raise DeviceError(
                "timeout",
                "TCP connect timed out",
                hint="Is the ESP32 powered and on the same network? Check IL_ESP32_HOST.",
            ) from exc
        except OSError as exc:
            raise DeviceError(
                "unreachable",
                f"TCP connect failed: {exc.strerror or type(exc).__name__}",
                hint="Check the device power, the Wi-Fi network, IL_ESP32_HOST and the TCP port.",
            ) from exc

        chunks: list[bytes] = []

        async def _read_all() -> None:
            while True:
                chunk = await reader.read(4096)
                if not chunk:
                    return
                chunks.append(chunk)

        try:
            await asyncio.wait_for(_read_all(), timeout_s)
        except TimeoutError as exc:
            raise DeviceError("timeout", "TCP download timed out") from exc
        except OSError as exc:
            raise DeviceError(
                "protocol", f"TCP read failed: {exc.strerror or type(exc).__name__}"
            ) from exc
        finally:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()
        return b"".join(chunks)

    async def close(self) -> None:
        if self._udp is not None:
            self._udp.close()
            self._udp = None

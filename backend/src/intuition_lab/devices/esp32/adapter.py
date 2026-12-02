"""ESP32 signal source (design section 6.3).

Flow per capture: choose nonce -> `S` burst -> `M:<nonce>` burst -> wait the window -> `E` ->
settle -> download (retry the download only, never resend `S`). The complete payload is returned
verbatim; parsing and quality evaluation happen later on the stored bytes.
"""

from __future__ import annotations

from ...core.clock import Clock
from ...core.errors import DeviceError
from ...core.types import CaptureSpec, MetaValue, Provenance, RawCapture, SourceInfo
from .config import Esp32Config
from .nonce import NonceAllocator
from .transport import Esp32Transport


class Esp32Source:
    def __init__(
        self,
        config: Esp32Config,
        transport: Esp32Transport,
        clock: Clock,
        nonces: NonceAllocator | None = None,
    ) -> None:
        self._cfg = config
        self._transport = transport
        self._clock = clock
        self._nonces = nonces or NonceAllocator()

    @property
    def provenance(self) -> Provenance:
        # Data that came through the in-process fake are never labelled as real device data.
        return "esp32" if self._transport.kind == "socket" else "simulated"

    @property
    def last_nonce(self) -> int | None:
        return self._nonces.previous

    async def open(self) -> SourceInfo:
        return SourceInfo(
            name="esp32",
            provenance=self.provenance,
            details={
                "transport": self._transport.kind,
                "udp_port": self._cfg.udp_port,
                "tcp_port": self._cfg.tcp_port,
            },
        )

    async def close(self) -> None:
        await self._transport.close()

    async def _send_burst(self, data: bytes, *, first_done: list[int] | None = None) -> None:
        cfg = self._cfg
        for index in range(cfg.udp_repeats):
            await self._transport.send_udp(data)
            if index == 0 and first_done is not None:
                first_done.append(self._clock.mono_ns())
            if index < cfg.udp_repeats - 1:
                await self._clock.sleep(cfg.udp_repeat_gap_s)

    async def acquire(self, spec: CaptureSpec) -> RawCapture:
        cfg = self._cfg
        nonce = self._nonces.next()
        t_start = self._clock.mono_ns()

        await self._send_burst(b"S")
        await self._send_burst(f"M:{nonce}".encode("ascii"))

        target_ns = t_start + round((spec.window_s + cfg.stop_margin_s) * 1_000_000_000)
        remaining_s = (target_ns - self._clock.mono_ns()) / 1_000_000_000
        await self._clock.sleep(max(0.0, remaining_s))

        stopped_at: list[int] = []
        await self._send_burst(b"E", first_done=stopped_at)
        t_stop = stopped_at[0]

        await self._clock.sleep(cfg.settle_s)
        payload = await self._download()

        meta: dict[str, MetaValue] = {
            "transport": self._transport.kind,
            "udp_repeats": cfg.udp_repeats,
            "udp_gap_ms": round(cfg.udp_repeat_gap_s * 1000),
            "start_uncertainty_ms": cfg.start_uncertainty_ms,
            "window_s": spec.window_s,
            "stop_margin_s": cfg.stop_margin_s,
            "settle_s": cfg.settle_s,
        }
        return RawCapture(
            payload=payload,
            t_start_mono_ns=t_start,
            t_stop_mono_ns=t_stop,
            run_id=self._clock.run_id,
            nonce=nonce,
            source_meta=meta,
        )

    async def _download(self) -> bytes:
        last_error: DeviceError | None = None
        for attempt in range(self._cfg.download_retries + 1):
            try:
                return await self._transport.fetch_tcp(self._cfg.tcp_timeout_s)
            except DeviceError as exc:
                last_error = exc
                if attempt < self._cfg.download_retries:
                    await self._clock.sleep(0.2)
        assert last_error is not None
        raise last_error

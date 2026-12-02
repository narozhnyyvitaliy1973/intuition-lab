"""Ports: the interfaces the engine depends on (design section 2.3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .sealed import SealedOutcome
from .types import (
    CaptureSpec,
    ClockSample,
    Label,
    Provenance,
    RawCapture,
    RevealResult,
    SourceInfo,
    TrialRow,
    Window,
)


class SignalSource(Protocol):
    @property
    def provenance(self) -> Provenance: ...

    async def open(self) -> SourceInfo: ...

    async def acquire(self, spec: CaptureSpec) -> RawCapture:
        """Raises `DeviceError` on failure."""
        ...

    async def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class QcOutcome:
    """Result of parsing + QC over the STORED payload (pure)."""

    verdict: str  # "pass" | "fail"
    qc: dict[str, object]
    parser_version: str
    qc_version: str
    window: Window | None


class CaptureEvaluator(Protocol):
    def evaluate(self, raw: RawCapture, prev_payload_sha256: str | None) -> QcOutcome: ...


@dataclass(frozen=True, slots=True)
class PredictionOut:
    label: Label
    score_fixed: int
    features: list[int]
    model_sha256: str


class Predictor(Protocol):
    """Pure: sees only the current window (and its own frozen artifact)."""

    def predict(self, window: Window) -> PredictionOut: ...


class TrialStorePort(Protocol):
    """Durable trial transitions; one write transaction per call (design section 4.2)."""

    def create_trial(self, sample: ClockSample, session_id: str, model_id: str | None) -> str: ...

    def start_capture(self, sample: ClockSample, trial_id: str, nonce: int | None) -> None: ...

    def store_capture(
        self, sample: ClockSample, trial_id: str, raw: RawCapture, prev_payload_sha256: str | None
    ) -> str: ...

    def store_qc(
        self,
        sample: ClockSample,
        trial_id: str,
        *,
        verdict: str,
        qc: dict[str, object],
        parser_version: str,
        qc_version: str,
    ) -> None: ...

    def store_prediction(
        self,
        sample: ClockSample,
        trial_id: str,
        *,
        features: list[int],
        label: Label,
        score_fixed: int,
        model_sha256: str,
    ) -> None: ...

    def commit(self, sample: ClockSample, trial_id: str, protocol_sha256: str | None) -> str: ...

    def store_outcome(
        self,
        sample: ClockSample,
        trial_id: str,
        sealed: SealedOutcome,
        *,
        t_commit_returned_ns: int,
        t_draw_ns: int,
    ) -> None: ...

    def reveal(self, sample: ClockSample, trial_id: str) -> RevealResult: ...

    def void(self, sample: ClockSample, trial_id: str, reason: str) -> None: ...

    def interrupt(self, sample: ClockSample, trial_id: str, reason: str) -> None: ...

    def trial(self, trial_id: str) -> TrialRow: ...

    def non_terminal_trials(self) -> list[TrialRow]: ...

    def last_payload_sha256(self, session_id: str) -> str | None: ...


class OutcomeGenerator(Protocol):
    def draw(self) -> SealedOutcome:
        """Draw one unpersisted outcome."""
        ...


class FaultInjector(Protocol):
    def point(self, name: str) -> None: ...


class NoFaults:
    """Production fault injector: does nothing."""

    def point(self, name: str) -> None:
        return None

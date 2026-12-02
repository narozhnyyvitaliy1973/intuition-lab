"""Domain types shared by all packages (design section 2.3)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

Provenance = Literal["esp32", "simulated"]
Label = Literal["RED", "BLACK"]
Phase = Literal["training", "confirmatory", "validation", "demo"]
MetaValue = str | int | float


class TrialState(StrEnum):
    CREATED = "CREATED"
    CAPTURING = "CAPTURING"
    CAPTURED = "CAPTURED"
    PREDICTED = "PREDICTED"
    COMMITTED = "COMMITTED"
    OUTCOME_GENERATED = "OUTCOME_GENERATED"
    REVEALED = "REVEALED"
    VOID_PRE_COMMIT = "VOID_PRE_COMMIT"
    INTERRUPTED_POST_COMMIT = "INTERRUPTED_POST_COMMIT"


@dataclass(frozen=True, slots=True)
class CaptureSpec:
    """What to capture: `n_samples` at `rate_hz` over `window_s` seconds."""

    n_samples: int
    rate_hz: int
    window_s: float

    def __post_init__(self) -> None:
        if self.n_samples <= 0 or self.rate_hz <= 0 or self.window_s <= 0:
            raise ValueError("n_samples, rate_hz and window_s must be positive")
        if abs(self.n_samples - round(self.rate_hz * self.window_s)) > 1:
            raise ValueError("n_samples must equal rate_hz * window_s (within 1)")

    @classmethod
    def from_seconds(cls, seconds: float, rate_hz: int = 50) -> CaptureSpec:
        return cls(n_samples=round(seconds * rate_hz), rate_hz=rate_hz, window_s=seconds)


@dataclass(frozen=True, slots=True)
class RawCapture:
    """Result of one acquisition: the complete payload plus acquisition metadata.

    `t_start_mono_ns` / `t_stop_mono_ns` come from the injected Clock (same run id).
    """

    payload: bytes
    t_start_mono_ns: int
    t_stop_mono_ns: int
    run_id: str
    nonce: int | None
    source_meta: dict[str, MetaValue]


@dataclass(frozen=True, slots=True)
class SourceInfo:
    name: str
    provenance: Provenance
    details: dict[str, MetaValue]


@dataclass(frozen=True, slots=True)
class ClockSample:
    """Clock reading taken BEFORE a write transaction opens (design section 4.2)."""

    utc: str
    mono_ns: int
    run_id: str


TERMINAL_STATES = frozenset(
    {TrialState.REVEALED, TrialState.VOID_PRE_COMMIT, TrialState.INTERRUPTED_POST_COMMIT}
)
PRE_COMMIT_STATES = frozenset(
    {TrialState.CREATED, TrialState.CAPTURING, TrialState.CAPTURED, TrialState.PREDICTED}
)


@dataclass(frozen=True, slots=True)
class TrialRow:
    id: str
    session_id: str
    idx: int
    state: TrialState
    void_reason: str | None
    interruption_reason: str | None
    recovered_reveal: bool


@dataclass(frozen=True, slots=True)
class RevealResult:
    trial_id: str
    label: Label
    outcome: Label
    hit: bool
    recovered_reveal: bool


@dataclass(frozen=True, slots=True)
class Window:
    """First N samples of a capture; the first `baseline_n` are the baseline segment."""

    samples: tuple[int, ...]
    baseline_n: int
    rate_hz: int

"""Trial runner: capture -> predict -> commit -> generate (immediately) -> reveal.

Depends only on `core`; storage, devices, QC, model and generator arrive through ports.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..core.clock import Clock
from ..core.errors import DeviceError
from ..core.ports import (
    CaptureEvaluator,
    FaultInjector,
    NoFaults,
    OutcomeGenerator,
    Predictor,
    SignalSource,
    TrialStorePort,
)
from ..core.types import CaptureSpec, ClockSample, RevealResult, TrialState


@dataclass(frozen=True, slots=True)
class TrialResult:
    trial_id: str
    state: TrialState
    commit_hash: str | None
    reason: str | None


class TrialRunner:
    def __init__(
        self,
        *,
        store: TrialStorePort,
        source: SignalSource,
        evaluator: CaptureEvaluator,
        predictor: Predictor,
        generator: OutcomeGenerator,
        clock: Clock,
        protocol_sha256: str | None = None,
        faults: FaultInjector | None = None,
    ) -> None:
        self.store = store
        self.source = source
        self.evaluator = evaluator
        self.predictor = predictor
        self.generator = generator
        self.clock = clock
        self.protocol_sha256 = protocol_sha256
        self.faults = faults or NoFaults()

    def sample(self) -> ClockSample:
        return ClockSample(self.clock.utc_iso(), self.clock.mono_ns(), self.clock.run_id)

    async def run_trial(
        self, session_id: str, model_id: str | None, spec: CaptureSpec, nonce: int | None = None
    ) -> TrialResult:
        """Run one trial up to OUTCOME_GENERATED (reveal is a separate, explicit step)."""
        store = self.store
        trial_id = store.create_trial(self.sample(), session_id, model_id)
        prev_hash = store.last_payload_sha256(session_id)

        # T2: CAPTURING is durable before the device is contacted.
        store.start_capture(self.sample(), trial_id, nonce)
        try:
            raw = await self.source.acquire(spec)
        except DeviceError as exc:
            reason = "timeout" if exc.kind == "timeout" else "device_error"
            store.void(self.sample(), trial_id, reason)
            return TrialResult(trial_id, TrialState.VOID_PRE_COMMIT, None, reason)

        # T3: verbatim payload first; T3b: QC on the stored bytes.
        store.store_capture(self.sample(), trial_id, raw, prev_hash)
        outcome = self.evaluator.evaluate(raw, prev_hash)
        store.store_qc(self.sample(), trial_id, verdict=outcome.verdict, qc=outcome.qc,
                       parser_version=outcome.parser_version, qc_version=outcome.qc_version)
        if outcome.verdict != "pass" or outcome.window is None:
            return TrialResult(trial_id, TrialState.VOID_PRE_COMMIT, None, "qc_failed")

        # T4: pure prediction from the current window only.
        try:
            prediction = self.predictor.predict(outcome.window)
        except Exception:
            store.void(self.sample(), trial_id, "engine_error")
            return TrialResult(trial_id, TrialState.VOID_PRE_COMMIT, None, "engine_error")
        store.store_prediction(self.sample(), trial_id, features=prediction.features,
                               label=prediction.label, score_fixed=prediction.score_fixed,
                               model_sha256=prediction.model_sha256)

        # T5: durable commitment.
        commit_hash = store.commit(self.sample(), trial_id, self.protocol_sha256)
        t_commit_returned = self.clock.mono_ns()

        # T6 + T7: draw immediately (no sleep, no I/O in between), then persist.
        # A failure here never leads to a second draw: the trial becomes INTERRUPTED.
        try:
            sealed = self.generator.draw()
        except Exception:
            return self._interrupt(trial_id, commit_hash, "rng_failure")
        t_draw = self.clock.mono_ns()
        self.faults.point("after_draw")
        try:
            store.store_outcome(self.sample(), trial_id, sealed,
                                t_commit_returned_ns=t_commit_returned, t_draw_ns=t_draw)
        except Exception:
            return self._interrupt(trial_id, commit_hash, "outcome_persist_failed")
        return TrialResult(trial_id, TrialState.OUTCOME_GENERATED, commit_hash, None)

    def _interrupt(self, trial_id: str, commit_hash: str, reason: str) -> TrialResult:
        # If this write also fails, startup recovery records the interruption.
        self.store.interrupt(self.sample(), trial_id, reason)
        return TrialResult(trial_id, TrialState.INTERRUPTED_POST_COMMIT, commit_hash, reason)

    def reveal(self, trial_id: str) -> RevealResult:
        return self.store.reveal(self.sample(), trial_id)

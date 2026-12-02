"""Composition root: adapters that connect the engine ports to concrete modules."""

from __future__ import annotations

from .core.canonical import H
from .core.hashing import sha256_hex
from .core.ports import PredictionOut, QcOutcome
from .core.types import Label, RawCapture, Window
from .signal.payload import PARSER_VERSION, parse_payload
from .signal.quality import QC_VERSION, CaptureMeta, QcParams, evaluate_qc
from .signal.window import extract_window


class SignalEvaluator:
    """Parse + QC + window over the stored payload bytes (pure)."""

    def __init__(self, params: QcParams, baseline_n: int) -> None:
        self.params = params
        self.baseline_n = baseline_n

    def evaluate(self, raw: RawCapture, prev_payload_sha256: str | None) -> QcOutcome:
        parsed = parse_payload(raw.payload)
        meta = CaptureMeta(
            payload_sha256=sha256_hex(raw.payload),
            prev_payload_sha256=prev_payload_sha256,
            nonce=raw.nonce,
            t_start_mono_ns=raw.t_start_mono_ns,
            t_stop_mono_ns=raw.t_stop_mono_ns,
        )
        qc = evaluate_qc(parsed, meta, self.params)
        window = extract_window(
            parsed, self.params.n_samples, self.baseline_n, self.params.nominal_rate_hz
        )
        return QcOutcome(qc.verdict, qc.to_dict(), PARSER_VERSION, QC_VERSION, window)


class ConstantPredictor:
    """Baseline model for the early pilot (family `constant`): always the same label.

    It uses no information at all, so under any outcome sequence its expected hit rate is 50 %.
    Replaced by the frozen linear model in milestone M6.
    """

    def __init__(self, label: Label = "RED") -> None:
        self.label: Label = label
        self.artifact = {"schema": 1, "family": "constant", "label": label}
        self.model_sha256 = H(self.artifact)

    def predict(self, window: Window) -> PredictionOut:
        score = 1 if self.label == "RED" else -1
        return PredictionOut(self.label, score, [], self.model_sha256)

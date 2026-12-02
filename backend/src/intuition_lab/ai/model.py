"""Frozen-model inference: integer linear score over a declared feature set (pure).

score = sum(W_i * x_i) + B (exact integers, scale 1e9); RED if score > 0, BLACK if < 0, tie
label if 0. The `constant` baseline has W = 0 and B = +1 (always RED) and uses no information.
"""

from __future__ import annotations

from typing import Any

from ..core.canonical import H
from ..core.ports import PredictionOut
from ..core.types import Label, Window
from ..signal.features import extract_features, feature_names

WEIGHT_SCALE = 10**9


def constant_artifact(version: str = "v2") -> dict[str, Any]:
    names = feature_names(version)
    return {
        "schema": 1,
        "family": "constant",
        "features": {"version": version, "names": list(names)},
        "W": ["0"] * len(names),
        "B": "1",
        "tie_label": "RED",
        "note": "baseline: always RED, uses no information",
    }


def features_version(artifact: dict[str, Any]) -> str:
    return str(artifact["features"]["version"])


def score(artifact: dict[str, Any], features: list[int]) -> int:
    weights = [int(w) for w in artifact["W"]]
    if len(weights) != len(features):
        raise ValueError("feature/weight length mismatch")
    return sum(w * x for w, x in zip(weights, features, strict=True)) + int(artifact["B"])


def label_of(artifact: dict[str, Any], value: int) -> Label:
    if value > 0:
        return "RED"
    if value < 0:
        return "BLACK"
    tie: Label = artifact["tie_label"]
    return tie


def contributions(artifact: dict[str, Any], features: list[int]) -> list[dict[str, Any]]:
    weights = [int(w) for w in artifact["W"]]
    names = artifact["features"]["names"]
    items = [
        {"feature": name, "value": x, "contribution": w * x / WEIGHT_SCALE}
        for name, w, x in zip(names, weights, features, strict=True)
    ]
    return sorted(items, key=lambda d: -abs(d["contribution"]))


class LinearPredictor:
    """Implements the `Predictor` port: sees only the current window and its artifact."""

    def __init__(self, artifact: dict[str, Any]) -> None:
        self.artifact = artifact
        self.model_sha256 = H(artifact)

    def predict(self, window: Window) -> PredictionOut:
        features = extract_features(window, features_version(self.artifact))
        value = score(self.artifact, features)
        return PredictionOut(label_of(self.artifact, value), value, features, self.model_sha256)

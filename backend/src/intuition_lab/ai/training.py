"""Training of the linear model (pure Python, no external ML dependency).

L2-regularized logistic regression by gradient descent on standardized features, validated by
forward-chaining (time-ordered) splits, then converted to the integer artifact used by
`ai.model`. Input rows must come only from revealed training-phase trials, in recorded order,
all computed with the same feature-set version.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ..signal.features import feature_names
from .model import WEIGHT_SCALE, label_of, score


@dataclass(frozen=True)
class TrainingRow:
    trial_id: str
    features: list[int]
    outcome_red: bool


def _fit(xs: list[list[float]], ys: list[int], l2: float, steps: int = 400,
         lr: float = 0.1) -> tuple[list[float], float]:
    d = len(xs[0])
    w = [0.0] * d
    b = 0.0
    n = len(xs)
    for _ in range(steps):
        gw = [l2 * wi / n for wi in w]
        gb = 0.0
        for x, y in zip(xs, ys, strict=True):
            z = sum(wi * xi for wi, xi in zip(w, x, strict=True)) + b
            p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
            err = p - y
            for j in range(d):
                gw[j] += err * x[j] / n
            gb += err / n
        w = [wi - lr * g for wi, g in zip(w, gw, strict=True)]
        b -= lr * gb
    return w, b


def _standardize(rows: list[TrainingRow]) -> tuple[list[float], list[float]]:
    d = len(rows[0].features)
    mu = [sum(r.features[j] for r in rows) / len(rows) for j in range(d)]
    sd = []
    for j in range(d):
        var = sum((r.features[j] - mu[j]) ** 2 for r in rows) / len(rows)
        sd.append(math.sqrt(var) or 1.0)
    return mu, sd


def _to_artifact(w: list[float], b: float, mu: list[float], sd: list[float], version: str,
                 meta: dict[str, Any]) -> dict[str, Any]:
    w_raw = [wi / s for wi, s in zip(w, sd, strict=True)]
    b_raw = b - sum(wi * m / s for wi, m, s in zip(w, mu, sd, strict=True))
    return {
        "schema": 1,
        "family": "linear-fixed",
        "features": {"version": version, "names": list(feature_names(version))},
        "W": [str(round(x * WEIGHT_SCALE)) for x in w_raw],
        "B": str(round(b_raw * WEIGHT_SCALE)),
        "tie_label": "RED",
        "training": meta,
    }


def _fit_artifact(rows: list[TrainingRow], l2: float, version: str,
                  meta: dict[str, Any]) -> dict[str, Any]:
    mu, sd = _standardize(rows)
    xs = [[(r.features[j] - mu[j]) / sd[j] for j in range(len(mu))] for r in rows]
    w, b = _fit(xs, [int(r.outcome_red) for r in rows], l2)
    return _to_artifact(w, b, mu, sd, version, meta)


def train(rows: list[TrainingRow], *, version: str, l2: float = 1.0,
          created_utc: str) -> dict[str, Any]:
    width = len(feature_names(version))
    rows = [r for r in rows if len(r.features) == width]
    if len(rows) < 10:
        raise ValueError(f"at least 10 revealed training trials with features {version} needed")
    if len({r.outcome_red for r in rows}) < 2:
        raise ValueError("training data contain only one outcome class")
    folds = []
    block = max(2, len(rows) // 5)
    for start in range(block * 2, len(rows), block):
        train_rows, test_rows = rows[:start], rows[start : start + block]
        art = _fit_artifact(train_rows, l2, version, {})
        hits = sum(
            (label_of(art, score(art, r.features)) == "RED") == r.outcome_red for r in test_rows
        )
        folds.append({"train": len(train_rows), "test": len(test_rows), "hits": hits})
    mu, sd = _standardize(rows)
    xs = [[(r.features[j] - mu[j]) / sd[j] for j in range(len(mu))] for r in rows]
    w_std, _ = _fit(xs, [int(r.outcome_red) for r in rows], l2)
    meta = {
        "created_utc": created_utc,
        "n_trials": len(rows),
        "n_red": sum(1 for r in rows if r.outcome_red),
        "trial_ids": [r.trial_id for r in rows],
        "l2": str(l2),
        "cv": "forward-chaining",
        "cv_folds": folds,
        "cv_hits": sum(f["hits"] for f in folds),
        "cv_tested": sum(f["test"] for f in folds),
        # standardized coefficients (strings: hashed artifacts contain no floats)
        "standardized_weights": [f"{w:.4f}" for w in w_std],
    }
    artifact = _fit_artifact(rows, l2, version, meta)
    artifact["training"]["train_hits"] = sum(
        (label_of(artifact, score(artifact, r.features)) == "RED") == r.outcome_red for r in rows
    )
    return artifact

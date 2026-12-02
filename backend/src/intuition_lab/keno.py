"""KENO (10 aus 20 aus 70): skin response per number, rankings, evaluation after the draw.

Same session as lotto 6aus49 (10 s relax, 10 s ball, CSPRNG order, one more pause after the last
ball) but 70 numbers and no Superzahl. Each rule ranks all 70 numbers; the ticket of KENO type k
(k = 2..10) is the first k numbers of that ranking, so one session commits every variant.
"""

from __future__ import annotations

import secrets
from collections.abc import Sequence
from typing import Any

from . import lotto

NUMBERS = list(range(1, 71))
DRAWN = 20
TYPES = list(range(2, 11))
RULES = ("A_strong", "B_weak", "C_random", "D_rise", "F_after", "H_complex", "I_stump",
         "J_next")

# Fixed prize plan per 1 € stake (LOTTO.de, KENO Gewinnplan, as of 11.11.2026): hits -> €
PAYOUT: dict[int, dict[int, float]] = {
    10: {10: 100000, 9: 1000, 8: 100, 7: 15, 6: 5, 5: 2, 0: 2},
    9: {9: 50000, 8: 1000, 7: 20, 6: 5, 5: 2, 0: 2},
    8: {8: 10000, 7: 100, 6: 15, 5: 2, 4: 1, 0: 1},
    7: {7: 1000, 6: 100, 5: 12, 4: 1},
    6: {6: 500, 5: 15, 4: 2, 3: 1},
    5: {5: 100, 4: 7, 3: 2},
    4: {4: 22, 3: 2, 2: 1},
    3: {3: 16, 2: 1},
    2: {2: 6},
}

KENO_PROTOCOL: dict[str, Any] = {
    "id": "keno-p3",
    "game": "KENO 10 aus 20 aus 70, daily draw 19:10",
    "order": "70 numbers in CSPRNG order",
    "pacing": "10 s relax capture, then the ball at the start of a 10 s capture; "
              "one more 10 s relax capture after the last ball",
    "rankings": {
        "A_strong": "level change 1.5-4.5 s vs 0-0.5 s minus session median, highest first",
        "B_weak": "same score, lowest first",
        "C_random": "CSPRNG permutation (control)",
        "D_rise": "largest visible rise 0.5-4.5 s after the ball, highest first",
        "F_after": "most upward level moves in the 10 s pause after the ball, then the "
                   "largest rise in that pause",
        "H_complex": "sum of percentiles: calm pause before + upward moves after + rise after",
        "I_stump": "sum of percentiles: level holds after the ball appears + upward moves "
                   "after + rise after (keno-p2, before the draw of 2026-11-20)",
        "J_next": "keno-p3 (2026-11-20, before the 19:10 draw): a ball's score is read from "
                  "the PREVIOUS ball in the shown order: percentile of calm while the previous "
                  "ball was on screen + percentile of the level trend in the pause before the "
                  "previous ball; first ball = middle",
    },
    "tickets": "KENO type k (2..10) = first k numbers of each ranking",
    "ties": "CSPRNG",
}


# Primary hypotheses, pre-registered before the KENO draw of 2026-11-20. The draw of 2026-11-19
# generated them and is excluded from the test.
HYPOTHESES: dict[str, Any] = {
    "id": "keno-h1",
    "sessions": "every KENO session committed under keno-p2 for the draws 2026-11-20 .. "
                "2026-12-03 inclusive, as many as take place; none is dropped",
    "H1_exclusion": {
        "claim": "the first 10 numbers of ranking A_strong contain fewer drawn numbers than "
                 "chance",
        "statistic": "total drawn numbers in A_strong[:10] over all sessions",
        "null": "hypergeometric, 10 of 70 with 20 drawn per session (mean 2.857)",
        "test": "one-sided (fewer), exact convolution over sessions",
        "play": "KENO type 10 = A_strong[:10], wins with 0 hits",
    },
    "H2_inclusion": {
        "claim": "drawn numbers rank higher than chance under I_stump",
        "statistic": "mean percentile of the drawn numbers in I_stump over all sessions "
                     "(1 = first of 70, 0 = last)",
        "null": "random 20 of 70 per session",
        "test": "one-sided (higher), permutation, 100000 draws",
        "play": "KENO type 3 or 4 = I_stump[:3] / [:4]",
    },
    "alpha": "0.025 each (two primary hypotheses)",
    "if_not_reached": "report the observed values and confidence; no claim",
}


def items_order() -> list[dict[str, Any]]:
    """The 70 numbers in CSPRNG order (kind 'n')."""
    items = [{"kind": "n", "value": n} for n in NUMBERS]
    out: list[dict[str, Any]] = []
    while items:
        out.append(items.pop(secrets.randbelow(len(items))))
    return out


def rankings(order: list[dict[str, Any]], scores: list[float | None],
             rises: list[float | None], delayed: list[dict[str, Any]]) -> dict[str, list[int]]:
    """Every rule's ranking of all numbers, best first; missing values rank last."""
    vals = [int(it["value"]) for it in order]

    def by(key: Sequence[tuple[float, ...]]) -> list[int]:
        return lotto._ranked_by(dict(zip(vals, key, strict=True)))

    lo = -1e9  # missing measurement
    sc = [(lo if s is None else s,) for s in scores]
    out = {
        "A_strong": by(sc),
        "B_weak": by([(-x[0] if x[0] != lo else lo,) for x in sc]),
        "C_random": by([(float(secrets.randbits(32)),) for _ in vals]),
        "D_rise": by([(lo if r is None else r,) for r in rises]),
        "F_after": by([(float(f["after_ups"]), float(f["after_rise"])) for f in delayed]),
    }
    h = lotto.complex_scores(order, delayed, "n")
    out["H_complex"] = by([(h[v],) for v in vals])
    i = lotto.complex_scores(order, delayed, "n", lotto.I_PARTS)
    out["I_stump"] = by([(i[v],) for v in vals])
    out["J_next"] = j_ranking(order, delayed)
    return out


def j_ranking(order: list[dict[str, Any]], delayed: list[dict[str, Any]]) -> list[int]:
    """J ("calm before the winner") ranking of all numbers, best first."""
    nxt = lotto.next_scores(order, delayed)
    return lotto._ranked_by({int(it["value"]): (nxt[f"n{it['value']}"],) for it in order})


def evaluate(session: dict[str, Any], drawn: list[int]) -> dict[str, Any]:
    """Hits and prize (per 1 €) for every rule and KENO type; where the drawn numbers rank."""
    ds = set(drawn)
    n = len(NUMBERS)
    rules: dict[str, Any] = {}
    for rule, rank in session["rankings"].items():
        pos = {v: i for i, v in enumerate(rank)}
        types = {}
        for k in TYPES:
            hits = len(set(rank[:k]) & ds)
            types[str(k)] = {"hits": hits, "payout": PAYOUT[k].get(hits, 0)}
        pct = [1 - pos[v] / (n - 1) for v in drawn if v in pos]
        rules[rule] = {
            "types": types,
            "mean_percentile": round(sum(pct) / len(pct), 3) if pct else None,
            "in_top10": len(set(rank[:10]) & ds), "in_top20": len(set(rank[:20]) & ds),
            "ranks": sorted(pos[v] + 1 for v in drawn if v in pos),
        }
    return {"drawn": sorted(drawn), "rules": rules,
            "expected_hits": {str(k): round(k * DRAWN / n, 2) for k in TYPES},
            "expected_top20": round(20 * DRAWN / n, 2)}

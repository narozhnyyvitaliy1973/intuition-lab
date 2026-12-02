"""Lotto 6aus49 session: GSR response per shown number, tickets, evaluation after the draw.

Exploratory "filter tuning", not a confirmatory test. Each number 1-49 and each Superzahl digit
0-9 is shown once in CSPRNG order. Ranking score = level change 0-0.5 s -> 1.5-4.5 s after
onset minus the session median (response beyond the drift). Also stored: the largest visible
rise (trough to peak 0.5-4.5 s on 0.2 s block means); >= 0.05 µS counts as an explicit response.
"""

from __future__ import annotations

import secrets
from itertools import pairwise
from typing import Any

NUMBERS = list(range(1, 50))
DIGITS = list(range(10))
ITEM_S = 5.0  # one item every 5 s; two items per 10 s capture
BLOCK = 10  # samples per 0.2 s block at 50 Hz


def _shuffled(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    while items:
        out.append(items.pop(secrets.randbelow(len(items))))
    return out


def items_order() -> list[dict[str, Any]]:
    """The 49 numbers in CSPRNG order, then the 10 Superzahl digits in CSPRNG order
    (as in the real draw). kind 'n' = number 1-49, 's' = Superzahl digit."""
    return _shuffled([{"kind": "n", "value": n} for n in NUMBERS]) + \
        _shuffled([{"kind": "s", "value": d} for d in DIGITS])


IRRITANTS = 6  # per full session; each gets its own 10 s capture (never shared with a number)
IRRITANT_VARIANTS = 3


RELAX = {"kind": "r", "value": 0}  # "relax" capture before a ball: no stimulus, 10 s


def paced_slots(order: list[dict[str, Any]], irritants: int) -> list[list[dict[str, Any]]]:
    """One ball per 10 s capture, each preceded by a 10 s "relax" capture (pre-ball GSR)."""
    plan: list[list[dict[str, Any]]] = []
    for slot in slots([it for it in order], irritants, per_capture=1):
        if slot and slot[0]["kind"] in ("n", "s"):
            plan.append([dict(RELAX)])
        plan.append(slot)
    plan.append([dict(RELAX)])  # the last ball also gets its 10 s "after" window
    return plan


# ---------------------------------------------------------------- delayed response (lotto-p3)
def blocks(values_us: list[float]) -> list[float]:
    """0.2 s block means."""
    return [sum(values_us[k:k + BLOCK]) / BLOCK
            for k in range(0, len(values_us) - BLOCK + 1, BLOCK)]


def recording_step(captures: list[list[float]]) -> float:
    """Smallest level difference the device shows in this session (µS)."""
    vals = sorted({round(x, 6) for c in captures for x in c})
    diffs = [b - a for a, b in pairwise(vals) if b - a > 1e-6]
    return min(diffs) if diffs else 0.001


def level_events(bl: list[float], step: float) -> list[tuple[int, int]]:
    """(block index, +1/-1) each time the level moves by at least half a recording step."""
    out: list[tuple[int, int]] = []
    if not bl:
        return out
    ref = bl[0]
    for i, x in enumerate(bl):
        if x - ref >= step / 2:
            out.append((i, 1))
            ref = x
        elif ref - x >= step / 2:
            out.append((i, -1))
            ref = x
    return out


def delayed_features(ball: list[float], onset: int, after: list[float] | None,
                     step: float, before: list[float] | None = None) -> dict[str, Any]:
    """after_ups: upward moves in the 10 s pause after the ball (ball gone);
    after_rise: highest level in that pause minus the level at the end of the ball (µS);
    hold_s: time from the ball's onset until the level first moves down ("stump");
    flat_s: longest unchanged stretch while the ball is shown;
    pre_calm: minus the total movement of the level in the 10 s pause before the ball
    (higher = calmer)."""
    bl = blocks(ball[onset:])
    post = blocks(after) if after else []
    pre = blocks(before) if before else []
    pre_calm = -sum(abs(b - a) for a, b in pairwise(pre)) if pre else None
    ev_post = level_events([bl[-1], *post], step) if (post and bl) else []
    downs = [i for i, sgn in level_events(bl, step) if sgn < 0]
    run = best = 1
    for a, b in pairwise(bl):
        run = run + 1 if abs(a - b) < 1e-9 else 1
        best = max(best, run)
    return {
        "after_ups": sum(1 for _, sgn in ev_post if sgn > 0),
        "after_rise": round(max(post) - bl[-1], 4) if (post and bl) else 0.0,
        "hold_s": round((downs[0] if downs else len(bl)) * 0.2, 1),
        "flat_s": round(best * 0.2, 1),
        "pre_calm": None if pre_calm is None else round(pre_calm, 4),
        # for J: calm while this ball is on screen, level trend in the pause before it
        "ball_calm": round(-sum(abs(b - a) for a, b in pairwise(bl)), 4) if bl else None,
        "pre_net": round(pre[-1] - pre[0], 4) if pre else None,
    }


J_PARTS = ("ball_calm", "pre_net")


def next_scores(order: list[dict[str, Any]], feats: list[dict[str, Any]]) -> dict[str, float]:
    """J ("calm before the winner"): a ball's score is read from the PREVIOUS ball in the shown
    order: percentile of the calm while the previous ball was on screen + percentile of the
    level trend in the pause before the previous ball (percentiles over all balls of the
    session; missing or first ball = 0.5 each). Keys are f"{kind}{value}"."""
    pcs = []
    for part in J_PARTS:
        have = {i: float(f[part]) for i, f in enumerate(feats) if f.get(part) is not None}
        pcs.append(_percentiles(have))
    out = {}
    for i, it in enumerate(order):
        out[f"{it['kind']}{it['value']}"] = round(
            sum(pc.get(i - 1, 0.5) if i > 0 else 0.5 for pc in pcs), 6)
    return out


def _percentiles(values: dict[int, float]) -> dict[int, float]:
    """Percentile 0..1 of each value among the others (ties count half)."""
    out = {}
    for k, v in values.items():
        o = [x for j, x in values.items() if j != k]
        out[k] = (sum(x < v for x in o) + 0.5 * sum(x == v for x in o)) / len(o) if o else 0.5
    return out


H_PARTS = ("pre_calm", "after_ups", "after_rise")
# I = the three features on the drawn side in all 4 sessions up to 2026-11-19
I_PARTS = ("hold_s", "after_ups", "after_rise")


def complex_scores(order: list[dict[str, Any]], feats: list[dict[str, Any]], kind: str,
                   parts: tuple[str, ...] = H_PARTS) -> dict[int, float]:
    """Sum of the percentiles of `parts` (default H), equal weights (missing = 0.5)."""
    vals = {int(it["value"]): f for it, f in zip(order, feats, strict=True) if it["kind"] == kind}
    total = {v: 0.0 for v in vals}
    for part in parts:
        have = {v: float(f[part]) for v, f in vals.items() if f.get(part) is not None}
        pc = _percentiles(have)
        for v in vals:
            total[v] += pc.get(v, 0.5)
    return {v: round(s, 6) for v, s in total.items()}


def _ranked_by(keys: dict[int, tuple[float, ...]]) -> list[int]:
    """Largest key first; exact ties in CSPRNG order."""
    tie = {v: secrets.randbits(32) for v in keys}
    return sorted(keys, key=lambda v: (tuple(-x for x in keys[v]), tie[v]))


def delayed_tickets(order: list[dict[str, Any]], feats: list[dict[str, Any]]
                    ) -> tuple[dict[str, Any], dict[str, int]]:
    """F = most upward moves after the ball (then the largest after-rise);
    H = complex: calm pause before + upward moves after + rise after (percentile sum).
    Returns the tickets and how many places were decided by the random tie-break."""
    out: dict[str, Any] = {}
    random_places: dict[str, int] = {}
    keyed: dict[str, list[dict[int, tuple[float, ...]]]] = {
        "F_after": [{int(it["value"]): (float(f["after_ups"]), float(f["after_rise"]))
                     for it, f in zip(order, feats, strict=True) if it["kind"] == kind}
                    for kind in ("n", "s")],
        "H_complex": [{v: (s,) for v, s in complex_scores(order, feats, kind).items()}
                      for kind in ("n", "s")],
        "I_stump": [{v: (s,) for v, s in complex_scores(order, feats, kind, I_PARTS).items()}
                    for kind in ("n", "s")],
    }
    nxt = next_scores(order, feats)
    keyed["J_next"] = [{int(k[1:]): (v,) for k, v in nxt.items() if k[0] == kind}
                       for kind in ("n", "s")]
    for name, (num, dig) in keyed.items():
        rn, rd = _ranked_by(num), _ranked_by(dig)
        picked = rn[:6]
        rest = {num[n] for n in rn[6:]}
        out[name] = {"numbers": sorted(picked), "superzahl": rd[0] if rd else None}
        random_places[f"{name}_random_places"] = sum(1 for n in picked if num[n] in rest)
    return out, random_places


def slots(order: list[dict[str, Any]], irritants: int,
          per_capture: int = 2) -> list[list[dict[str, Any]]]:
    """Group items `per_capture` per capture and insert irritant captures at CSPRNG positions.

    Irritants never come first and never directly after each other, so every number has a
    calm 10 s capture of its own pair and the irritant response cannot leak into a number.
    """
    pairs = [order[k:k + per_capture] for k in range(0, len(order), per_capture)]
    free = list(range(1, len(pairs)))  # insert before pair i (never before the first pair)
    chosen: list[int] = []
    while free and len(chosen) < irritants:
        pos = free.pop(secrets.randbelow(len(free)))
        chosen.append(pos)
        free = [p for p in free if abs(p - pos) > 1]
    out: list[list[dict[str, Any]]] = []
    for i, pair in enumerate(pairs):
        if i in chosen:
            out.append([{"kind": "x", "value": secrets.randbelow(IRRITANT_VARIANTS)}])
            out.append([])  # rest capture: the irritant response settles before the next ball
        out.append(pair)
    return out


def response_score(values_us: list[float], onset: int, rate_hz: int) -> float | None:
    """Largest trough-to-peak rise (µS) 0.5-4.5 s after `onset` (sample index)."""
    start, stop = onset + rate_hz // 2, onset + int(4.5 * rate_hz)
    if onset < 0 or stop > len(values_us):
        return None
    seg = values_us[start:stop]
    means = [sum(seg[i:i + BLOCK]) / len(seg[i:i + BLOCK]) for i in range(0, len(seg), BLOCK)]
    best, trough = 0.0, means[0]
    for v in means:
        trough = min(trough, v)
        best = max(best, v - trough)
    return round(best, 4)


EXPLICIT_RISE_US = 0.05  # a visible rise (about one recording step at ~10 µS)


def window_trend(values_us: list[float], rate_hz: int) -> float | None:
    """Mean of the last 2 s minus mean of the first 2 s of a capture (µS)."""
    n = 2 * rate_hz
    if len(values_us) < 2 * n:
        return None
    return round(sum(values_us[-n:]) / n - sum(values_us[:n]) / n, 4)


def level_change(values_us: list[float], onset: int, rate_hz: int) -> float | None:
    """Mean level 1.5-4.5 s after onset minus mean level 0-0.5 s (µS); includes the drift."""
    a, b = onset + int(1.5 * rate_hz), onset + int(4.5 * rate_hz)
    if onset < 0 or b > len(values_us):
        return None
    base = values_us[onset:onset + rate_hz // 2]
    late = values_us[a:b]
    return sum(late) / len(late) - sum(base) / len(base)


def detrended(changes: list[float | None]) -> list[float | None]:
    """Level change minus the session's typical change (median) = response beyond the drift.

    Even without a visible rise this orders the numbers: "fell less than usual" ranks higher.
    """
    have = sorted(c for c in changes if c is not None)
    if not have:
        return list(changes)
    mid = len(have) // 2
    med = have[mid] if len(have) % 2 else (have[mid - 1] + have[mid]) / 2
    return [None if c is None else round(c - med, 4) for c in changes]


def _ranked(scores: dict[int, float | None]) -> list[int]:
    """Values with a score, strongest first; equal scores in CSPRNG order (never by position)."""
    tie = {v: secrets.randbits(32) for v in scores}
    have = [v for v, s in scores.items() if s is not None]
    return sorted(have, key=lambda v: (-(scores[v] or 0.0), tie[v]))


# Ticket definitions; the hash of this dict enters every lotto commitment.
# lotto-p2 (before the draw of 2026-11-14) adds ticket D, a hypothesis from the first draw:
# the participant's rule "good outcome -> I get excited" = strongest visible skin rises.
LOTTO_PROTOCOL: dict[str, Any] = {
    "id": "lotto-p6",
    "order": "49 numbers in CSPRNG order, then 10 Superzahl digits in CSPRNG order",
    "pacing": "10 s relax capture, then the ball at the start of a 10 s capture; "
              "one more 10 s relax capture after the last ball",
    "A_strong": "6 highest level-change scores (beyond the session median)",
    "B_weak": "6 lowest level-change scores",
    "C_random": "CSPRNG control, not bought",
    "D_rise": "6 largest visible rises (trough to peak 0.5-4.5 s after the ball); "
              "Superzahl = digit with the largest rise",
    # lotto-p3 (before the draw of 2026-11-21): hypotheses from the shape study of 3 draws
    "F_after": "6 numbers with the most upward level moves (>= half a recording step on 0.2 s "
               "blocks) in the 10 s pause after the ball; tie-break: largest rise in that pause; "
               "Superzahl by the same rule",
    # lotto-p4 (before the draw of 2026-11-21): G ("stump") dropped, it did not separate single
    # balls; H = complex "calm before, response after", equal weights, no fitting.
    "H_complex": "sum of three percentiles among the 49 numbers (digits among the 10): calm of "
                 "the 10 s pause before the ball (minus total level movement on 0.2 s blocks), "
                 "upward moves in the 10 s pause after the ball, highest rise in that pause; "
                 "6 highest sums; Superzahl by the same rule",
    # lotto-p5 (before 2026-11-20): I from the consistency study of 4 sessions
    "I_stump": "sum of three percentiles: how long the level held after the ball appeared "
               "(time to the first downward move), upward moves in the 10 s pause after the "
               "ball, highest rise in that pause; 6 highest sums; Superzahl by the same rule",
    # lotto-p6 (2026-11-20): J from the participant's idea "the feeling is about the NEXT ball"
    "J_next": "a ball's score is read from the PREVIOUS ball in the shown order: percentile "
              "of calm while the previous ball was on screen (minus total level movement on "
              "0.2 s blocks) + percentile of the level trend in the pause before the previous "
              "ball; first ball = middle; 6 highest; Superzahl by the same rule",
    "ties": "CSPRNG",
}


def _num_dig(order: list[dict[str, Any]], values: list[float | None]
             ) -> tuple[dict[int, float | None], dict[int, float | None]]:
    num = {it["value"]: v for it, v in zip(order, values, strict=True) if it["kind"] == "n"}
    dig = {it["value"]: v for it, v in zip(order, values, strict=True) if it["kind"] == "s"}
    return num, dig


def tickets(order: list[dict[str, Any]], scores: list[float | None],
            rises: list[float | None] | None = None) -> dict[str, Any]:
    """A = 6 strongest level-change scores, B = 6 weakest, C = CSPRNG control (not bought),
    D = 6 largest visible rises (only when `rises` is given)."""
    num, dig = _num_dig(order, scores)
    rn = _ranked(num)
    rd = _ranked(dig)
    extra: dict[str, Any] = {}
    if rises is not None:
        rnum, rdig = _num_dig(order, rises)
        rr, rrd = _ranked(rnum), _ranked(rdig)
        extra["D_rise"] = {"numbers": sorted(rr[:6]), "superzahl": rrd[0] if rrd else None}
    pool = list(NUMBERS)
    control = sorted(pool.pop(secrets.randbelow(len(pool))) for _ in range(6))
    return {
        "A_strong": {"numbers": sorted(rn[:6]), "superzahl": rd[0] if rd else None},
        "B_weak": {"numbers": sorted(rn[-6:]), "superzahl": rd[-1] if rd else None},
        "C_random": {"numbers": control, "superzahl": secrets.randbelow(10)},
        **extra,
    }


def tie_report(order: list[dict[str, Any]], scores: list[float | None],
               rises: list[float | None], t: dict[str, Any]) -> dict[str, Any]:
    """How much of each ticket is decided by the skin and how much by the tie-break."""
    num = {it["value"]: s for it, s in zip(order, scores, strict=True) if it["kind"] == "n"}
    out: dict[str, Any] = {
        "explicit_rises": sum(1 for r in rises if r is not None and r >= EXPLICIT_RISE_US),
        "items": len(order)}
    for name in ("A_strong", "B_weak"):
        picked = t[name]["numbers"]
        rest = [num[n] for n in num if n not in picked and num[n] is not None]
        border = [num[n] for n in picked]
        # a picked number is "random" if an unpicked number has exactly the same score
        out[f"{name}_random_places"] = sum(1 for s in border if s in rest)
    if "D_rise" in t:
        rnum = {it["value"]: r for it, r in zip(order, rises, strict=True) if it["kind"] == "n"}
        picked = t["D_rise"]["numbers"]
        rest = [rnum[n] for n in rnum if n not in picked and rnum[n] is not None]
        out["D_rise_random_places"] = sum(1 for n in picked if rnum[n] in rest)
    return out


def evaluate(session: dict[str, Any], drawn: list[int], superzahl: int) -> dict[str, Any]:
    """Hits per ticket and how the skin responded to the drawn numbers vs the others."""
    hits = {name: {"numbers": sorted(set(t["numbers"]) & set(drawn)),
                   "superzahl": t["superzahl"] == superzahl}
            for name, t in session["tickets"].items()}
    num = {it["value"]: s for it, s in zip(session["order"], session["scores"], strict=True)
           if it["kind"] == "n" and s is not None}
    win = [num[n] for n in drawn if n in num]
    rest = [s for n, s in num.items() if n not in drawn]
    # AUC: probability that a drawn number got a larger response than a not-drawn one
    pairs = [(w > r) + 0.5 * (w == r) for w in win for r in rest]
    ranked = sorted(num, key=lambda n: -num[n])
    by_rise: dict[str, Any] = {}
    if session.get("rises"):
        rn = {it["value"]: r for it, r in zip(session["order"], session["rises"], strict=True)
              if it["kind"] == "n" and r is not None}
        rw = [rn[n] for n in drawn if n in rn]
        rr = [r for n, r in rn.items() if n not in drawn]
        rp = [(w > r) + 0.5 * (w == r) for w in rw for r in rr]
        order_r = sorted(rn, key=lambda n: -rn[n])
        by_rise = {
            "auc_rise_drawn_vs_other": round(sum(rp) / len(rp), 3) if rp else None,
            "ranks_by_rise": {str(n): order_r.index(n) + 1 for n in drawn if n in rn},
            "explicit_rise_drawn": sum(1 for r in rw if r >= EXPLICIT_RISE_US),
            "explicit_rise_all": sum(1 for r in rn.values() if r >= EXPLICIT_RISE_US),
        }
    return {
        **by_rise,
        "drawn": sorted(drawn), "superzahl": superzahl, "hits": hits,
        "expected_hits_random": round(6 * 6 / 49, 3),
        "mean_score_drawn": round(sum(win) / len(win), 4) if win else None,
        "mean_score_other": round(sum(rest) / len(rest), 4) if rest else None,
        "auc_drawn_vs_other": round(sum(pairs) / len(pairs), 3) if pairs else None,
        "ranks_of_drawn": {str(n): ranked.index(n) + 1 for n in drawn if n in num},
    }

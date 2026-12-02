from intuition_lab import keno, lotto


def _feats(after_ups: int) -> dict[str, float | int | None]:
    return {"after_ups": after_ups, "after_rise": 0.01 * after_ups, "hold_s": 1.0,
            "flat_s": 1.0, "pre_calm": 0.0}


def test_rankings_and_evaluation() -> None:
    order = keno.items_order()
    assert sorted(it["value"] for it in order) == keno.NUMBERS
    scores: list[float | None] = [float(it["value"]) for it in order]
    rises: list[float | None] = [0.1 if it["value"] <= 10 else 0.0 for it in order]
    delayed = [_feats(5 if it["value"] in (61, 62, 63) else 0) for it in order]
    rk = keno.rankings(order, scores, rises, delayed)
    assert set(rk) == set(keno.RULES) and all(sorted(r) == keno.NUMBERS for r in rk.values())
    assert rk["A_strong"][:3] == [70, 69, 68] and rk["B_weak"][:3] == [1, 2, 3]
    assert set(rk["D_rise"][:10]) == set(range(1, 11))
    assert set(rk["F_after"][:3]) == {61, 62, 63}
    drawn = [70, 69, 68, 1, 2, *range(30, 45)]
    r = keno.evaluate({"rankings": rk}, drawn)
    a = r["rules"]["A_strong"]["types"]
    assert a["3"] == {"hits": 3, "payout": 16} and a["2"] == {"hits": 2, "payout": 6}
    assert r["rules"]["B_weak"]["types"]["2"]["hits"] == 2
    assert r["expected_hits"]["10"] == round(10 * 20 / 70, 2)
    assert lotto.EXPLICIT_RISE_US == 0.05


def test_payout_plan_matches_published_odds() -> None:
    # expected return of the official plan is about 50 % for every type (sanity check)
    from math import comb
    for k, plan in keno.PAYOUT.items():
        ev = sum(comb(20, h) * comb(50, k - h) / comb(70, k) * plan.get(h, 0)
                 for h in range(k + 1))
        assert 0.45 < ev < 0.52, (k, ev)

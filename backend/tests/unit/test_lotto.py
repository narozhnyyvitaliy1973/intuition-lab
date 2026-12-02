from intuition_lab import lotto


def test_score_counts_rise_not_drift() -> None:
    drift = [10.0 - 0.01 * i for i in range(250)]  # falling level: no response
    assert lotto.response_score(drift, 0, 50) == 0.0
    rise = [10.0] * 75 + [10.0 + 0.02 * i for i in range(50)] + [11.0] * 125
    assert abs((lotto.response_score(rise, 0, 50) or 0) - 0.98) < 0.05
    assert lotto.response_score(rise, 100, 50) is None  # window past the end


def test_tickets_and_evaluation() -> None:
    order = lotto.items_order()
    assert len(order) == 59 and len({(i["kind"], i["value"]) for i in order}) == 59
    assert [i["kind"] for i in order] == ["n"] * 49 + ["s"] * 10  # Superzahl after the 49
    # score = the number itself, Superzahl digit = digit itself
    scores: list[float | None] = [float(i["value"]) for i in order]
    t = lotto.tickets(order, scores)
    assert t["A_strong"] == {"numbers": [44, 45, 46, 47, 48, 49], "superzahl": 9}
    assert t["B_weak"] == {"numbers": [1, 2, 3, 4, 5, 6], "superzahl": 0}
    assert len(set(t["C_random"]["numbers"])) == 6
    ties = lotto.tie_report(order, scores, [0.0] * 59, t)
    assert ties["A_strong_random_places"] == 0 and ties["explicit_rises"] == 0
    # all equal: every place is decided by the random tie-break
    flat: list[float | None] = [0.0] * 59
    tf = lotto.tickets(order, flat)
    assert lotto.tie_report(order, flat, flat, tf)["A_strong_random_places"] == 6
    session = {"order": order, "scores": scores, "tickets": t}
    r = lotto.evaluate(session, [1, 2, 3, 47, 48, 49], 9)
    assert r["hits"]["A_strong"] == {"numbers": [47, 48, 49], "superzahl": True}
    assert r["hits"]["B_weak"]["numbers"] == [1, 2, 3]
    assert r["ranks_of_drawn"]["49"] == 1 and r["ranks_of_drawn"]["1"] == 49
    # ticket D follows the visible rises, independently of the level-change score
    rises: list[float | None] = [0.1 if i["value"] in (7, 8, 9, 10, 11, 12) and i["kind"] == "n"
                                 else 0.0 for i in order]
    td = lotto.tickets(order, scores, rises)
    assert td["D_rise"]["numbers"] == [7, 8, 9, 10, 11, 12]
    assert lotto.tie_report(order, scores, rises, td)["D_rise_random_places"] == 0
    rd = lotto.evaluate({"order": order, "scores": scores, "rises": rises, "tickets": td},
                        [7, 8, 9, 1, 2, 3], 0)
    assert rd["hits"]["D_rise"]["numbers"] == [7, 8, 9] and rd["explicit_rise_drawn"] == 3


def test_detrended_removes_drift() -> None:
    falling = [10.0 - 0.01 * i for i in range(250)]
    change = lotto.level_change(falling, 0, 50)
    assert change is not None and change < 0
    assert lotto.detrended([change, change, change + 0.1]) == [0.0, 0.0, 0.1]


def test_irritants_get_their_own_captures() -> None:
    order = lotto.items_order()
    plan = lotto.slots(order, lotto.IRRITANTS)
    kinds = [[it["kind"] for it in s] for s in plan]
    assert [it for s in plan for it in s if it["kind"] != "x"] == order  # nothing lost
    x = [i for i, k in enumerate(kinds) if k == ["x"]]
    assert len(x) == lotto.IRRITANTS and x[0] > 0
    for i in x:
        assert kinds[i + 1] == []  # rest capture after every irritant
        assert "x" not in kinds[i + 2]


def test_paced_relax_before_every_ball() -> None:
    order = lotto.items_order()
    plan = lotto.paced_slots(order, 0)
    assert len(plan) == 2 * 59 + 1 and plan[-1] == [lotto.RELAX]  # "after" window for the last
    for k in range(0, len(plan) - 1, 2):
        assert plan[k] == [lotto.RELAX] and len(plan[k + 1]) == 1
    assert [s[0] for s in plan[1::2]] == order


def test_delayed_features_and_tickets() -> None:
    step = 0.04
    flat = [5.0] * 500
    falling = [5.0] * 100 + [4.96] * 400            # level drops after 2 s
    late = [5.0] * 300 + [5.04] * 100 + [5.08] * 100  # rises in the pause after the ball
    f_hold = lotto.delayed_features(flat, 0, flat, step)
    assert f_hold["hold_s"] == 10.0 and f_hold["after_ups"] == 0
    f_fall = lotto.delayed_features(falling, 0, flat, step)
    assert f_fall["hold_s"] == 2.0
    f_late = lotto.delayed_features(flat, 0, late, step)
    assert f_late["after_ups"] == 2 and abs(f_late["after_rise"] - 0.08) < 1e-6
    order = lotto.items_order()
    special = {5, 6, 7, 8, 9, 10}
    feats = [f_late if it["kind"] == "n" and it["value"] in special else f_fall for it in order]
    t, ties = lotto.delayed_tickets(order, feats)
    assert t["F_after"]["numbers"] == sorted(special) and ties["F_after_random_places"] == 0
    assert f_hold["pre_calm"] is None  # no pause before given
    # H: calm pause before + rise after beats "rise after" with a restless pause before
    noisy = ([5.0] * 10 + [5.04] * 10) * 25  # level jumps every 0.2 s block
    calm_late = lotto.delayed_features(flat, 0, late, step, before=flat)
    noisy_late = lotto.delayed_features(flat, 0, late, step, before=noisy)
    nothing = lotto.delayed_features(falling, 0, flat, step, before=noisy)
    assert calm_late["pre_calm"] == 0 and noisy_late["pre_calm"] < 0
    feats = [calm_late if it["kind"] == "n" and it["value"] in special
             else noisy_late if it["kind"] == "n" and it["value"] in (40, 41)
             else nothing for it in order]
    t, ties = lotto.delayed_tickets(order, feats)
    assert t["H_complex"]["numbers"] == sorted(special)
    assert ties["H_complex_random_places"] == 0 and "G_hold" not in t
    # I: the level holds and rises after the ball
    stump = lotto.delayed_features(flat, 0, late, step, before=noisy)
    feats = [stump if it["kind"] == "n" and it["value"] in special else f_fall for it in order]
    t, _ = lotto.delayed_tickets(order, feats)
    assert t["I_stump"]["numbers"] == sorted(special)

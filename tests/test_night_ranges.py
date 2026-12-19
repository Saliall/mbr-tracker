import pytest
from night_ranges import DEALS, parse_range, status, equity


def test_class_and_combo_weights_and_blockers():
    assert len(DEALS) == 1326
    s = status("AA:50,AKs:25,AsKs:0", ["As"], [])
    assert s["combinations"] == 6 and s["weighted"] == 2.25
    assert s["classes"]["AA"]["legal"] == 3
    with pytest.raises(ValueError):
        parse_range("AA:101")
    with pytest.raises(ValueError):
        parse_range("AK")


def test_exact_board_royal_tie_and_symmetry():
    b = ["As", "Ks", "Qs", "Js", "Ts"]
    a = equity(["2c", "3d"], b, ["4c5d"], seed=4)
    other = equity(["4c", "5d"], b, ["2c3d"], seed=9)
    assert a == other and a["method"] == "exact" and a["equity"] == 0.5
    assert a["ties"] == 1
    assert equity(["2c", "3d"], b, ["4c5d","6c7d"])["equity"] == pytest.approx(1/3)


def test_card_conflicts_across_opponents_and_cancel():
    with pytest.raises(ValueError, match="disjoint"):
        equity(["2c","3d"], ["As","Ks","Qs","Js","Ts"], ["4c5d","4c7d"])
    with pytest.raises(ValueError, match="Cancelled"):
        equity(["As","Ad"], [], ["KK"], seed=7, cancelled=lambda: True)


def test_sample_seed_and_error_are_reproducible():
    args = (["As","Ad"], [], ["KK:25,QQ:75"])
    a = equity(*args, seed=7, samples=1200)
    assert a == equity(*args, seed=7, samples=1200)
    assert a["method"] == "Monte Carlo" and 0 < a["stderr"] < 0.04
    assert a["win"] + a["ties"] + a["loss"] == pytest.approx(1)

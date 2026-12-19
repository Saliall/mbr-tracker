import pytest
from night_math import profile, describe, resolve, prefix
from tests.test_decision_state import archive, RUN


def hand():
    return archive({"Hero": 100, "V": 100},
                   f"Hero: raises 80 to 100 and is all-in\nV: calls 80\n{RUN}", 200)


def custom():
    return {"room": "PokerOK", "payouts": [4, 3, 2], "outcomes": [[0.50, 0.75], [2.50, 0.25]]}


def test_profile_preserves_distribution_and_never_chooses_eu_by_buyin():
    assert profile("2.50", custom())["mean"] == pytest.approx(1)
    assert profile("1", {"official": "gg-eu-mbr-2026-12-19"})["mean"] == pytest.approx(.945)
    with pytest.raises(ValueError, match="Explicit"):
        profile("1", {})
    with pytest.raises(ValueError, match="sum"):
        profile("2.50", {**custom(), "outcomes": [[1, .9]]})


def test_prefix_is_independent_of_suffix_and_requires_confirmed_roster():
    a = prefix(hand(), 0)
    changed = hand().replace("Hero collected 200", "V collected 200")
    assert a == prefix(changed, 0)
    assert a["board"] == [] and a["hole"] == ["As", "Ad"]
    with pytest.raises(ValueError, match="roster"):
        describe(a, custom(), False)
    d = describe(a, custom(), True)
    assert sum(row["initial_icm"] for row in d["players"]) == pytest.approx(7)
    assert d["field_size"] == 2


def test_settlement_prize_conservation_and_bounty_split():
    # Two equal winners in the last pot containing the eliminated player's chips.
    r = resolve([100, 100, 50], [50, 50, 50], (5, 5, 1),
                profile("2.50", custom()), button=0)
    assert r["stacks"] == (125, 125, 0)
    assert sum(r["prize_values"]) == pytest.approx(9)
    assert r["shares"] == (.5, .5, 0)
    assert r["bounty_values"] == pytest.approx((.5, .5, 0))
    assert r["future_values"] is None


def test_odd_chip_assignment_is_explicit_and_conserves_chips():
    p=profile("2.50",custom())
    with pytest.raises(ValueError,match="odd"):
        resolve([100,100,51],[51,51,51],(5,5,1),p,button=0)
    r=resolve([100,100,51],[51,51,51],(5,5,1),p,button=0,odd_order=(1,0,2))
    assert r["stacks"] == (125,126,0) and sum(r["prize_values"])==pytest.approx(9)

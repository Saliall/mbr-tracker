import pytest
from night_analyzer import analyze, supported
from night_math import prefix
from tests.test_night_math import custom
from tests.test_decision_state import archive

FLOP = "*** FLOP *** [2c 3s 4d]"
TURN = "*** TURN *** [2c 3s 4d] [9c]"
RIVER = "*** RIVER *** [2c 3s 4d 9c] [Th]"
PLAY = f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: checks\n{TURN}\nV: checks\nHero: checks\n{RIVER}\nV: bets 180 and is all-in"


def river():
    return archive({"Hero":200,"V":200},PLAY+"\nHero: calls 180 and is all-in",400)


def test_deterministic_fold_call_and_range_sensitivity():
    s=prefix(river(),3)
    r=analyze(s,complete=True,config=custom(),ranges=["KsKd","9h9d"])
    a,b=r["models"]
    assert a["equity"]["equity"] == 1 and b["equity"]["equity"] == 0
    assert a["fold"]["end_chips"] == 180
    assert a["call"]["end_chips"] == 400
    assert a["call"]["immediate_usd"] == 1
    assert r["pot_odds"] == pytest.approx(.45)
    assert a["delta"]["monetary_usd"] > 0 and b["delta"]["monetary_usd"] < 0
    assert r["model"] and a["call"]["future_heuristic_usd"] is None


def test_changed_outcome_has_no_effect_and_pending_betting_rejected():
    raw=river()
    a=analyze(prefix(raw,3),complete=True,config=custom(),ranges=["KsKd"])
    b=analyze(prefix(raw.replace("Hero collected 400","V collected 400"),3),
              complete=True,config=custom(),ranges=["KsKd"])
    assert a == b
    assert supported(prefix(raw,0)) is not None
    with pytest.raises(ValueError,match="all-in"):
        analyze(prefix(raw,0),complete=True,config=custom(),ranges=["KsKd"])

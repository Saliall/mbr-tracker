"""Independent chip ledger, two-place recursion and payout sampling oracles."""
import math
import pytest

from night_analyzer import analyze, money_sampling
from night_math import prefix
from tests.test_decision_state import archive

RULE = {"room":"synthetic PokerOK test", "payouts":[4,3,2], "outcomes":[[0,0.5],[2,0.5]]}
PLAY = """Hero: calls 20
F: folds
V: checks
*** FLOP *** [2c 3s 4d]
V: checks
Hero: checks
*** TURN *** [2c 3s 4d] [9c]
V: checks
Hero: checks
*** RIVER *** [2c 3s 4d 9c] [Th]
V: bets 180 and is all-in
Hero: calls 80 and is all-in
Uncalled bet (100) returned to V"""


def icm_three_hero(h, v, f):
    chips=h+v+f
    # Hero third prize floor plus P(top 2) and P(first), each worth $1.
    first=h/chips
    second=v/chips*h/(h+f)+f/chips*h/(h+v)
    return 2+2*first+second


def test_three_seat_chip_and_money_oracle_with_folded_blind_and_uncalled_return():
    raw=archive({"Hero":100,"F":80,"V":200},PLAY,210)
    state=prefix(raw,3)
    result=analyze(state,complete=True,config=RULE,ranges=["KsKd","9h9d"])
    win,lose=result["models"]
    assert win["fold"]["end_chips"]==80
    assert win["call"]["end_chips"]==210
    assert lose["call"]["end_chips"]==0 and lose["call"]["icm_usd"]==2
    assert win["fold"]["icm_usd"]==pytest.approx(icm_three_hero(80,230,70))
    assert win["call"]["icm_usd"]==pytest.approx(icm_three_hero(210,100,70))
    assert result["initial_icm_usd"]==pytest.approx(icm_three_hero(100,200,80))
    assert result["pot_odds"]==pytest.approx(80/210)
    assert win["call"]["immediate_usd"]==0  # Villain's uncalled chips survive.
    assert win["sampling"]["method"]=="exact"
    assert result==analyze(prefix(raw.replace("Hero collected 210","V collected 210"),3),
                           complete=True,config=RULE,ranges=["KsKd","9h9d"])


def test_sampling_oracle_and_never_treats_no_observed_rare_results_as_exact():
    eq={"method":"Monte Carlo","iterations":1000}
    model=money_sampling(eq, [(0.8,{"monetary_usd":2}), (0.2,{"monetary_usd":7})],
                         3, 0.1, (2,7))
    assert model["stderr_usd"]==pytest.approx(2/math.sqrt(999))
    half=5*math.sqrt(math.log(40)/2000)
    assert model["delta_ci95"]==pytest.approx([0.1-half,0.1+half])
    assert not model["distinguishable"]
    rare=money_sampling(eq,[(1,{"monetary_usd":2})],2,0.001,(2,7))
    assert rare["stderr_usd"]==0
    assert not rare["distinguishable"]


def test_seeded_preflop_monte_carlo_returns_repeatable_dollar_interval():
    raw=archive({"Hero":100,"V":100},
                "Hero: calls 10\nV: raises 80 to 100 and is all-in\nHero: calls 80 and is all-in\n*** FLOP *** [2c 3s 4d]\n*** TURN *** [2c 3s 4d] [9c]\n*** RIVER *** [2c 3s 4d 9c] [Th]",
                200)
    state=prefix(raw,1)
    result=analyze(state,complete=True,config=RULE,ranges=["AKs"],samples=1000,seed=91)
    row=result["models"][0]
    assert row["equity"]["method"]=="Monte Carlo"
    assert row["sampling"]["stderr_usd"] > 0
    assert row["sampling"]["delta_ci95"][0] < row["delta"]["monetary_usd"] < row["sampling"]["delta_ci95"][1]
    assert result==analyze(state,complete=True,config=RULE,ranges=["AKs"],samples=1000,seed=91)

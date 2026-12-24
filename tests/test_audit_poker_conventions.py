"""Public counterexamples to ambiguous readings of the permanent specification."""
import pytest

from audit.poker.oracle import evaluate
from core import parse
from tests.test_decision_state import archive,FLOP,TURN,RIVER


def assert_counts(raw, key, pair):
    assert evaluate(raw).get(key)==pair
    assert parse(raw).hero.stats.get(key)==pair


@pytest.mark.parametrize("size",[5,9])
def test_previous_bettor_can_continue_after_reclaiming_initiative(size):
    raw=archive({"Hero":300,"B":300}, "\n".join(("Hero: raises 20 to 40","B: calls 20",FLOP,
        "B: checks","Hero: bets 20","B: raises 20 to 40","Hero: raises 20 to 60","B: calls 20",
        TURN,"B: checks","Hero: bets 20","B: folds","Uncalled bet (20) returned to Hero")),200,size=size)
    assert_counts(raw,"Turn cbet",(1,1))
    # Heads-up non-Final keeps source/legacy SB; Final explicitly combines button/SB.
    assert parse(raw).hero.position==("BTN/SB" if size==9 else "SB")


@pytest.mark.parametrize("size",[5,9])
def test_active_pair_only_can_delayed_cbet_with_locked_main_pot(size):
    raw=archive({"Hero":300,"S":300,"B":20}, "\n".join(("Hero: raises 20 to 40","S: calls 30",
        FLOP,"S: checks","Hero: checks",TURN,"S: checks","Hero: bets 20","S: calls 20",
        RIVER,"S: checks","Hero: checks","*** SHOWDOWN ***")),140,size=size)
    # B never folded and has a claim on the main pot, but cannot take any action.
    assert len(parse(raw).players)==3 and parse(raw).players["B"].allin
    assert_counts(raw,"Delayed Turn cbet",(1,1))


@pytest.mark.parametrize("size",[5,9])
def test_check_call_then_reraise_is_not_a_checkraise(size):
    raw=archive({"D":300,"Hero":300,"B":300}, "\n".join(("D: calls 20","Hero: calls 10","B: checks",FLOP,
        "Hero: checks","B: checks","D: bets 20","Hero: calls 20","B: raises 20 to 40",
        "D: calls 20","Hero: raises 20 to 60","B: folds","D: folds","Uncalled bet (20) returned to Hero")),180,size=size)
    assert_counts(raw,"Check raise",(0,1))
    assert_counts(raw,"Flop check-raise",(0,1))

"""No cards remain to come after a river-only all-in. No fold-card imputation."""
from core import parse
from ev import adjusted
from tests.test_decision_state import archive


def river_only():
    return archive({"Hero":100, "V":100}, """Hero: calls 10
V: checks
*** FLOP *** [2c 4d 7s]
V: checks
Hero: checks
*** TURN *** [2c 4d 7s] [9h]
V: checks
Hero: checks
*** RIVER *** [2c 4d 7s 9h] [Kc]
V: bets 80 and is all-in
Hero: calls 80 and is all-in
*** SHOWDOWN ***""",200)


def test_river_only_unrevealed_cards_do_not_lower_coverage():
    h = parse(river_only())
    assert len(h.players["V"].cards) == 0
    assert adjusted(h) == (100.0,"river")


def test_unknown_flop_lock_still_unresolved():
    text = river_only().replace("V: bets 80 and is all-in\nHero: calls 80 and is all-in\n", "")
    text = text.replace("V: checks\nHero: checks\n*** TURN", "V: bets 80 and is all-in\nHero: calls 80 and is all-in\n*** TURN")
    text = text.replace("V: checks\nHero: checks\n*** RIVER", "*** RIVER")
    assert adjusted(parse(text)) == (100.0,"unresolved")

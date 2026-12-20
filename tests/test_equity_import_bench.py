"""Generator must never substitute a newly inserted card a second time."""
import ctypes
from types import SimpleNamespace
import core
import ev
from tools.equity_import_bench import preflop_hand, CARDS


def test_preflop_fixture_king_pair_no_double_substitution():
    cards=[CARDS.index(c) for c in ("Ks","Kd","7c","2c","Th","4d","Ah","9d","3s")]
    f=ev.library().evaluate7
    f.argtypes=[ctypes.POINTER(ctypes.c_int)]
    f.restype=ctypes.c_int
    hand=core.parse(preflop_hand(26500,SimpleNamespace(sample=lambda *_:cards), f))
    assert set(hand.hero.cards)=={"Ks","Kd"}
    assert set(hand.players["UTG"].cards)=={"7c","2c"}

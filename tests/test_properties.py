import ctypes
import io
import itertools
import zipfile

import pytest
from hypothesis import given, settings, strategies as st

import core
import ev
import store
from test_core import five
from tests.fixtures import allin, walk


@given(sb=st.integers(1, 1000), ante=st.integers(0, 100), ident=st.integers(1, 10**12))
@settings(max_examples=100, deadline=None)
def test_walk_accounting(sb, ante, ident):
    h = core.parse(walk(ident, sb, 2 * sb, ante))
    assert h.id == f"BR{ident}"
    assert h.stage == "rush"
    assert h.hero.position == "BB"
    assert sum(p.paid for p in h.players.values()) == h.pot
    assert sum(p.won - p.paid for p in h.players.values()) == 0
    assert h.hero.won - h.hero.paid == sb + 4 * ante
    assert "VPIP" not in h.hero.stats
    assert "PFR" not in h.hero.stats
    assert "3bet" not in h.hero.stats
    assert ev.adjusted(h) == (float(sb + 4 * ante), "actual")


@given(cards=st.lists(st.integers(0, 51), min_size=7, max_size=7, unique=True))
@settings(max_examples=200, deadline=None)
def test_native_rank_matches_independent_five_card_reference(cards):
    f = ev.library().evaluate7
    f.argtypes = [ctypes.POINTER(ctypes.c_int)]
    f.restype = ctypes.c_int
    assert f((ctypes.c_int * 7)(*cards)) == max(
        five(c) for c in itertools.combinations(cards, 5)
    )
    assert f((ctypes.c_int * 7)(*reversed(cards))) == f((ctypes.c_int * 7)(*cards))


@given(cards=st.lists(st.integers(0, 51), min_size=8, max_size=8, unique=True),
       pot=st.integers(1, 10_000))
@settings(max_examples=100, deadline=None)
def test_turn_equity_conserves_pot(cards, pot):
    arr = lambda seq: (ctypes.c_int * len(seq))(*seq)
    f = ev.library().exact_payout
    board = arr(cards[4:])
    a = f(2, arr(cards[:4]), 4, board, 1, arr([3]), arr([pot]))
    b = f(2, arr(cards[2:4] + cards[:2]), 4, board, 1, arr([3]), arr([pot]))
    assert 0 <= a <= pot
    assert 0 <= b <= pot
    assert a + b == pytest.approx(pot, abs=1e-8)


def test_nested_zip_duplicate_and_conflict(tmp_path):
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("hands.txt", walk(1))
    path = tmp_path / "hands.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("nested.zip", inner.getvalue())
        archive.writestr("duplicate.txt", walk(1))
        archive.writestr("conflict.txt", walk(1).replace("00:00:00", "00:00:01"))
    c = store.connect(tmp_path / "test.sqlite")
    try:
        counts, errors = store.import_paths(c, [path])
        assert counts == {"rush": 1, "duplicates": 1, "errors": 1}
        assert "conflicting duplicate" in errors[0]
        assert store.report(c)[0]["n"] == 1
        assert c.execute("SELECT raw FROM hands").fetchone()[0] == walk(1).strip()
    finally:
        c.close()


def test_stage_separation_and_bb_weighting(tmp_path):
    path = tmp_path / "hands.txt"
    path.write_text("\n".join([walk(1, 10, 20, 4), walk(2, 20, 40, 4),
                               walk(3).replace("5-max", "9-max"),
                               walk(4).replace("5-max", "2-max")]), encoding="utf-8")
    c = store.connect(tmp_path / "test.sqlite")
    try:
        counts, errors = store.import_paths(c, [path])
        assert counts == {"rush": 2, "final": 1, "unknown": 1}
        assert not errors
        report, _ = store.report(c)
        assert report["n"] == 2
        assert report["chips"] == 62
        assert report["bb100"] == pytest.approx(110)
        assert report["evbb100"] == pytest.approx(110)
    finally:
        c.close()


def test_allin_opportunity_and_unresolved():
    h = core.parse(allin())
    assert h.hero.stats["3bet"] == (1, 1)
    assert h.players["UTG"].stats["Fold vs 3bet"] == (0, 1)
    h = core.parse(allin().replace("UTG: shows [Ks Kd]\n", ""))
    assert ev.adjusted(h) == (142.0, "unresolved")


def test_reject_unbalanced_pot():
    with pytest.raises(ValueError, match="pot imbalance"):
        core.parse(walk().replace("Total pot 50", "Total pot 51"))


@given(cards=st.lists(st.integers(0, 51), min_size=10, max_size=10, unique=True))
@settings(max_examples=30, deadline=None)
def test_multiway_turn_sidepots_against_independent_enumeration(cards):
    # Three known hands; hero eligible for a three-way main pot and a
    # heads-up side pot with player 1. Enumerate all remaining rivers.
    arr = lambda seq: (ctypes.c_int * len(seq))(*seq)
    board = cards[6:]
    amounts = [101, 57]
    total = 0.0
    deck = set(range(52)) - set(cards)
    for river in deck:
        scores = [max(five(c) for c in itertools.combinations(
            cards[2*i:2*i+2] + board + [river], 5)) for i in range(3)]
        for eligible, amount in ((scores, amounts[0]), (scores[:2], amounts[1])):
            if eligible[0] == max(eligible):
                total += amount / eligible.count(eligible[0])
    actual = ev.library().exact_payout(3, arr(cards[:6]), 4, arr(board), 2,
                                      arr([7, 3]), arr(amounts))
    assert actual == pytest.approx(total / len(deck), abs=1e-8)

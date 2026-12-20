import ctypes
import math
from itertools import permutations
from types import SimpleNamespace
import random

import ev
from preflop_table import BOARDS, TABLE_SIZE, canonical, lookup, table


def test_canonical_table_complete():
    records = table()
    assert records is not None
    assert len(records) == 16 + 12 * TABLE_SIZE
    assert BOARDS == math.comb(48, 5)
    assert lookup((48, 49, 50, 51))[0] * 2 + lookup((48, 49, 50, 51))[1] == BOARDS


def test_suits_and_player_permutations():
    hands = [(48, 45, 50, 43), (48, 49, 44, 45), (0, 5, 10, 15), (4, 8, 5, 9)]
    for h in hands:
        w, t = lookup(h)
        for p in permutations(range(4)):
            transformed = tuple(c // 4 * 4 + p[c % 4] for c in h)
            assert lookup(transformed) == (w, t)
            assert lookup(transformed[2:] + transformed[:2]) == (BOARDS-w-t, t)
        assert lookup((h[1], h[0], h[3], h[2])) == (w, t)
    assert canonical((0, 0, 1, 2)) is None
    assert lookup((0, 1, 2, 52)) is None


def test_exact_payout_matches_native():
    rng = random.Random(28218)
    arr = lambda x: (ctypes.c_int * len(x))(*x)
    for h in [rng.sample(range(52), 4) for _ in range(36)]:
        players = [SimpleNamespace(cards=['23456789TJQKA'[c//4]+'cdhs'[c%4] for c in h[i:i+2]]) for i in (0,2)]
        masks, amounts = [3, 1, 2, 3], [701, 13, 30, 11]
        expected = ev.library().exact_payout(2, arr(h), 0, arr([]), len(masks), arr(masks), arr(amounts))
        assert ev.payout(players, [], masks, amounts) == expected
        w, t = lookup(h)
        assert (2*w+t)/BOARDS == ev.library().exact_payout(2, arr(h), 0, arr([]), 1, arr([3]), arr([2]))


def test_full_table_keys_and_counts():
    from preflop_table import HEADER, RECORD, decode
    from tools.generate_equity_table import keys
    raw = table()
    assert raw is not None
    expected = keys()
    observed = list(RECORD.iter_unpack(raw[HEADER.size:]))
    assert [r[0] for r in observed] == expected
    for k, w, t in observed:
        assert 0 <= w <= BOARDS and 0 <= t <= BOARDS-w
        cards = decode(k)
        assert canonical(cards) == (k, False)
        assert lookup(cards[2:] + cards[:2]) == (BOARDS-w-t,t)


def test_lookup_replaces_only_eligible_native_calls(monkeypatch, tmp_path):
    import preflop_table as pf
    h = (48,49,44,45)
    p = [SimpleNamespace(cards=['Ac','Ad']), SimpleNamespace(cards=['Kc','Kd'])]
    native = ev.library()
    expected = native.exact_payout(2,(ctypes.c_int*4)(*h),0,(ctypes.c_int*0)(),1,
                                  (ctypes.c_int*1)(3),(ctypes.c_int*1)(101))
    assert ev.payout(p,[],[3],[101]) == expected
    with monkeypatch.context() as m:
        def forbidden():
            raise AssertionError('table hit must not enumerate')
        m.setattr(ev,'library',forbidden)
        assert ev.payout(p,[],[3],[101]) == expected
    path = tmp_path/'corrupt.bin'
    assert pf.read_table(path) is None
    raw=pf.table()
    path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    assert pf.read_table(path) is None
    with monkeypatch.context() as m:
        m.setattr(pf,'table',lambda:None)
        assert ev.payout(p,[],[3],[101]) == expected
    assert ev.payout(p,['2c','3d','4h','5s'],[3],[101]) == native.exact_payout(
        2,(ctypes.c_int*4)(*h),4,(ctypes.c_int*4)(0,5,10,15),1,
        (ctypes.c_int*1)(3),(ctypes.c_int*1)(101))


def test_threaded_lookup_matches_serial():
    from concurrent.futures import ThreadPoolExecutor
    rng=random.Random(44)
    cards=[rng.sample(range(52),4) for _ in range(3000)]
    expected=list(map(lookup,cards))
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(lookup,cards)) == expected


def test_non_integer_pot_input_preserves_native_rejection():
    import pytest
    p = [SimpleNamespace(cards=['Ac','Ad']), SimpleNamespace(cards=['Kc','Kd'])]
    with pytest.raises(TypeError):
        ev.payout(p, [], [3], [100.5])

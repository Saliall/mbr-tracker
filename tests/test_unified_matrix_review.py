"""Independent dealt-card cohort from ordinary five-handed BTN RFI hand histories."""
from collections import Counter, defaultdict
from contextlib import closing
from itertools import combinations
from night_stats import detail
from store import connect, import_paths
from strategy_lab import model as strategy_model
from tests.test_decision_state import archive

DECK = [rank + suit for rank in '23456789TJQKA' for suit in 'cdhs']


def row(i, cards, hit):
    moves = ["UTG: folds", "CO: folds"] + ([
        "Hero: raises 20 to 40", "SB: folds", "BB: folds", "Uncalled bet (20) returned to Hero"
    ] if hit else ["Hero: folds", "SB: folds"])
    return archive(dict.fromkeys(['Hero', 'SB', 'BB', 'UTG', 'CO'], 500),
                   '\n'.join(moves), 50 if hit else 30, winner="Hero" if hit else "BB",
                   size=5, hero=cards).replace('#BR9:', f'#BR{10000+i}:')


def test_all_1326_raw_hands_to_scoped_physical_ledger(tmp_path):
    raws, expected, labels, members = [], {}, defaultdict(Counter), defaultdict(set)
    for i, (a, b) in enumerate(combinations(DECK, 2)):
        reps = 1 + (i % 3 == 0)  # intentionally unequal physical exposures
        hits = 0
        for rep in range(reps):
            hit = (i + rep) % 4 in (0, 3)
            hits += hit
            raws.append(row(len(raws), f'[{b} {a}]' if i % 2 else f'[{a} {b}]', hit))
        expected[a + b] = [hits, reps]
        hand_class = b[0] + a[0] + ('' if a[0] == b[0] else 's' if a[1] == b[1] else 'o')
        members[hand_class].add(a + b)
        labels[hand_class].update(hits=hits, opportunities=reps, hands=reps)
    # A missing suit/pair must never be guessed from later text, even when it matches a known key.
    unknowns = [row(len(raws), '[Ah]', False),
                row(len(raws)+1, '[As Ad]', True).replace('Dealt to Hero [As Ad]\n', '')
                + '\nSeat 1: Hero (button) showed [As Ad] and won (50)']
    fixture = tmp_path / 'matrix-synthetic.txt'
    fixture.write_text('\n'.join(raws+unknowns), encoding='utf-8')
    with closing(connect(':memory:')) as db:
        _, errors = import_paths(db, [fixture])
        assert not errors, errors[:2]
        q = dict(stage='rush', stat='RFI', physical=True, popup_scope={'position':'BTN'})
        d = detail(db, q)
        assert set(d['classes']) == set(labels) and len(labels) == 169
        assert d['classes'] == labels
        assert {k:set(v) for k,v in strategy_model().items()} == members
        assert all(len(v) == (6 if len(k)==2 else 4 if k.endswith('s') else 12) for k,v in members.items())
        assert len(expected) == 1326 and d['physical'] == expected
        assert d['known_hands'] == d['known_opps'] == len(raws)
        assert d['seen'] == d['opportunities'] == len(raws) + 2
        assert d['known_hits'] == sum(v[0] for v in expected.values()) == d['hits']-1
        assert not detail(db, {**q, 'stage':'final'})['physical']

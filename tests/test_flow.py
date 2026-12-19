from contextlib import closing

import pytest

import store
from explorer import explore
from tests.fixtures import walk


def hand(c, i, stage, stack, net, tournament='T', seats=2):
    c.execute('''INSERT INTO hands(id,tournament,stage,played,bb,net,raw,digest,buyin)
                 VALUES(?,?,?,?,100,?,'x','x','1')''', (str(i), tournament, stage, f'2026/01/0{i}', net))
    for seat in range(seats):
        c.execute('INSERT INTO players(hand_id,name,stack,seat) VALUES(?,?,?,?)',
                  (str(i), str(seat) if seat else 'Hero', 1500 if seat else stack, seat+1))


@pytest.mark.parametrize('chips,bucket', [(499, 0), (500, 1), (1000, 2), (1500, 3), (2000, 4), (3000, 5)])
def test_transition(chips, bucket):
    with closing(store.connect(':memory:')) as c:
        hand(c, 1, 'rush', 1000, chips-1000)
        hand(c, 2, 'final', chips, -50, seats=9)
        hand(c, 3, 'final', chips-50, -10, seats=8)
        hand(c, 4, 'rush', 1000, -1000, 'B')
        hand(c, 5, 'unknown', 714, -714, 'U')
        f = dict(transitions=True)
        result = explore(c, f)
        m = result['metrics']
        assert (m['observed'], m['known'], m['rate'], m['incomplete']) == (3, 2, 50, 1)
        assert m['chips'] == chips and m['median_bb'] == chips/100
        assert m['share'] == pytest.approx(100*chips/(chips+12000))
        assert m['rank'] == (9 if chips < 1500 else 1)
        assert result['bins'][bucket] == sum(result['bins']) == 1
        assert explore(c, dict(f, date_to='2026/01/02'))['metrics']['finals'] == 1
        assert explore(c, dict(f, buyin='3'))['metrics']['rate'] is None
        assert explore(c, {'tournament': 'T'})['count'] == 3
        c.execute("UPDATE hands SET net=net+1 WHERE id='1'")
        assert explore(c, f)['metrics']['chips'] is None
        c.execute("UPDATE hands SET net=net-1 WHERE id='1'")
        c.execute("DELETE FROM players WHERE hand_id='2' AND seat=9")
        assert explore(c, f)['metrics']['probable'] == 0


def test_reopen_and_duplicate(tmp_path):
    db = tmp_path / 'test.sqlite3'
    sample = tmp_path / 'hand.txt'
    sample.write_text(walk(1), encoding='utf8')
    with closing(store.connect(db)) as c:
        assert store.import_paths(c, [sample])[0]['rush'] == 1
    with closing(store.connect(db)) as c:
        assert store.import_paths(c, [sample])[0]['duplicates'] == 1
        assert explore(c, {'stage': 'rush'})['n'] == 1
        assert not store.needs_reanalysis(c)


def test_outcome_prefix_and_end_are_distinct():
    with closing(store.connect(':memory:')) as c:
        hand(c, 1, 'rush', 1000, 250)
        hand(c, 2, 'final', 1250, -50, seats=9)
        hand(c, 3, 'final', 1200, -1200)
        def item():
            return explore(c, {'transitions': True})['items'][0]
        assert item()['history'] == 'Bust observed'
        assert item()['chips'] == 1250
        c.execute("UPDATE hands SET net=-100 WHERE id='3'")
        assert item()['history'] == 'End unverified'
        c.execute("UPDATE players SET stack=1100 WHERE hand_id='3' AND name='Hero'")
        assert item()['history'] == 'Gap or conflict'
        assert item()['chips'] == 1250
        c.execute("UPDATE players SET seat=2 WHERE hand_id='2' AND seat=9")
        assert 'chips' not in item()
        c.execute("UPDATE hands SET played='2026/01/02' WHERE id='1'")
        assert item()['outcome'] == 'Final'
        assert item()['status'] == 'Incomplete'


def test_final_without_rush_or_with_unknown():
    with closing(store.connect(':memory:')) as c:
        hand(c, 3, 'final', 1500, 100, seats=9)
        for stage in (None, 'unknown'):
            if stage:
                hand(c, 1, 'rush', 1000, 500)
                hand(c, 2, stage, 1500, 0)
            m = explore(c, {'transitions': True})['metrics']
            assert m['finals'] == 1 and not m['probable']
            assert m['chips'] is None

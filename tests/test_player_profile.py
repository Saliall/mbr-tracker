"""Explorer contract used by Player Profile; synthetic data only."""
from contextlib import closing

import pytest

import store
from desktop import run
from explorer import explore
from tests.fixtures import walk


@pytest.fixture
def sample():
    with closing(store.connect(':memory:')) as c:
        for i, pos in enumerate(['SB', 'BB', 'BB'], 1):
            c.execute('''INSERT INTO hands(id,tournament,stage,played,bb,net,ev,raw,digest,buyin,level)
                         VALUES(?,1,'final',?,20,20,10,'raw','x','1',3)''',
                      (str(i), f'2026/02/0{i}'))
            c.execute("INSERT INTO players(hand_id,name,position,effective_bb) VALUES(?,'Hero',?,?)",
                      (str(i), pos, i * 10))
            c.execute("INSERT INTO players(hand_id,name) VALUES(?,'Other')", (str(i),))
            for stat, hits, opps in [('3bet', int(i == 2), 1), ('Flop cbet', 0, 1),
                                     ('Turn bet', i, 3), ('River bet', 0, 0)]:
                c.execute("INSERT INTO stats VALUES(?,'Hero',?,?,?)", (str(i), stat, hits, opps))
        yield c


def test_profile_counts_and_drill(sample):
    statements = []
    sample.set_trace_callback(statements.append)
    result = explore(sample, dict(stage='final'))
    assert len([s for s in statements if 'JOIN stats' in s]) == 1
    assert result['stats']['3bet'] == [1, 3]
    assert result['stats']['Flop cbet'] == [0, 3]
    assert 'River bet' not in result['stats']
    by_position = {r['position']: r['counts'] for r in result['positions']}
    assert by_position['SB']['3bet'] == [0, 1]
    assert by_position['BB']['Turn bet'] == [5, 6]
    query = dict(stage='final', chosen=['BB'])
    assert explore(sample, query)['stats'] == by_position['BB']
    assert explore(sample, dict(query, page=True, stat='3bet', hits=True))['count'] == 1
    assert explore(sample, dict(query, page=True, stat='3bet', hits=False))['count'] == 2


def test_profile_scope(sample):
    f = dict(stage='final', date_from='2026/02/02', date_to='2026/02/03', position='BB',
             min_bb='20', max_bb='30', level='3', buyin='1', seats='2')
    result = explore(sample, f)
    assert result['n'] == 1 and result['stats']['Turn bet'] == [2, 3]
    assert result['summary']['bb100'] == 100 and result['summary']['evbb100'] == 50
    for key, value in dict(stage='rush', seats='3', date_from='2026/02/03', date_to='2026/02/02',
                           min_bb='21', max_bb='20', level='4', buyin='2', position='SB',
                           chosen=['SB']).items():
        other = {**f, key: value}
        empty = explore(sample, other)
        assert empty['n'] == 0 and empty['stats'] == {}, key
        assert explore(sample, dict(other, page=True))['count'] == 0


def test_profile_database_switch(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    original = run('database', {'action': 'list'})[0]['id']
    second = run('database', {'action': 'create', 'name': 'Second'})
    source = tmp_path / 'test.txt'
    source.write_text(walk(1), encoding='utf8')
    assert run('import', [source])[0]['rush'] == 1
    for key, expected in [(original, 1), (second, 0), (original, 1)]:
        run('database', {'action': 'switch', 'key': key})
        snapshot = run('explore', {'stage': 'rush'})
        assert snapshot['n'] == expected
        assert len(snapshot['positions']) == expected

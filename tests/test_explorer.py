import sqlite3
from contextlib import closing

import store
from explorer import explore


def test_positions():
    with closing(sqlite3.connect(':memory:')) as c:
        c.row_factory = sqlite3.Row
        c.executescript(store.SCHEMA)
        for i, pos, bb, net in [(1, 'SB', 10, 20), (2, 'BB', 20, -20), (3, 'BB', 40, 0)]:
            c.execute('''INSERT INTO hands(id,tournament,stage,played,bb,net,ev,raw,digest,buyin,ev_status)
                         VALUES(?,1,'rush',?,?,?,?, 'x','x','1','ok')''',
                      (str(i), f'2026/01/0{i}', bb, net, net / 2))
            c.execute("INSERT INTO players(hand_id,name,position) VALUES(?,'Hero',?)", (str(i), pos))
            c.execute("INSERT INTO stats VALUES(?,'Hero','VPIP',?,1)", (str(i), int(i == 2)))
        f = dict(stage='rush', buyin='1', date_to='2026/01/03')
        out = explore(c, f)
        assert out['graph'][-1] == [2, 1, 0.5]
        assert out['stats']['VPIP'] == [1, 2]
        f.update(chosen=['BB', 'BB'])
        assert explore(c, f)['graph'][-1] == [1, -1, -0.5]
        assert explore(c, dict(f, chips=True))['graph'][-1] == [1, -20, -10]
        assert explore(c, dict(f, stage='final'))['n'] == 0
        assert explore(c, dict(f, page=True, stat='VPIP', hits=True))['count'] == 1


def test_shared_filters_paging_and_opportunities():
    with closing(store.connect(':memory:')) as c:
        for i in range(105):
            c.execute("""INSERT INTO hands(id,tournament,stage,played,bb,net,ev,raw,digest,buyin)
                         VALUES(?,1,'final','2026/01/01',?,20,10,'raw','x','1')""", (str(i), 10 if i%2 else 20))
            c.execute("INSERT INTO players(hand_id,name,position) VALUES(?,'Hero',?)",
                      (str(i), 'SB' if i%2 else 'BB'))
            c.execute("INSERT INTO stats VALUES(?,'Hero','Raise',?,2)", (str(i), i%2))
        f = dict(stage='final', chosen=['SB','BB'], date_from='2026/01/01', date_to='2026/01/02')
        d = explore(c, f)
        assert d['graph'][-1] == [105, 157, 78.5]
        assert d['summary']['chips'] == 2100 and d['stats']['Raise'] == [52,210]
        assert explore(c, dict(f, chips=True))['trend'] == d['graph']
        first = explore(c, dict(f, page=True, stat='Raise'))
        last = explore(c, dict(f, page=True, stat='Raise', offset=100))
        assert first['count'] == 105 and len(last['rows']) == 5
        assert len({r['id'] for r in first['rows'] + last['rows']}) == 105
        assert explore(c, dict(f, page=True, stat='Raise', hits=True))['count'] == 52
        assert explore(c, dict(f, seats=2))['stats'] == {}

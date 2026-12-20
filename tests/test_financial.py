from contextlib import closing
import sqlite3

import store
from explorer import explore
from tests.fixtures import walk
from tests.test_ux_import import finished_summary


def summary(ident, *, cost='$0.5+$0.08+$0.42', nominal='1', payout='$0', date='2026/01/01 00:00:00'):
    text = finished_summary(buyin=nominal, start=date).replace('Tournament #1,', f'Tournament #{ident},')
    text = text.replace('$0.5+$0.08+$0.42', cost)
    return text.replace('You received a total of $0.', f'You received a total of {payout}.' if payout else '')


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding='utf-8')
    return path


def financial(c, **filters):
    return explore(c, dict(financial=True, **filters))


def test_exact_financial_totals_and_filtering(tmp_path):
    inputs = [write(tmp_path, f'{i}.txt', text) for i, text in enumerate([
        summary(1, payout='$2.75'), summary(2, payout='$0'),
        summary(3, cost='$2+$0.25+$2.75', nominal='5', payout='$7.50', date='2026/01/02 00:00:00'),
        summary(4, payout=None), summary(5, payout=None, cost='unknown'),
    ])]
    with closing(store.connect(tmp_path/'a.db')) as c:
        assert not store.import_paths(c, inputs)[1]
        assert not store.import_paths(c, inputs)[1]
        report = financial(c)
        assert report['known'] == 5
        assert report['total'] == dict(count=3, cost=700, payout=1025, profit=325, roi=325/7, average=325/3)
        assert report['graph'] == [[0, 0], [1, 175], [2, 75], [3, 325]]
        assert financial(c, stage='final', position='BB', min_bb='50', research={'hands':['AA']}) == report
        assert financial(c, buyin='1.00')['total']['count'] == 2
        assert financial(c, date_from='2026/01/02')['total']['profit'] == 250
        assert financial(c, date_to='2026/01/02')['known'] == 4


def test_missing_money_enrichment_legacy_and_conflict(tmp_path):
    hand = write(tmp_path,'hand.txt', walk(1))
    first = write(tmp_path,'missing.txt',summary(1,payout=None))
    known = write(tmp_path,'known.txt',summary(1,payout='$1.25'))
    clash = write(tmp_path,'clash.txt',summary(1,payout='$3'))
    db = tmp_path/'old.db'
    with closing(store.connect(db)) as c:
        store.import_paths(c,[hand,first])
        before = [tuple(row) for row in c.execute('SELECT * FROM hands')]
        c.execute('DROP TABLE tournament_finance')
        c.commit()
    import database_manager
    assert database_manager.verify(db) == store.ANALYSIS_VERSION
    with closing(store.connect(db)) as c:
        assert financial(c)['known'] == 1
        assert financial(c)['total']['roi'] is None
        store.import_paths(c,[known,first])
        assert financial(c)['total']['profit'] == 25
        assert [tuple(row) for row in c.execute('SELECT * FROM hands')] == before
        store.import_paths(c,[clash,known])
        assert financial(c)['known'] == 1
        assert financial(c)['total']['count'] == 0
        assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'


def test_copy_whole_tournament_and_backup(tmp_path, monkeypatch):
    import database_manager as dbm
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    p = write(tmp_path,'hand.txt',walk(1))
    s = write(tmp_path,'summary.txt',summary(1,payout='$1.50'))
    with dbm.session() as manager:
        with closing(manager.connect()) as c:
            store.import_paths(c,[p,s])
            expected = financial(c)
            ident = c.execute('SELECT id FROM hands').fetchone()[0]
        dest = manager.create('Copy')
        equivalent = write(tmp_path,'equivalent.txt',summary(1,nominal='1.00',payout='$1.50'))
        with closing(manager.connect(dest)) as c:
            store.import_paths(c,[equivalent])
        manager.copy(dest,[ident],tournaments=True)
        manager.copy(dest,[ident],tournaments=True)
        with closing(manager.connect(dest)) as c:
            assert financial(c) == expected
        target=tmp_path/'backup.db'
        dbm.snapshot(manager.get(dest)['path'],target)
        with closing(sqlite3.connect(target)) as c:
            assert c.execute('SELECT count(*) FROM tournament_finance').fetchone()[0] == 1

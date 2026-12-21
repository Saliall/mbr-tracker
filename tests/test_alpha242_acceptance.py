"""Acceptance regressions: supported v4 schema, untouched source rows, fresh archive."""
from contextlib import closing
import sqlite3

import pytest

import database_manager as dm
from desktop import run
import store
from tests.fixtures import walk


def legacy_v4(path,tmp_path):
    source=tmp_path/'hands.txt'
    source.write_text(walk(1))
    with closing(store.connect(path)) as c:
        assert not store.import_paths(c,[source])[1]
        baseline=[tuple(r) for r in c.execute('SELECT * FROM hands')]
        # alpha.4's precise set of tables: final_context already existed,
        # pokercraft_finishes (v5) and additive subsequent tables did not.
        c.executescript('''DROP TABLE pokercraft_finishes; DROP TABLE tournament_finance;
            DROP TABLE audit24_state; DROP TABLE audit241_state; DROP TABLE summary_diagnostics;
            DROP TABLE ev_diagnostics; PRAGMA user_version=4;''')
    return baseline


def test_v4_startup_backup_before_schema_change(tmp_path,monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path))
    path=store.db_path()
    baseline=legacy_v4(path,tmp_path)
    assert dm.verify(path)==4
    status=run('status',None)
    assert status['needs'] and status['totals']=={'rush':1}
    copies=list(path.parent.glob(path.name+'.pre-alpha24.2-schema-v4-*.sqlite3'))
    assert len(copies)==1
    with closing(sqlite3.connect(copies[0])) as old:
        assert old.execute('PRAGMA user_version').fetchone()[0]==4
        assert not old.execute("SELECT 1 FROM sqlite_master WHERE name='pokercraft_finishes'").fetchone()
        assert old.execute('SELECT * FROM hands').fetchall()==baseline
        assert old.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    def forbidden(*args,**kwargs):raise AssertionError('No equity recalculation on v4+')
    monkeypatch.setattr(store,'adjusted',forbidden)
    assert run('report',{})['summary']['n']==1
    with closing(store.connect(path)) as c:
        assert c.execute('PRAGMA user_version').fetchone()[0]==7
        assert [tuple(r) for r in c.execute('SELECT * FROM hands')]==baseline
        assert dm.inspect_db(c,True)==7
        assert not c.execute('SELECT * FROM pokercraft_finishes').fetchone()
    assert len(list(path.parent.glob(path.name+'.pre-alpha24.2-schema-v4-*.sqlite3')))==1


def test_backup_failure_prevents_schema_write(tmp_path,monkeypatch):
    path=tmp_path/'old.sqlite3'
    baseline=legacy_v4(path,tmp_path)
    def denied(*a,**k):raise OSError('simulated disk full')
    monkeypatch.setattr(dm,'snapshot',denied)
    with pytest.raises(OSError,match='simulated disk full'):
        store.connect(path,migrate=False)
    with closing(sqlite3.connect(path)) as c:
        assert c.execute('SELECT * FROM hands').fetchall()==baseline
        assert c.execute('PRAGMA user_version').fetchone()[0]==4
        assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='pokercraft_finishes'").fetchone()


def test_v5_missing_required_evidence_and_foreign_db_not_accepted(tmp_path):
    path=tmp_path/'bad.sqlite3'
    legacy_v4(path,tmp_path)
    with closing(sqlite3.connect(path)) as c:
        c.execute('PRAGMA user_version=5')
    with pytest.raises(ValueError,match='pokercraft_finishes'):
        dm.verify(path)
    with closing(sqlite3.connect(path)) as c:
        c.execute('CREATE TABLE pokercraft_finishes(tournament TEXT PRIMARY KEY, bogus TEXT)')
    with pytest.raises(ValueError,match='pokercraft_finishes'):
        dm.verify(path)
    foreign=tmp_path/'foreign.sqlite'
    with closing(sqlite3.connect(foreign)) as c:
        c.execute('CREATE TABLE records(value TEXT)')
    with pytest.raises(ValueError,match='hands'):
        dm.verify(foreign)


def test_fresh_main_status_does_not_request_reanalysis(tmp_path,monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path))
    status=run('status',None)
    assert not status['needs'] and not status['totals']
    assert dm.verify(store.db_path())==7
    assert not list(store.db_path().parent.glob('*.pre-alpha*.sqlite3'))


def test_acceptance_fixture_matrix_and_session_rates(tmp_path):
    from tools.ui_layout_fixture import build_alpha242
    from night_stats import detail
    from explorer import explore
    p=tmp_path/'layout.txt'
    build_alpha242(p)
    with closing(store.connect(':memory:')) as c:
        assert store.import_paths(c,[p])==({'rush':10,'final':2},[])
        for stat,pos,mid,zero in [('RFI','UTG','AKs','KK'),('VPIP','UTG','AKs','KK'),('3bet','BTN','AQo','QQ')]:
            q={'stage':'rush','stat':stat,'popup_scope':{'position':pos}}
            cells=detail(c,q)['classes']
            assert cells['AA']['hits']==cells['AA']['opportunities']
            assert (cells[mid]['hits'],cells[mid]['opportunities'])==(1,2)
            assert cells[zero]['hits']==0 and cells[zero]['opportunities']==1
            assert '72o' not in cells
            assert detail(c,{**q,'position':'BB'})['classes']=={}
            hands=explore(c,{**q,'popup_scope':{'position':pos,'holding':mid},'hits':False,'page':True})
            assert hands['count']==2
        q={'session_id':'77','session_gap':30,'breakdown':True}
        for stage,n,net,sd,nsd in [('rush',9,342,142,200),('final',2,168,142,26)]:
            d=explore(c,{**q,'stage':stage})
            assert d['n']==n and d['summary']['bb100']==pytest.approx(100*net/20/n)
            assert d['breakdown']['showdown'][-1]==pytest.approx(sd/20)
            assert d['breakdown']['non_showdown'][-1]==pytest.approx(nsd/20)
            assert d['summary']['evbb100'] is not None
        c.execute("UPDATE hands SET ev=NULL WHERE id='BR110'")
        d=explore(c,{**q,'stage':'final'})
        assert d['summary']['evbb100'] is None and d['summary']['bb100']==420
        e=explore(c,{**q,'stage':'final','session_id':'99'})
        assert e['n']==0

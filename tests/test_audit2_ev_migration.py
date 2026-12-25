"""Opening an audit.1-style stored ambiguous mixed pot must run the new repair."""
from contextlib import closing
import sqlite3
import pytest
import store
from tests.test_audit2_mathematics import split_history


@pytest.mark.parametrize("entrypoint", ["connect", "desktop_prepare", "import"] )
def test_audit2_ev_repair_runs_on_open_and_is_idempotent(tmp_path, entrypoint):
    p=tmp_path/'old.sqlite3'; source=tmp_path/'fixture.txt'
    source.write_text(split_history(185),encoding='utf-8')
    with closing(store.connect(p)) as c:
        assert store.import_paths(c,[source])[1]==[]
        with c:
            c.execute("UPDATE hands SET ev=72.85 WHERE id='BR9'")
            c.execute("INSERT OR REPLACE INTO ev_diagnostics VALUES('BR9','ambiguous_odd_chip')")
            c.execute('DROP TABLE IF EXISTS audit2_ev_state')
        facts=tuple(c.execute('SELECT id,raw,digest,net,actions FROM hands').fetchone())
    with closing(store.connect(p, migrate=entrypoint=="connect")) as c:
        if entrypoint=="desktop_prepare":
            from desktop import prepare
            prepare(c, lambda _:None)
        elif entrypoint=="import":
            store.import_paths(c,[])
        assert c.execute('SELECT ev FROM hands').fetchone()[0]==pytest.approx(73.35)
        assert not c.execute('SELECT 1 FROM ev_diagnostics').fetchone()
        assert tuple(c.execute('SELECT id,raw,digest,net,actions FROM hands').fetchone())==facts
        assert c.execute('SELECT count(*) FROM audit2_ev_state').fetchone()[0]==1
    assert list(tmp_path.glob('old.sqlite3.pre-*.sqlite3'))
    with closing(store.connect(p)) as c:
        assert c.total_changes==0
        assert c.execute('SELECT ev FROM hands').fetchone()[0]==pytest.approx(73.35)
    with closing(sqlite3.connect(p)) as c:
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

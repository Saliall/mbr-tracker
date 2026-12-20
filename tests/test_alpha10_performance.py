from contextlib import closing
import sqlite3

from explorer import explore
from tests.fixtures import walk
import store


def test_revision_cache_scopes_mutations_and_replacement(tmp_path):
    from archive_cache import ArchiveCache
    a,b=tmp_path/"a.sqlite",tmp_path/"b.sqlite"
    for p in (a,b):
        with closing(sqlite3.connect(p)) as c:
            c.execute("CREATE TABLE t(x)")
            with c: c.execute("INSERT INTO t VALUES (1)")
    cache=ArchiveCache(limit=2)
    work=lambda db: [db.execute("SELECT x FROM t").fetchone()[0]]
    def read(path):
        with closing(sqlite3.connect(path)) as c:
            c.execute("BEGIN")
            return cache.get(path,"explore",{"page":True},lambda:work(c),lambda:False)
    try:
        assert read(a)==read(a)==[1] and cache.hits==1
        with closing(sqlite3.connect(a)) as c, c: c.execute("UPDATE t SET x=8")
        assert read(a)==[8] and cache.hits==1
        assert read(b)==[1] and cache.hits==1
        assert read(b)==[1] and cache.hits==2
        try:
            a.replace(b)
        except PermissionError as exc:
            # SQLite's Windows file handle can deny replacement while the
            # observer is open. The app closes it before managed mutations.
            assert getattr(exc, "winerror", None) in (5, 32)
            cache.clear()
            a.replace(b)
        assert read(b)==[8] and cache.hits==2
        cache.clear()
        assert read(b)==[8] and cache.hits==2
    finally:
        cache.close()


def test_cache_does_not_store_cancelled_or_midflight_external_write(tmp_path):
    from archive_cache import ArchiveCache
    p=tmp_path/"a.sqlite"
    with closing(sqlite3.connect(p)) as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("CREATE TABLE t(x)")
        with c:c.execute("INSERT INTO t VALUES(1)")
    cache=ArchiveCache()
    calls=[]
    def inconsistent():
        calls.append(1)
        with closing(sqlite3.connect(p)) as c, c:c.execute("UPDATE t SET x=2")
        return [1]
    try:
        assert cache.get(p,"explore",{},inconsistent,lambda:False)==[1]
        assert cache.get(p,"explore",{},lambda:[2],lambda:False)==[2]
        assert len(calls)==1 and cache.hits==0
        # A cancelled computation, even if it finishes cooperatively, is not memoized.
        assert cache.get(p,"explore",{"selected":1},lambda:[7],lambda:True)==[7]
        assert cache.get(p,"explore",{"selected":1},lambda:[9],lambda:False)==[9]
        assert cache.hits==0
    finally:cache.close()


def test_fast_shell_preserves_latest_hand_and_metadata(tmp_path):
    from desktop import snapshot
    p=tmp_path/"hands.txt"
    p.write_text("\n".join(walk(n).replace('00:00:00',f'00:00:{n:02d}') for n in range(1,8)),encoding="utf-8")
    with closing(store.connect(tmp_path/"data.sqlite")) as c:
        assert not store.import_paths(c,[p])[1]
        full=snapshot(c,{},ui_shell=True)
        light=snapshot(c,{},ui_shell=True,shell_lite=True)
        assert light=={**full,"rows":full["rows"][:1]}


def test_batched_popup_preserves_population_without_opportunities(tmp_path):
    p=tmp_path/"hands.txt"
    p.write_text(walk(20),encoding="utf-8")
    with closing(store.connect(tmp_path/"data.sqlite")) as c:
        assert store.import_paths(c,[p])==({"rush":1},[])
        a=explore(c,dict(stage="rush",popup_stats=["RFI"],popup_group="seats"))
        assert a=={"rows":{"5":{"hands":1,"stats":{}}}}


def test_optional_indexes_preserve_exact_snapshot_and_rollback_on_denial(tmp_path, monkeypatch):
    from performance_indexes import ensure
    from types import SimpleNamespace
    path=tmp_path/"t.txt"
    path.write_text("\n".join(walk(n).replace('00:00:00',f'00:00:{n:02d}') for n in range(1,8)),encoding="utf-8")
    with closing(store.connect(tmp_path/"data.sqlite")) as c:
        assert not store.import_paths(c,[path])[1]
        q=dict(stage="rush",graph_only=True,breakdown=True,research={"holding":["AA"]})
        before=explore(c,q)
        assert not ensure(c,minimum=8192)
        monkeypatch.setattr("performance_indexes.shutil.disk_usage",lambda _:SimpleNamespace(free=0))
        assert not ensure(c)
        assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='perf_hand_order'").fetchone()
        monkeypatch.setattr("performance_indexes.shutil.disk_usage",lambda _:SimpleNamespace(free=2**31))
        c.set_authorizer(lambda action,_x,_y,_z,_w: sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_CREATE_INDEX and _x=='perf_hero_ledger' else sqlite3.SQLITE_OK)
        import pytest
        with pytest.raises(sqlite3.DatabaseError):ensure(c)
        c.set_authorizer(None)
        assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='perf_hand_order'").fetchone()
        assert ensure(c)
        assert explore(c,q)==before
        assert c.execute("PRAGMA user_version").fetchone()[0]==store.ANALYSIS_VERSION
        assert c.execute("PRAGMA integrity_check").fetchone()[0]=='ok'


def test_crash_inside_hand_keeps_committed_history_and_restart(tmp_path):
    import subprocess
    import sys
    p=tmp_path/"hands.txt"
    data=tmp_path/"data.sqlite"
    p.write_text(walk(830)+"\n"+walk(831),encoding="utf-8")
    child=r"""
import os,sys,store
c=store.connect(sys.argv[1])
def stop(sql):
    if sql.startswith("INSERT INTO players") and "'BR831'" in sql:
        os._exit(37)
c.set_trace_callback(stop)
store.import_paths(c,[sys.argv[2]])
"""
    result=subprocess.run([sys.executable,"-c",child,str(data),str(p)],check=False)
    assert result.returncode==37
    with closing(store.connect(data)) as c:
        assert c.execute("SELECT id FROM hands").fetchone()[0]=="BR830"
        assert not c.execute("SELECT 1 FROM hands WHERE id='BR831'").fetchone()
        assert c.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert c.execute("PRAGMA foreign_key_check").fetchone() is None
        assert store.import_paths(c,[p])==({"duplicates":1,"rush":1},[])


def test_overview_tournament_projection_is_the_same_report(tmp_path):
    p=tmp_path/"t.txt"
    p.write_text(walk(20),encoding="utf-8")
    with closing(store.connect(tmp_path/"data.sqlite")) as c:
        assert not store.import_paths(c,[p])[1]
        q=dict(stage="rush",transitions=True)
        a=explore(c,q)
        subset=explore(c,{**q,"transitions_summary":True})
        assert subset=={k:a[k] for k in ("metrics","stack_places","placements")}

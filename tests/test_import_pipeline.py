from contextlib import closing
from pathlib import Path
import store
from tests.fixtures import walk

def rows(c):
    return {t:[tuple(r) for r in c.execute('SELECT * FROM '+t+' ORDER BY 1,2')]
            for t in ('hands','players','stats','final_context','pokercraft_finishes')}

def test_batch_and_workers_match_reference(tmp_path):
    from tools.representative import synthetic
    p=tmp_path/'hands.txt'
    p.write_text('\n'.join(synthetic(i) for i in range(1,33)),encoding='utf-8')
    with closing(store.connect(tmp_path/'base.sqlite')) as a, closing(store.connect(tmp_path/'new.sqlite')) as b:
        r=store.import_paths(a,[p],detailed=True)
        s=store.import_paths(b,[p],detailed=True,batch_size=8,workers=2)
        assert r==s
        assert rows(a)==rows(b)
        rr=store.import_paths(a,[p],detailed=True)
        ss=store.import_paths(b,[p],detailed=True,batch_size=8,workers=2)
        assert rr==ss
        assert b.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

def test_cancel_commit_and_resume(tmp_path):
    p=tmp_path/'t.txt'
    p.write_text('\n'.join(walk(i) for i in range(1,51)),encoding='utf-8')
    with closing(store.connect(tmp_path/'new.sqlite')) as c:
        seen=[]
        def progress(event):
            seen.append(event)
        # Cancel at a real committed boundary via the writer callback.
        result=store.import_paths(c,[p],progress=progress,detailed=True,batch_size=8,
            cancelled=lambda: any(e.get('imported',0)>=8 for e in seen))
        assert result[2]['stopped'] and 0<result[2]['imported']<50
        first=c.execute('SELECT COUNT(*) FROM hands').fetchone()[0]
        assert first==result[2]['imported']
        result=store.import_paths(c,[p],detailed=True,batch_size=8)
        assert result[2]['duplicates']==first and result[2]['imported']==50-first
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

def test_read_during_writer_uncommitted_snapshot(tmp_path):
    import sqlite3
    from desktop import read_import_snapshot
    p=tmp_path/'t.txt'; p.write_text(walk(1),encoding='utf-8')
    path=tmp_path/'main.sqlite'
    with closing(store.connect(path)) as c:
        store.import_paths(c,[p])
        c.execute('BEGIN IMMEDIATE')
        c.execute("UPDATE hands SET net=9999")
        s=read_import_snapshot({'path':path,'name':'Main'},'report',{})
        assert s['summary']['chips']!=9999
        c.rollback()
        with closing(sqlite3.connect(path)) as con:
            assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

def test_crash_inside_batch_retains_only_durable_prefix(tmp_path):
    import subprocess,sys
    p=tmp_path/'hands.txt'
    p.write_text('\n'.join(walk(n) for n in range(1,21)),encoding='utf-8')
    db=tmp_path/'crash.sqlite'
    child=r"""
import os,sys,store
c=store.connect(sys.argv[1])
def stop(sql):
    if sql.startswith("INSERT INTO players") and "'BR10'" in sql:os._exit(37)
c.set_trace_callback(stop)
store.import_paths(c,[sys.argv[2]],batch_size=8)
"""
    assert subprocess.run([sys.executable,'-c',child,str(db),str(p)]).returncode==37
    with closing(store.connect(db)) as c:
        assert c.execute('SELECT count(*) FROM hands').fetchone()[0]==8
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert c.execute('PRAGMA foreign_key_check').fetchone() is None
        r=store.import_paths(c,[p],detailed=True,batch_size=8)
        assert r[2]['duplicates']==8 and r[2]['imported']==12

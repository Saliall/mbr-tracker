"""Only temporary databases. Faults never target real user files."""
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
import zipfile

import pytest

import database_manager as dm
import store
from tests.fixtures import walk


def check(c, count):
    assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert c.execute("PRAGMA foreign_key_check").fetchall() == []
    assert c.execute("SELECT COUNT(*) FROM hands").fetchone()[0] == count


def test_bad_zip_member_does_not_skip_later_hands(tmp_path):
    p=tmp_path/"mixed.zip"
    with zipfile.ZipFile(p,"w") as archive:
        archive.writestr("first.txt",walk(1))
        archive.writestr("bad.txt",b"\x80")
        archive.writestr("valid-after-error.txt",walk(2))
    with closing(store.connect(tmp_path/"data.sqlite3")) as c:
        counts,errors=store.import_paths(c,[p])
        assert counts=={"rush":2,"errors":1}
        assert "bad.txt" in errors[0]
        check(c,2)


def test_unknown_format_and_truncated_hand_reported(tmp_path):
    import core
    p=tmp_path/"mixed.txt"
    p.write_text("Poker Hand #OTHER: unsupported")
    a=tmp_path/"partial.txt"
    a.write_text(walk(1).partition("*** SUMMARY ***")[0])
    with closing(store.connect(tmp_path/"data.sqlite3")) as c:
        counts,errors=store.import_paths(c,[p,a])
        assert counts["errors"]==2
        assert any("no compatible" in s.lower() for s in errors)
        assert any("incomplete" in s.lower() for s in errors)
        check(c,0)
    assert list(core.hands(walk(1)))


def test_enospc_surfaces_as_batch_stop(tmp_path, monkeypatch):
    p=tmp_path/"batch.txt"
    p.write_text(walk(1)+"\n"+walk(2)+"\n"+walk(3))
    keep=store.save_analysis
    called=[]
    def inject(c, hand):
        called.append(hand.id)
        if hand.id=="BR2":
            e=sqlite3.OperationalError("simulated storage full")
            e.sqlite_errorcode=sqlite3.SQLITE_FULL
            raise e
        keep(c,hand)
    monkeypatch.setattr(store,"save_analysis",inject)
    with closing(store.connect(tmp_path/"data.sqlite3")) as c:
        counts,errors=store.import_paths(c,[p])
        assert counts=={"rush":1,"errors":1,"stopped":1}
        assert called==["BR1","BR2"] and "storage full" in errors[0]
        check(c,1)


def test_process_exit_mid_hand_preserves_committed_prefix(tmp_path):
    p=tmp_path/"batch.txt"
    p.write_text(walk(1)+"\n"+walk(2)+"\n"+walk(3))
    db=tmp_path/"data.sqlite3"
    code="""
import os,sys,store
c=store.connect(sys.argv[1])
save=store.save_analysis
def inject(c,h):
    save(c,h)
    if h.id=='BR2':
        os._exit(79)
store.save_analysis=inject
store.import_paths(c,[sys.argv[2]])
"""
    result=subprocess.run([sys.executable,"-c",code,str(db),str(p)],check=False,cwd=Path(__file__).resolve().parents[1],timeout=30)
    assert result.returncode==79
    with closing(store.connect(db)) as c:
        check(c,1)
        assert store.import_paths(c,[p])==({"duplicates":1,"rush":2},[])
        check(c,3)


def test_catalogue_abort_after_managed_remove_retains_data(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    p=tmp_path/"archive.txt"
    p.write_text(walk(1))
    with dm.session() as m:
        key=m.create("Study")
        path=Path(m.get(key)["path"])
        with closing(m.connect(key)) as c:
            store.import_paths(c,[p])
    with pytest.raises(RuntimeError,match="forced abort"):
        with dm.session() as m:
            m.remove(key,"Study")
            raise RuntimeError("forced abort")
    assert path.exists()
    with dm.session() as m, closing(m.connect(key)) as c:
        check(c,1)


def test_process_exit_after_unlink_retains_recoverable_archive(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    p=tmp_path/"recovery.txt"
    p.write_text(walk(20))
    with dm.session() as m:
        key=m.create("Kept")
        path=Path(m.get(key)["path"])
        with closing(m.connect(key)) as c:
            store.import_paths(c,[p])
    code="""
import sys,os,database_manager as dm
with dm.session() as m:
    m.remove(int(sys.argv[1]),"Kept")
    os._exit(79)
"""
    result=subprocess.run([sys.executable,"-c",code,str(key)],check=False,cwd=Path(__file__).resolve().parents[1],timeout=30)
    assert result.returncode==79
    with dm.session() as m:
        row=next(x for x in m.listing() if x["id"]==key)
        assert not path.exists() and "safety copy" in row["error"]
        safety=dm.retained_path(path)
        with closing(sqlite3.connect(dm.uri(safety),uri=True)) as c:
            check(c,1)
        assert dm.verify(safety)==store.ANALYSIS_VERSION

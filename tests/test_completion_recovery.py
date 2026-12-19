"""Portable recovery scenarios: only temporary, synthesized archives."""
from contextlib import closing
from pathlib import Path
import os
import sqlite3
import subprocess
import sys

import pytest

import database_manager as dm
import store
from tests.fixtures import walk

ROOT = Path(__file__).resolve().parents[1]


def child(program, *args):
    return subprocess.run([sys.executable, "-c", program, *map(str, args)],
                          cwd=ROOT, timeout=30, capture_output=True)


@pytest.fixture
def retained(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    source = tmp_path / "synthetic.txt"
    source.write_text(walk(62), encoding="utf-8")
    key = dm.command({"action": "create", "name": "Original"})
    with dm.session() as m, closing(m.connect(key)) as c:
        assert store.import_paths(c, [source])[0] == {"rush": 1}
        path = Path(m.get(key)["path"])
    result = child("""
import sys, os, database_manager as dm
with dm.session() as manager:
    manager.remove(int(sys.argv[1]), "Original")
    os._exit(79)
""", key)
    assert result.returncode == 79, result.stderr
    return key, path, dm.retained_path(path)


def test_recover_crash_copy_leaves_original_and_active_database_untouched(retained):
    key, path, safety = retained
    before = safety.read_bytes()
    entries = dm.command({"action": "recovery_list"})
    assert entries == [{"token": safety.name, "name": "Original", "catalogued": True}]
    new = dm.command({"action": "recover_copy", "token": safety.name, "name": "Restored"})
    with dm.session() as m, closing(m.connect(new)) as c:
        assert new != key and m.get()["id"] == 1
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert c.execute("SELECT id FROM hands").fetchall()[0][0] == "BR62"
        assert not Path(m.get(new)["path"]).samefile(safety)
    assert not path.exists()
    assert safety.read_bytes() == before


def test_recovery_rejects_bad_token_collision_and_corruption(retained):
    _, _, safety = retained
    for bad in ("../"+safety.name, str(safety)):
        with pytest.raises(ValueError, match="copy"):
            dm.command({"action": "recover_copy", "token": bad, "name": "New"})
    with pytest.raises(sqlite3.IntegrityError):
        dm.command({"action": "recover_copy", "token": safety.name, "name": "Main"})
    with safety.open("wb") as file:
        file.write(b"injected invalid SQLite")
    with pytest.raises(sqlite3.DatabaseError):
        dm.command({"action": "recover_copy", "token": safety.name, "name": "New"})
    assert safety.read_bytes() == b"injected invalid SQLite"
    assert {row["name"] for row in dm.command({"action": "list"})} == {"Main", "Original"}


def test_child_exit_during_restore_can_retry(retained):
    _, _, safety = retained
    result = child("""
import sys, os, database_manager as dm
original = dm.snapshot
def leave_after_publish(source, target):
    original(source, target)
    os._exit(83)
dm.snapshot = leave_after_publish
dm.command({"action": "recover_copy", "token": sys.argv[1], "name": "Retry"})
""", safety.name)
    assert result.returncode == 83, result.stderr
    assert "Retry" not in {row["name"] for row in dm.command({"action": "list"})}
    assert dm.verify(safety) == store.ANALYSIS_VERSION
    assert dm.command({"action": "recover_copy", "token": safety.name, "name": "Retry"}) > 1


def test_second_process_respects_instance_lock(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    program = """
import database_manager as dm
with dm.instance_lock() as connection:
    print("owned")
"""
    with closing(dm.instance_lock()):
        process = child(program)
        assert process.returncode != 0 and b"Close the other" in process.stderr
    process = child(program)
    assert process.returncode == 0 and b"owned" in process.stdout


@pytest.mark.skipif(os.name == "nt", reason="Requires POSIX symbolic link without elevation")
def test_recovery_does_not_follow_symlink(retained, tmp_path):
    _, _, safety = retained
    unrelated = tmp_path / "unrelated.sqlite3"
    safety.rename(unrelated)
    safety.symlink_to(unrelated)
    assert dm.command({"action":"recovery_list"}) == []
    with pytest.raises(ValueError, match="copy"):
        dm.command({"action":"recover_copy","token":safety.name,"name":"New"})


def test_real_sqlite_page_limit_keeps_committed_hands(tmp_path):
    seed=tmp_path/"saved.txt"
    seed.write_text(walk(1),encoding="utf-8")
    bulk=tmp_path/"more.txt"
    bulk.write_text("\n".join(walk(i) for i in range(2,240)),encoding="utf-8")
    with closing(store.connect(tmp_path/"limited.sqlite3")) as conn:
        assert store.import_paths(conn,[seed])==({"rush":1},[])
        pages=conn.execute("PRAGMA page_count").fetchone()[0]
        conn.execute(f"PRAGMA max_page_count={pages}")
        counts,errors=store.import_paths(conn,[bulk])
        assert counts.get("stopped")==1
        assert any("database or disk is full" in err for err in errors)
        assert conn.execute("SELECT id FROM hands WHERE id='BR1'").fetchone()[0]=="BR1"
        assert conn.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall()==[]

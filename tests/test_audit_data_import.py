"""One-click importer, line endings and ordered write/read boundaries."""
from contextlib import closing
import sqlite3

from archive_cache import ArchiveCache
from desktop import read_import_snapshot, run
import store
from tests.fixtures import walk


def test_identical_hand_not_rejected_after_windows_newline_translation(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    original = walk(1)
    unix, windows, different = [tmp_path / (x+".txt") for x in ("unix","windows","different")]
    unix.write_bytes(original.encode())
    windows.write_bytes(original.replace("\n","\r\n").encode())
    different.write_bytes(original.replace("[As Ad]","[Ac Ad]").replace("\n","\r\n").encode())
    first = run("import", [windows], audit_import=True)
    assert first[2]["imported"] == 1
    with closing(store.connect(store.db_path())) as c:
        before = tuple(c.execute("SELECT id,raw,digest,net FROM hands").fetchone())
    same = run("import", [unix], audit_import=True)
    assert same[2]["duplicates"] == 1 and same[1] == [] and same[2]["imported"] == 0
    conflict = run("import", [different], audit_import=True)
    assert conflict[2]["reasons"] == {"conflicting_duplicate":1} and conflict[2]["imported"] == 0
    with closing(store.connect(store.db_path())) as c:
        assert tuple(c.execute("SELECT id,raw,digest,net FROM hands").fetchone()) == before


def test_switch_state_during_isolated_writer_and_after_commit(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    f = tmp_path / "hands.txt"
    f.write_text("\n".join(walk(n).replace("5-max","9-max" if n%2 else "5-max") for n in range(1,21)))
    assert not run("import", [f], audit_import=True)[1]
    req = {"stage":"rush","page":True}
    ids = {f"BR{n}" for n in range(2,21,2)}
    context = {"path":store.db_path(),"name":"Main"}
    get = lambda a:{r["id"] for r in a["rows"]}
    with closing(ArchiveCache(limit=4)) as cache, closing(sqlite3.connect(store.db_path())) as writer:
        for i in range(24):
            stage="final" if i%2 else "rush"
            expected={f"BR{n}" for n in range(1 if i%2 else 2,21,2)}
            assert get(run("explore",{**req,"stage":stage},archive_cache=cache)) == expected
        assert cache.hits >= 20
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("DELETE FROM hands WHERE id='BR2'")
        assert get(read_import_snapshot(context,"explore",req)) == ids
        writer.rollback()
        assert get(run("explore",req,archive_cache=cache)) == ids
        # A committed user action imports *new* temporal scope; the cache must turn over.
        f.write_text(walk(100))
        assert not run("import",[f],audit_import=True)[1]
        assert get(run("explore",req,archive_cache=cache)) == ids | {"BR100"}


def test_mixed_import_quarantines_structurally_impossible_new_records(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    p = tmp_path / "synthetic.txt"
    p.write_text("\n".join((walk(1),walk(2).replace("2026/01/01","2026/02/30"),
                          walk(3).replace("Seat 4: UTG","Seat 24: UTG"),
                          walk(4).replace("Seat #1 is the button","Seat #99 is the button"))))
    counts, errors, audit = run("import", [p], audit_import=True)
    assert (counts.get("rush"),audit["hand_errors"],audit["reasons"]) == (1,3,{"invalid_hand":3})
    assert len(errors)==3
    with closing(store.connect(store.db_path())) as c:
        assert [x[0] for x in c.execute("SELECT id FROM hands")] == ["BR1"]

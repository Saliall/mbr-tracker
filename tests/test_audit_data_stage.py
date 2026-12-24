"""Contradictory later evidence must never leave a provisional stage in Rush statistics."""
from contextlib import closing

import pytest

import store
from desktop import run
from tests.fixtures import walk
from tests.test_ux_import import early, changed_table, finished_summary


def input_file(tmp_path, name, text):
    f = tmp_path / (name + ".txt")
    f.write_text(text, encoding="utf-8")
    return str(f)


@pytest.mark.parametrize("later", ["conflicting_place", "later_final"])
def test_split_import_and_joined_import_have_identical_evidence(tmp_path, monkeypatch, later):
    hands = input_file(tmp_path, "hands", early() + "\n" + changed_table())
    evidence = input_file(tmp_path, "finish", finished_summary(place=10))
    extra = input_file(tmp_path, "new", finished_summary(place=8) if later == "conflicting_place" else
                       walk(31).replace("5-max", "9-max").replace("00:00:00", "00:02:00"))
    def imported(root, chunks):
        monkeypatch.setenv("LOCALAPPDATA", str(root))
        for paths in chunks:
            run("import", paths, audit_import=True)
        with closing(store.connect(store.db_path())) as c:
            facts = tuple(c.execute("SELECT stage,net,ev,ev_status,raw,digest FROM hands WHERE id='BR20'").fetchone())
            n = c.execute("SELECT count(*) FROM stats WHERE hand_id='BR20'").fetchone()[0]
        ids = {x["id"] for x in run("explore", {"stage":"rush","page":True})["rows"]}
        return facts, n, ids

    incremental = imported(tmp_path/"split", [[hands, evidence], [extra]])
    together = imported(tmp_path/"together", [[hands, evidence, extra]])
    # Result of a 2-max loss is -714; same raw bytes, but context no longer proves Rush.
    assert together[0][:4] == ("unknown", -714, None, "not analyzed")
    assert together[1:] == (0, {"BR1"})
    assert incremental == together


def test_pre_audit_inferred_ledger_reopens_without_stale_rush(tmp_path):
    p = input_file(tmp_path, "hands", early() + "\n" + changed_table())
    s = input_file(tmp_path, "finish", finished_summary())
    path = tmp_path/"legacy.sqlite"
    with closing(store.connect(path)) as c:
        store.import_paths(c, [p, s])
        raw, digest, net = c.execute("SELECT raw,digest,net FROM hands WHERE id='BR20'").fetchone()
        with c:  # Previous version kept materialized Rush after later conflicting evidence.
            c.execute("UPDATE pokercraft_finishes SET evidence=NULL WHERE tournament='1'")
            c.execute("DROP TABLE IF EXISTS audit_stage_evidence_state")
    with closing(store.connect(path)) as c:
        assert tuple(c.execute("SELECT raw,digest,net,stage,ev FROM hands WHERE id='BR20'").fetchone()) == (raw,digest,net,"unknown",None)
        assert not c.execute("SELECT 1 FROM stats WHERE hand_id='BR20'").fetchone()
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not c.execute("PRAGMA foreign_key_check").fetchone()


def test_joint_migration_failure_does_not_keep_early_changes_or_marker(tmp_path, monkeypatch):
    import sqlite3
    import ev
    p = input_file(tmp_path,"sample",early()+"\n"+changed_table())
    s = input_file(tmp_path,"summary",finished_summary())
    path = tmp_path/"rollback.sqlite"
    with closing(store.connect(path)) as c:
        store.import_paths(c,[p,s])
        with c:
            c.execute("UPDATE pokercraft_finishes SET evidence=NULL WHERE tournament='1'")
            c.execute("DROP TABLE audit_stage_evidence_state")
        before = tuple(c.execute("SELECT stage,net,ev,raw,digest FROM hands WHERE id='BR20'").fetchone())
        stats = c.execute("SELECT count(*) FROM stats WHERE hand_id='BR20'").fetchone()[0]

    # The last component fails after withdrawal of Rush; all earlier ledger writes must roll back.
    def fail(_): raise RuntimeError("controlled migration failure")
    with monkeypatch.context() as m:
        m.setattr(ev,"repair_river_coverage",fail)
        with pytest.raises(RuntimeError,match="controlled migration failure"):
            store.connect(path)
    with closing(sqlite3.connect(path)) as c:
        assert c.execute("SELECT stage,net,ev,raw,digest FROM hands WHERE id='BR20'").fetchone() == before
        assert c.execute("SELECT count(*) FROM stats WHERE hand_id='BR20'").fetchone()[0] == stats
        assert not c.execute("SELECT 1 FROM audit_stage_evidence_state").fetchone()
    with closing(store.connect(path)) as c:
        assert c.execute("SELECT stage FROM hands WHERE id='BR20'").fetchone()[0] == "unknown"
        assert c.execute("SELECT count(*) FROM audit_stage_evidence_state").fetchone()[0] == 1

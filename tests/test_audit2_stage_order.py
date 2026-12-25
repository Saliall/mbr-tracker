"""Chronological proof of a boundary must not depend on lexicographic hand IDs."""
from contextlib import closing
import pytest

from store import connect, import_paths
from tests.fixtures import walk
from tests.test_real_integrity import short_to_final, write
from tests.test_ux_import import early, finished_summary


@pytest.mark.parametrize("side,matching_first", [
    ("before", False), ("before", True), ("after", False), ("after", True),
])
def test_unordered_boundary_witnesses_are_not_proof(tmp_path, side, matching_first):
    # The reference time is shared by two 5-max predecessors (or 9-max
    # successors); only one has continuous chips. Source IDs prove identity,
    # not which event occurred first. Both short hands must stay unknown.
    chain = short_to_final()
    witnesses = chain.split("Poker Hand #")
    idx = 1 if side == "before" else -1
    match = "Poker Hand #" + witnesses[idx].strip()
    wrong = match.replace("Hero (688" if side=="before" else "Hero (714", "Hero (900")
    old = "BR1:" if side=="before" else "BR33:"
    chain=chain.replace(match, match.replace(old,"BR60:" if matching_first else "BR80:"))
    wrong=wrong.replace(old,"BR80:" if matching_first else "BR60:")
    source=write(tmp_path,"archive.txt",chain+"\n"+wrong)
    summary=write(tmp_path,"summary.txt",finished_summary(place=5))
    with closing(connect(":memory:")) as db:
        _,errors=import_paths(db,[source,summary])
        assert errors==[]
        assert [x[0] for x in db.execute("SELECT stage FROM hands WHERE table_size IN(3,4) ORDER BY id")]==["unknown","unknown"]
        assert not db.execute("SELECT 1 FROM stats WHERE hand_id IN ('BR31','BR32')").fetchone()


def test_completed_final_phase_cannot_return_to_inferred_rush(tmp_path):
    # Direct 5/9 headers remain archived as given. Their contradictory order
    # cannot prove a provisional hand: it is not allowed to start a second Rush.
    before = early().replace("00:00:00","00:01:00")
    after = walk(33).replace("Hero (2004","Hero (740").replace("00:00:00","00:03:00")
    # Use a valid HU walk with 4 ante, 10/20: Hero in BB receives +14.
    middle = """Poker Hand #BR32: Tournament #1, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2026/01/01 00:02:00
Table '1' 2-max Seat #1 is the button
Seat 1: Villain (500 in chips)
Seat 2: Hero (714 in chips)
Villain: posts the ante 4
Hero: posts the ante 4
Villain: posts small blind 10
Hero: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Villain: folds
Uncalled bet (10) returned to Hero
Hero collected 28 from pot
*** SUMMARY ***
Total pot 28 | Rake 0"""
    after=after.replace("Hero (740","Hero (728")
    source=write(tmp_path,"archive.txt","\n".join([walk(50).replace("5-max","9-max"),before,middle,after]))
    with closing(connect(":memory:")) as db:
        _,errors=import_paths(db,[source])
        assert errors==[]
        assert db.execute("SELECT stage FROM hands WHERE id='BR32'").fetchone()[0]=="unknown"


def test_migration_withdraws_only_uncertain_stages_and_is_atomic(tmp_path, monkeypatch):
    import sqlite3
    import store
    path = tmp_path / "existing.sqlite"
    chain=short_to_final()
    p=write(tmp_path,"archive.txt",chain)
    s=write(tmp_path,"summary.txt",finished_summary(place=5))
    # Import the old, plausible proof. Introduce a tied predecessor afterwards.
    with closing(connect(path)) as db:
        assert import_paths(db,[p,s])[1]==[]
        assert db.execute("SELECT COUNT(*) FROM hands WHERE stage='rush'").fetchone()[0]==3
        assert import_paths(db,[write(tmp_path,"ambiguous.txt",walk(59))])[1]==[]
        with db:
            # Model pre-fix stage/derived rows as stored on disk, without
            # altering raw hands, money, EV for explicit stages, or source facts.
            db.execute("UPDATE hands SET stage='rush',ev=net,ev_status='actual' WHERE table_size IN(3,4)")
            db.execute("INSERT OR REPLACE INTO stats VALUES('BR31','Hero','PFR',0,1)")
            db.execute('DROP TABLE audit2_stage_order_state')
        query="SELECT id,raw,digest,net FROM hands ORDER BY id"
        immutable=db.execute(query).fetchall()
        before=[tuple(r) for r in immutable]
    old=store._revoke_stale_stage
    def fail(c):
        old(c)
        raise RuntimeError("controlled fail")
    with monkeypatch.context() as m:
        m.setattr(store,'_revoke_stale_stage',fail)
        with pytest.raises(RuntimeError,match="controlled fail"):
            connect(path)
    with closing(sqlite3.connect(path)) as direct:
        assert direct.execute("SELECT stage FROM hands WHERE id='BR31'").fetchone()==('rush',)
        assert not direct.execute("SELECT 1 FROM audit2_stage_order_state").fetchone()
    for _ in range(2):
        with closing(connect(path)) as db:
            assert [tuple(x) for x in db.execute(query)]==before
            assert db.execute("SELECT count(*) FROM hands WHERE stage='unknown' AND ev IS NULL AND ev_status='not analyzed'").fetchone()[0]==2
            assert not db.execute("SELECT 1 FROM stats WHERE hand_id IN ('BR31','BR32')").fetchone()
            assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert not db.execute('PRAGMA foreign_key_check').fetchone()
            assert db.execute("SELECT count(*) FROM audit2_stage_order_state").fetchone()[0]==1


def test_legacy_rebuild_never_assigns_a_ledger_to_an_unproven_stage(tmp_path):
    import store
    from tests.test_real_integrity import short
    with closing(connect(':memory:')) as db:
        source=write(tmp_path,"unknown.txt",short())
        assert import_paths(db,[source])[0]=={"unknown":1}
        before=tuple(db.execute("SELECT id,stage,raw,digest,net FROM hands").fetchone())
        with db:
            db.execute("PRAGMA user_version=6")
        store.rebuild_analysis(db)
        assert tuple(db.execute("SELECT id,stage,raw,digest,net FROM hands").fetchone())==before
        assert list(db.execute("SELECT 1 FROM stats"))==[]


def test_desktop_prepare_cleans_legacy_ghost_stats_without_reimport(tmp_path):
    from desktop import prepare
    from tests.test_real_integrity import short
    with closing(connect(':memory:')) as db:
        assert import_paths(db,[write(tmp_path,'unknown.txt',short())])[0]=={"unknown":1}
        with db:
            db.execute("INSERT INTO stats VALUES('BR31','Hero','PFR',0,1)")
            db.execute("DELETE FROM audit2_stage_order_state")
        prepare(db,lambda _:None)
        assert list(db.execute("SELECT 1 FROM stats"))==[]
        assert tuple(db.execute("SELECT stage,net FROM hands").fetchone())==("unknown",0)
        assert list(db.execute("SELECT 1 FROM audit2_stage_order_state"))


@pytest.mark.parametrize("reason",["place","level"])
def test_finish_witness_requires_consistent_final_field_and_levels(tmp_path,reason):
    chain=short_to_final()
    # Independent negative controls keep the entire good chain except one
    # fact: place beyond the five survivors, or backward level to the Final.
    if reason=="level":
        chain=chain.replace("Level1(10/20(0))","Level7(10/20(0))")
    finish=finished_summary(place=8 if reason=="place" else 5)
    with closing(connect(":memory:")) as db:
        _,errors=import_paths(db,[write(tmp_path,"archive.txt",chain),write(tmp_path,"summary.txt",finish)])
        assert errors==[]
        assert [x[0] for x in db.execute("SELECT stage FROM hands WHERE table_size IN(3,4) ORDER BY id")]==["unknown","unknown"]


def test_newer_final_with_fewer_seats_invalidates_old_finish_witness(tmp_path):
    from tests.test_decision_state import archive
    later=archive({"Hero":740,"V":100},"Hero: folds\nUncalled bet (10) returned to V",20,
                  size=9,winner="V").replace("BR9:","BR90:").replace("Tournament #77,","Tournament #1,").replace(
        "Royale $2.50","Royale $1").replace("00:00:00","00:03:00")
    with closing(connect(":memory:")) as db:
        source=write(tmp_path,"archive.txt",short_to_final())
        summary=write(tmp_path,"summary.txt",finished_summary(place=5))
        assert not import_paths(db,[source,summary])[1]
        assert db.execute("SELECT COUNT(*) FROM hands WHERE stage='rush'").fetchone()[0]==3
        assert not import_paths(db,[write(tmp_path,"later.txt",later)])[1]
        assert [x[0] for x in db.execute("SELECT stage FROM hands WHERE table_size IN(3,4) ORDER BY id")]==["unknown","unknown"]

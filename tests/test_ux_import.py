"""Synthetic analogues, never a copy of the user's export."""
from contextlib import closing

import pytest

import store
import database_manager as db
from explorer import explore
from tests.fixtures import walk


def heads_up(ident=20, finish=""):
    return f"""Poker Hand #BR{ident}: Tournament #1, Mystery Battle Royale $1 Hold'em No Limit - Level4(60/120(24)) - 2026/01/01 00:01:00
Table '1' 2-max Seat #1 is the button
Seat 1: Hero (714 in chips)
Seat 2: V (810 in chips)
Hero: posts the ante 24
V: posts the ante 24
Hero: posts small blind 60
V: posts big blind 120
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Hero: raises 570 to 690 and is all-in
V: calls 570
*** FLOP *** [2s 3d 4c]
*** TURN *** [2s 3d 4c] [9h]
*** RIVER *** [2s 3d 4c 9h] [Th]
*** SHOWDOWN ***
V: shows [9s 9d]
V collected 1428 from pot
*** SUMMARY ***
Total pot 1428 | Rake 0
{finish}
"""


def early():
    return walk().replace("(2004 in chips)", "(688 in chips)",1).replace(
        "Seat 1: BTN (688", "Seat 1: BTN (2004").replace("Seat 3: Hero (2004","Seat 3: Hero (688")


def test_unknown_is_not_a_lost_hand_and_does_not_inflate_rush(tmp_path):
    p=tmp_path/"archive.txt"
    p.write_text(early()+"\n"+heads_up(),encoding="utf-8")
    with closing(store.connect(tmp_path/"tracker.db")) as c:
        counts,errors,audit=store.import_paths(c,[p],detailed=True)
        assert not errors and counts=={"rush":1,"unknown":1}
        assert audit=={"found":2,"imported":2,"duplicates":0,"rush":1,"final":0,"unknown":1,
                       "hand_errors":0,"source_errors":0,"stopped":False,
                       "reasons":{"stage_unproven":1}}
        assert c.execute("SELECT net FROM hands WHERE id='BR20'").fetchone()[0]==-714
        assert store.report(c)[0]["n"]==1


def test_pre_final_terminal_evidence_recovers_net_ev_and_stats(tmp_path):
    p=tmp_path/"archive.txt"
    p.write_text(early()+"\n"+heads_up(finish="Hero finished the tournament in 10th place"),encoding="utf-8")
    with closing(store.connect(tmp_path/"tracker.db")) as c:
        counts,errors,audit=store.import_paths(c,[p],detailed=True)
        assert counts=={"rush":2} and not errors
        assert audit["rush"]==2
        summary=store.report(c)[0]
        assert summary["n"]==2 and summary["chips"]==-688
        assert summary["bb100"]==pytest.approx(-232.5)
        assert summary["ev"]!=-688
        assert explore(c,{"stage":"rush","breakdown":True})["summary"]["chips"]==-688
        assert tuple(c.execute("SELECT hits,opps FROM stats WHERE hand_id='BR20' AND name='Hero' AND stat='PFR'").fetchone())==(1,1)
        assert not c.execute("SELECT 1 FROM final_context WHERE hand_id='BR20'").fetchone()
        assert c.execute("SELECT COUNT(*) FROM hands WHERE stage='final'").fetchone()[0]==0
        assert store.import_paths(c,[p])[0]=={"duplicates":2}


def test_mixed_unsupported_hand_has_its_own_error(tmp_path):
    p=tmp_path/"archive.txt"
    p.write_text(walk()+"\nPoker Hand #Other123: unsupported\n",encoding="utf-8")
    with closing(store.connect(tmp_path/"tracker.db")) as c:
        counts,errors,audit=store.import_paths(c,[p],detailed=True)
        assert counts=={"rush":1,"errors":1}
        assert audit["found"]==2 and audit["hand_errors"]==1
        assert audit["reasons"]=={"unsupported_header":1}


def test_legacy_reclassification_creates_detached_copy(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    p=tmp_path/"archive.txt"
    p.write_text(early()+"\n"+heads_up(finish="Hero finished the tournament in 10th place"),encoding="utf-8")
    db.command({"action":"list"})
    with db.session() as m, closing(m.connect()) as c:
        store.import_paths(c,[p])
        with c:
            c.execute("UPDATE hands SET stage='unknown',ev=NULL,ev_status='not analyzed' WHERE id='BR20'")
            c.execute("DELETE FROM stats WHERE hand_id='BR20'")
        old=tuple(c.execute("SELECT raw,digest,net FROM hands WHERE id='BR20'").fetchone())
    with pytest.raises(ValueError,match="confirmation"):
        db.command({"action":"classify_copy","key":1,"name":"Verified","confirm":False})
    result=db.command({"action":"classify_copy","key":1,"name":"Verified","confirm":True})
    assert result["count"]==1
    with db.session() as m, closing(m.connect()) as orig, closing(m.connect(result["key"])) as new:
        assert m.get()["id"]==1
        assert orig.execute("SELECT stage FROM hands WHERE id='BR20'").fetchone()[0]=="unknown"
        assert new.execute("SELECT stage FROM hands WHERE id='BR20'").fetchone()[0]=="rush"
        assert tuple(new.execute("SELECT raw,digest,net FROM hands WHERE id='BR20'").fetchone())==old
        assert new.execute("PRAGMA integrity_check").fetchone()[0]=="ok"


def test_reverse_archive_order_classifies_new_only(tmp_path):
    p=tmp_path/"reversed.txt"
    p.write_text(heads_up(finish="Hero finished the tournament in 10th place")+"\n"+early(),encoding="utf-8")
    with closing(store.connect(tmp_path/"tracker.db")) as c:
        assert store.import_paths(c,[p])[0]=={"rush":2}


def test_final_evidence_refuses_conflicting_rush_tail(tmp_path):
    p=tmp_path/"conflict.txt"
    final=walk(21).replace("5-max","9-max").replace("00:00:00","00:02:00")
    p.write_text(early()+"\n"+heads_up(finish="Hero finished the tournament in 10th place")+"\n"+final,encoding="utf-8")
    with closing(store.connect(tmp_path/"tracker.db")) as c:
        assert store.import_paths(c,[p])[0]=={"rush":1,"unknown":1,"final":1}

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


def finished_summary(place=10, buyin="1", start="2026/01/01 00:00:00", players=18):
    suffix={9:"th",10:"th",11:"th"}.get(place,"th")
    return (f"Tournament #1, Mystery Battle Royale ${buyin}, Hold'em No Limit\n"
            f"Buy-in: $0.5+$0.08+$0.42\n{players} Players\nTotal Prize Pool: $15\n"
            f"Tournament started {start}\n{place}{suffix} : Hero, $0\n"
            f"You finished the tournament in {place}{suffix} place.\nYou received a total of $0.\n")


def changed_table():
    return heads_up().replace("Table '1'","Table 'New'").replace("Level4","Level6")


def test_tournament_summary_recovers_terminal_rush_after_table_change(tmp_path):
    p=tmp_path/"archive.txt"
    s=tmp_path/"summary.txt"
    p.write_text(early()+"\n"+changed_table(),encoding="utf-8")
    s.write_text(finished_summary(),encoding="utf-8-sig")
    with closing(store.connect(tmp_path/"tracker.db")) as c:
        counts,errors,audit=store.import_paths(c,[p,s],detailed=True)
        assert not errors and counts=={"rush":2}
        assert audit["tournament_summaries"]==1 and audit["found"]==2
        assert audit["reasons"]=={"rush_verified_by_tournament_summary":1}
        assert tuple(c.execute("SELECT stage,net FROM hands WHERE id='BR20'").fetchone())==("rush",-714)
        assert store.import_paths(c,[s,p])[0]=={"duplicates":2}


@pytest.mark.parametrize("unproven",[
    finished_summary(place=9),finished_summary(buyin="3"),finished_summary(players=17),
    finished_summary(start="2026/01/02 00:00:00"),
])
def test_unproven_tournament_summary_does_not_infer_stage(tmp_path,unproven):
    p=tmp_path/"archive.txt"
    s=tmp_path/"summary.txt"
    p.write_text(early()+"\n"+changed_table(),encoding="utf-8")
    s.write_text(unproven,encoding="utf-8")
    with closing(store.connect(tmp_path/"tracker.db")) as c:
        store.import_paths(c,[s,p],detailed=True)
        assert tuple(c.execute("SELECT stage,net FROM hands WHERE id='BR20'").fetchone())==("unknown",-714)


def test_tournament_summary_conflict_and_safe_copy(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    p=tmp_path/"archive.txt"
    s=tmp_path/"summary.txt"
    conflict=tmp_path/"conflict.txt"
    p.write_text(early()+"\n"+changed_table(),encoding="utf-8")
    s.write_text(finished_summary(),encoding="utf-8")
    conflict.write_text(finished_summary(place=11),encoding="utf-8")
    db.command({"action":"list"})
    with db.session() as m, closing(m.connect()) as c:
        counts,errors,audit=store.import_paths(c,[s,p,conflict],detailed=True)
        assert counts=={"rush":1,"unknown":1,"errors":1}
        assert len(errors)==1 and audit["reasons"]["conflicting_tournament_summary"]==1
        repeated,errors,audit=store.import_paths(c,[p,s],detailed=True)
        assert repeated=={"duplicates":2,"errors":1}
        assert len(errors)==1 and audit["reasons"]["conflicting_tournament_summary"]==1
        assert c.execute("SELECT stage FROM hands WHERE id='BR20'").fetchone()[0]=="unknown"
        raw=tuple(c.execute("SELECT raw,digest,net FROM hands WHERE id='BR20'").fetchone())
    result=db.command({"action":"classify_copy","key":1,"name":"Verified","confirm":True,"summaries":[str(s)]})
    assert result["count"]==1
    with db.session() as m, closing(m.connect()) as old, closing(m.connect(result["key"])) as new:
        assert m.get()["id"]==1
        assert old.execute("SELECT stage FROM hands WHERE id='BR20'").fetchone()[0]=="unknown"
        assert new.execute("SELECT stage FROM hands WHERE id='BR20'").fetchone()[0]=="rush"
        assert tuple(new.execute("SELECT raw,digest,net FROM hands WHERE id='BR20'").fetchone())==raw
        assert store.saved_tournament_finish(old,"1")=={"1":None}
        assert store.saved_tournament_finish(new,"1")["1"].place==10
        assert new.execute("PRAGMA integrity_check").fetchone()[0]=="ok"

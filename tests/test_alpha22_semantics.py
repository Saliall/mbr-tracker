from contextlib import closing

import pytest

from core import parse
from explorer import explore
from store import connect, import_paths
from tests.test_alpha8_stats import hu
from tests.test_alpha17_cbet import hand, FLOP, TURN, RIVER


@pytest.mark.parametrize("stage", ["rush", "final"])
def test_closing_call_not_cold(stage):
    h = parse(hu("Other: raises 20 to 40\nHero: calls 20\n"+FLOP+"\nHero: checks\nOther: bets 20\nHero: folds\nUncalled bet (20) returned to Other\nOther collected 80 from pot",80,stage=stage,hero_button=False))
    assert "Cold call" not in h.hero.stats


@pytest.mark.parametrize("size", [5,9])
def test_cold_call_requires_pending_legal_reraiser(size):
    raw=hand(91,"V: raises 20 to 40\nHero: calls 30\nB: folds\n"+FLOP+"\nHero: checks\nV: bets 20\nHero: folds\nUncalled bet (20) returned to V",100,stacks={"V":300,"Hero":300,"B":300},winner="V",size=size)
    assert parse(raw).hero.stats["Cold call"]==(1,1)


@pytest.mark.parametrize("stage", ["rush", "final"])
def test_no_opportunity_after_locked_wager(stage):
    raw=hu("Other: calls 10 and is all-in\nHero: checks\n"+FLOP+"\nHero: checks\n"+TURN+"\n"+RIVER+"\n*** SHOWDOWN ***\nHero collected 40 from pot",40,stage=stage,hero_button=False,other=20)
    p=parse(raw).hero
    assert "VPIP" not in p.stats and "PFR" not in p.stats
    assert "WTSD postflop" not in p.stats
    assert p.stats["WTSD"]==(1,1)


def test_incomplete_board_not_showdown():
    raw=hand(92,"V: raises 20 to 40\nHero: calls 20\n"+FLOP+"\nHero: checks",80,size=5)
    assert "WTSD" not in parse(raw).hero.stats


def test_opener_axis_preserves_cold_fourbet(tmp_path):
    raw=hand(93,"V: raises 20 to 40\nS: raises 40 to 80\nHero: raises 60 to 140\nV: folds\nS: folds\nUncalled bet (60) returned to Hero",200,stacks={"V":300,"S":300,"Hero":300},size=5)
    f=tmp_path/"t.txt";f.write_text(raw)
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[f])[1]
        q=dict(stage="rush",popup_stats=["4bet"],popup_group="opener",popup_scope={"opener":"any"})
        r=explore(c,q)["rows"]
        assert sum(x["stats"].get("4bet",[0,0])[0] for x in r.values())==1


def test_direct_push_context_does_not_use_tablewide_effective_stack(tmp_path):
    a=hand(94,"V: raises 20 to 40\nS: raises 60 to 100 and is all-in\nHero: folds\nV: calls 60\n"+FLOP+"\n"+TURN+"\n"+RIVER,220,stacks={"V":400,"S":100,"Hero":400},winner="V",size=5)
    b=hand(95,"V: folds\nS: raises 80 to 100 and is all-in\nHero: folds\nUncalled bet (80) returned to S",40,stacks={"V":400,"S":100,"Hero":400},winner="S",size=5)
    f=tmp_path/"t.txt";f.write_text(a+"\n"+b)
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[f])[1]
        q=dict(stage="rush",popup_stats=["Fold direct push"],popup_group="push_depth")
        r=explore(c,q)["rows"]
        assert r["under10"]["stats"]["Fold direct push"]==[1,1]
        assert "unknown" not in r
        assert r["under10"]["hands"]==1
        assert [x["id"] for x in explore(c,dict(stage="rush",popup_scope={"push_depth":"under10"},stat="Fold direct push",hits=False,page=True))["rows"]]==["BR95"]


def test_aggressor_axis_targets_threebettor_not_original_opener(tmp_path):
    raw=hand(96,"V: raises 20 to 40\nS: raises 40 to 80\nHero: raises 60 to 140\nV: folds\nS: folds\nUncalled bet (60) returned to Hero",200,stacks={"V":300,"S":300,"Hero":300},size=5)
    f=tmp_path/"t.txt";f.write_text(raw)
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[f])[1]
        q=dict(stage="rush",popup_stats=["4bet"],popup_group="aggressor")
        rows=explore(c,q)["rows"]
        assert rows["SB"]["stats"]["4bet"]==rows["total"]["stats"]["4bet"]==[1,1]
        assert explore(c,dict(stage="rush",popup_scope={"aggressor":"SB","context_stat":"4bet"},stat="4bet",page=True))["count"]==1


def test_v6_migration_deletes_stale_ledger_without_equity(tmp_path,monkeypatch):
    from store import rebuild_analysis
    import store
    raw=hu("Other: raises 20 to 40\nHero: calls 20\n"+FLOP+"\nHero: checks\nOther: bets 20\nHero: folds\nUncalled bet (20) returned to Other\nOther collected 80 from pot",80,stage="rush",hero_button=False)
    f=tmp_path/"t.txt";f.write_text(raw)
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[f])[1]
        with c:
            c.execute("INSERT OR REPLACE INTO stats VALUES('BR830','Hero','Cold call',1,1)")
            c.execute("PRAGMA user_version=6")
        baseline=[tuple(r) for r in c.execute("SELECT * FROM hands")]
        def forbidden(*args):raise AssertionError("Equity must not run")
        monkeypatch.setattr(store,"adjusted",forbidden)
        rebuild_analysis(c)
        assert not c.execute("SELECT * FROM stats WHERE stat='Cold call' AND name='Hero'").fetchall()
        assert baseline==[tuple(r) for r in c.execute("SELECT * FROM hands")]
        assert c.execute("PRAGMA user_version").fetchone()[0]==7
        assert c.execute("PRAGMA integrity_check").fetchone()[0]=="ok"


def test_mid_hand_multiway_to_hu_context(tmp_path):
    # Three in the main pot, S shoves on flop; Hero and B trade on turn.
    a=hand(97,"Hero: raises 20 to 40\nS: calls 30\nB: calls 20\n"+FLOP+"\nS: bets 20 and is all-in\nB: calls 20\nHero: calls 20\n"+TURN+"\nB: checks\nHero: bets 20\nB: folds\nUncalled bet (20) returned to Hero\n"+RIVER,180,stacks={"Hero":300,"S":60,"B":300},size=5)
    f=tmp_path/"t.txt";f.write_text(a)
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[f])[1]
        assert explore(c,dict(stage="rush",page=True,research={"relative":"ip","post_street":"turn"}))["count"]==1
        assert explore(c,dict(stage="rush",page=True,research={"tree":{"v":1,"kind":"ip","street":2}}))["count"]==1
        assert explore(c,dict(stage="rush",page=True,research={"tree":{"v":1,"kind":"participants","street":2,"min":3,"max":3}}))["count"]==1


def test_v6_file_rollback_snapshot(tmp_path):
    import sqlite3
    from store import rebuild_analysis
    f=tmp_path/"t.txt";f.write_text(hu("Hero: raises 80 to 100 and is all-in\nOther: folds\nUncalled bet (80) returned to Hero\nHero collected 40 from pot",40))
    db=tmp_path/"tracker.sqlite"
    with closing(connect(db)) as c:
        assert not import_paths(c,[f])[1]
        with c:c.execute("PRAGMA user_version=6")
        rebuild_analysis(c)
        assert c.execute("PRAGMA user_version").fetchone()[0]==7
        copies=list(tmp_path.glob("tracker.sqlite.pre-alpha22-v6-*.sqlite3"))
        assert len(copies)==1
        with closing(sqlite3.connect(copies[0])) as old:
            assert old.execute("PRAGMA user_version").fetchone()[0]==6
            assert old.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
            assert old.execute("SELECT id,raw,ev FROM hands").fetchall()==[tuple(r) for r in c.execute("SELECT id,raw,ev FROM hands")]


@pytest.mark.parametrize("size",[5,9])
def test_technical_free_fold_matches_dynamic_cbet(size,tmp_path):
    raw=hand(98,"Hero: raises 20 to 40\nV: calls 20\n"+FLOP+"\nV: checks\nHero: folds",80,stacks={"Hero":300,"V":300},winner="V",size=size)
    f=tmp_path/"t.txt";f.write_text(raw)
    stage="rush" if size==5 else "final"
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[f])[1]
        assert parse(raw).hero.stats["Flop cbet"]==(0,1)
        report=explore(c,dict(stage=stage,cbet_analysis=dict(mode="hero",street=1)))["rows"]["total"]
        assert (report["bets"],report["opportunities"])==(0,1)


@pytest.mark.parametrize("size",[5,9])
def test_blind_allin_cannot_supply_cold_call_opportunity(size):
    raw=hand(99,"V: raises 20 to 40\nHero: calls 30\n"+FLOP+"\nHero: checks\nV: bets 20\nHero: folds\nUncalled bet (20) returned to V\n"+TURN+"\n"+RIVER+"\n*** SHOWDOWN ***",100,stacks={"V":300,"Hero":300,"B":20},winner="V",size=size)
    assert "Cold call" not in parse(raw).hero.stats


def test_action_share_excludes_technical_check(tmp_path):
    from night_stats import activity
    raw=hu("Other: calls 10 and is all-in\nHero: checks\n"+FLOP+"\nHero: checks\n"+TURN+"\n"+RIVER+"\n*** SHOWDOWN ***\nHero collected 40 from pot",40,stage="rush",hero_button=False,other=20)
    f=tmp_path/"t.txt";f.write_text(raw)
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[f])[1]
        assert activity(c,{"stage":"rush"})["Flop"]["actions"]==0


@pytest.mark.parametrize("size",[5,9])
def test_fast_fold_at_normal_acting_position(size):
    roster={"Hero":300,"S":300,"B":300,"U":300,"C":300}
    first=hand(101,"U: folds\nC: folds\nHero: folds\nS: folds\nUncalled bet (10) returned to B",20,stacks=roster,winner="B",size=size)
    open_=hand(102,"U: folds\nC: raises 20 to 40\nHero: folds\nS: folds\nB: folds\nUncalled bet (20) returned to C",50,stacks=roster,winner="C",size=size)
    three=hand(103,"U: raises 20 to 40\nC: raises 40 to 80\nHero: folds\nS: folds\nB: folds\nU: folds\nUncalled bet (40) returned to C",110,stacks=roster,winner="C",size=size)
    assert parse(first).hero.stats["RFI"]==(0,1)
    assert parse(open_).hero.stats["3bet"]==parse(open_).hero.stats["Cold call"]==(0,1)
    assert parse(three).hero.stats["4bet"]==(0,1)


def test_side_wager_after_short_shove_creates_hu_context():
    import json
    from postflop_context import contexts
    # S shoves 20, B raises a new side wager to 60, Hero calls.
    # B's raise itself responds to the three-way wager; Hero's response to
    # the new side wager is HU trading between Hero and B.
    roster={"Hero":["BTN",300],"S":["SB",60],"B":["BB",300]}
    raw=json.dumps([[0,"Hero","raises",40],[0,"S","calls",40],[0,"B","calls",40],
                    [1,"S","bets",20],[1,"B","raises",60],[1,"Hero","calls",60]])
    meta=contexts(raw,roster)[1]
    assert meta[1]["players"]=="multi"
    assert meta[2]["players"]=="hu" and meta[2]["relative"]=="ip"


def test_unclassified_result_conserves_net(tmp_path):
    a=hand(1001,"V: raises 20 to 40\nHero: calls 20\n"+FLOP+"\nHero: checks",80,size=5)
    b=hand(1002,"V: raises 20 to 40\nHero: calls 20\n"+FLOP+"\nHero: checks\nV: bets 20\nHero: folds\nUncalled bet (20) returned to V",80,size=5,winner="V")
    c=hand(1003,"V: raises 20 to 40\nHero: calls 20\n"+FLOP+"\nHero: checks\nV: checks\n"+TURN+"\nHero: checks\nV: checks\n"+RIVER+"\nHero: checks\nV: checks\n*** SHOWDOWN ***",80,size=5)
    p=tmp_path/"t.txt";p.write_text("\n".join((a,b,c)))
    with closing(connect(":memory:")) as db:
        assert import_paths(db,[p])==({"rush":3},[])
        g=explore(db,dict(stage="rush",graph_only=True,breakdown=True))
        t=explore(db,dict(stage="rush",popup_results=True,popup_group="total"))["rows"]["total"]
        assert g["breakdown"]["counts"]==dict(showdown=1,non_showdown=1,unknown=1)
        assert sum(g["breakdown"][x][-1] for x in ("showdown","non_showdown","unknown"))==g["graph"][-1][1]==2
        assert t["net"]==sum(t[x] for x in ("showdown","non_showdown","unknown"))==40

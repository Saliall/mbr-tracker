"""Small end-to-end witnesses with expected amounts, membership and sorting fixed by hand."""
from contextlib import closing
from fractions import Fraction

import pytest

from audit2.qa.blockers import witness
from explorer import explore
from store import connect,import_paths
from tests.fixtures import walk
from tests.test_financial import summary


def test_tied_pages_exact_order_and_membership(tmp_path):
    ids=[f"BR{i}" for i in range(1,105)]
    p=tmp_path/"generated.txt"
    p.write_text("\n".join(walk(i) for i in range(104,0,-1)), encoding="utf-8")
    with closing(connect(":memory:")) as c:
        assert import_paths(c,[p])==({"rush":104},[])
        for key in ["played","net"]:
            got=[]
            for offset in (0,100):
                r=explore(c,dict(stage="rush",page=True,sort=key,descending=True,offset=offset))
                assert r["count"]==104
                got.extend(v["id"] for v in r["rows"])
            assert got==sorted(ids)
            assert len(set(got))==104


def test_closed_session_with_unknown_money_not_zero_or_hourly(tmp_path):
    sources=[]
    for i,cash in enumerate(("$1",None),1):
        for kind,s in enumerate((walk(i).replace("Tournament #1,",f"Tournament #{i},")
            .replace("00:00:00",f"00:{i*5:02}:00"),summary(i,payout=cash,date=f"2026/01/01 00:0{i}:00"))):
            p=tmp_path/f"{i}_{kind}.txt";p.write_text(s,encoding="utf-8");sources.append(p)
    for order in (sources,list(reversed(sources))):
        with closing(connect(":memory:")) as c:
            assert not import_paths(c,order)[1]
            r=explore(c,dict(session_id="1",session_detail=True))
            assert r["session"]["duration"]==540
            assert (r["finance"]["known"],r["finance"]["total"]["count"],r["finance"]["total"]["profit"])==(2,1,0)
            assert r["profit_hour"] is None


def test_folded_blocker_is_not_a_condition_of_the_declared_marginal(tmp_path):
    from ev import adjusted
    from core import parse
    # Hero AA beats KK except on two remaining kings; two pair on board never counterfeits AA here.
    expected_marginal=Fraction(200*42,44)-100
    expected_if_conditioned=Fraction(200*42,43)-100
    assert expected_marginal!=expected_if_conditioned
    for blocker in (None,"Kh"):
        p=tmp_path/"raw.txt";p.write_text(witness(blocker),encoding="utf-8")
        with closing(connect(":memory:")) as c:
            assert import_paths(c,[p])==({"final":1},[])
            value,status=c.execute("SELECT ev,ev_status FROM hands").fetchone()
            assert (value,status)==(pytest.approx(float(expected_marginal)),"adjusted")
            assert adjusted(parse(witness(blocker)))[0]==pytest.approx(float(expected_marginal))


@pytest.mark.parametrize("leading",["", " ", "\t"])
def test_summary_rank_floor_quarantines_even_old_value_on_reimport(tmp_path,leading):
    # The source itself records a $4 placement prize; total inclusive payout cannot be $1.
    raw=summary(27,payout="$1").replace("10th","1st").replace("1st : Hero, $0",leading+"1st : Hero, $4")
    p=tmp_path/"report.txt";p.write_text(raw,encoding="utf-8")
    with closing(connect(":memory:")) as c:
        # Seed old calculation: money row only, no raw source preserved by earlier accepted import.
        c.execute("INSERT INTO tournament_finance VALUES('27',100,100,0)")
        c.commit()
        for _ in range(2):
            assert not import_paths(c,[p])[1]
            r=explore(c,{"financial":True})
            assert r["known"]==1 and r["total"]["count"]==0 and r["total"]["profit"] is None
            assert c.execute("SELECT conflict FROM tournament_finance WHERE tournament='27'").fetchone()[0]==1
            assert c.execute("SELECT count(*) FROM summary_diagnostics").fetchone()[0]==1


def test_indented_rank_floor_valid_zero_and_bounty(tmp_path):
    for ident,rank,received in ((1,"0","0"),(2,"4","4"),(3,"4","5.25")):
        raw=summary(ident,payout="$"+received).replace("10th","1st").replace("1st : Hero, $0"," 1st : Hero, $"+rank)
        (tmp_path/f"{ident}.txt").write_text(raw,encoding="utf-8")
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,list(tmp_path.glob("*.txt")))[1]
        r=explore(c,{"financial":True})
        assert (r["known"],r["total"]["count"],r["total"]["payout"])==(3,3,925)


def sparse(case):
    a=summary(27,payout=None).replace("10th","1st").replace("1st : Hero, $0","1st : Hero, $4")
    b=summary(27,payout="$1").replace("10th","1st").replace("1st : Hero, $0\n","")
    if case=="wrong_cost":
        a=summary(27,cost="$0.25",payout="$8");b=summary(27,payout=None)
    return a,b


@pytest.mark.parametrize("case",["rank_floor","wrong_cost"])
@pytest.mark.parametrize("separate",[False,True])
@pytest.mark.parametrize("reverse",[False,True])
def test_complementary_sources_cannot_wash_out_conflicts(tmp_path,case,separate,reverse):
    src=[]
    for i,raw in enumerate(sparse(case)):
        p=tmp_path/f"{i}.txt";p.write_text(raw);src.append(p)
    if reverse:src.reverse()
    db=tmp_path/"archive.sqlite"
    for group in ([[x] for x in src] if separate else [src]):
        with closing(connect(db)) as c:
            assert not import_paths(c,group)[1]
    with closing(connect(db)) as c:
        assert not import_paths(c,src[::-1])[1]
        r=explore(c,{"financial":True})
        assert r["known"]==1 and r["total"]["count"]==0 and r["total"]["roi"] is None


@pytest.mark.parametrize("case",["rank_floor","wrong_cost"])
def test_missing_old_guard_recovered_only_from_diagnostics(tmp_path,case):
    import sqlite3
    from database_manager import verify
    raw,_=sparse(case);p=tmp_path/"raw.txt";p.write_text(raw);db=tmp_path/"legacy.sqlite"
    with closing(connect(db)) as c:
        assert not import_paths(c,[p])[1]
        assert c.execute("SELECT COUNT(*) FROM summary_diagnostics").fetchone()[0]==1
        with c:
            c.execute("UPDATE tournament_finance SET cost=100,payout=?,conflict=0",(100 if case=="rank_floor" else 800,))
            c.execute("DROP TABLE audit2_cash_guard_state");c.execute("DROP TABLE tournament_cash_guard")
    verify(db)
    for _ in range(2):
        with closing(connect(db)) as c:
            r=explore(c,{"financial":True})
            assert r["known"]==1 and r["total"]["count"]==0 and r["total"]["roi"] is None
            assert c.execute("SELECT conflict FROM tournament_finance").fetchone()[0]==1
            assert c.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    # Migration took exactly one unmodified SQLite backup before the additive DDL.
    backups=list(tmp_path.glob("legacy.sqlite.pre-*.sqlite3"));assert len(backups)==1
    with closing(sqlite3.connect(backups[0])) as old:
        assert old.execute("SELECT cost,payout,conflict FROM tournament_finance").fetchone()==(100,100 if case=="rank_floor" else 800,0)


@pytest.mark.parametrize("case",["rank_floor","wrong_cost"])
def test_whole_tournament_copy_merges_evidence(tmp_path,monkeypatch,case):
    import database_manager as dbm
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    a,b=sparse(case)
    p=tmp_path/"part1.txt";p.write_text(a)
    q=tmp_path/"part2.txt";q.write_text(b)
    hand=tmp_path/"hand.txt";hand.write_text(walk(27).replace("Tournament #1,","Tournament #27,"))
    with dbm.session() as manager:
        with closing(manager.connect()) as c:
            assert not import_paths(c,[p,hand])[1]
        dest=manager.create("Synthetic")
        with closing(manager.connect(dest)) as c:
            assert not import_paths(c,[q])[1]
        for _ in range(2):
            manager.copy(dest,["BR27"],tournaments=True)
            with closing(manager.connect(dest)) as c:
                r=explore(c,{"financial":True});assert r["known"]==1 and r["total"]["count"]==0
                assert c.execute("SELECT conflict FROM tournament_finance").fetchone()[0]==1
                assert c.execute("PRAGMA integrity_check").fetchone()[0]=="ok"


def test_unrepresentably_large_rank_never_overflows_import(tmp_path):
    p=tmp_path/"rank.txt";p.write_text(summary(27,payout="$1").replace("Hero, $0","Hero, $"+("9"*40)))
    with closing(connect(":memory:")) as c:
        assert not import_paths(c,[p])[1]
        assert explore(c,{"financial":True})["total"]["count"]==0
        assert c.execute("SELECT conflict FROM tournament_finance").fetchone()[0]==1

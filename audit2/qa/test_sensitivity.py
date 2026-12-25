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

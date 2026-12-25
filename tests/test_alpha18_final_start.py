"""Short-handed Final starts must be distinguished from absent roster or prefix evidence."""
from contextlib import closing

import pytest

import store
from explorer import explore
from tests.fixtures import walk
from tests.test_final_tables import history


def archive(size, *, entry=1026, second=False):
    # Hero's Rush BB walk returns 26 net chips: 1000 -> 1026.
    rush=walk(1).replace("(2004 in chips)", "(1000 in chips)")
    rest=18000-entry
    stacks=[rest//(size-1)]*(size-1)
    stacks[-1]+=rest-sum(stacks)
    names=[("Hero",entry)]+[(f"P{i}",s) for i,s in enumerate(stacks,1)]
    raw=history(names,"\n".join(f"{n}: folds" for n,_ in names[:-1]),30,
                winner=names[-1][0],ident=2,button=max(1,size-2)).replace(
                    "2026/01/01 00:00:00", "2026/01/01 00:00:30")
    if second:
        # A later hand is present; rejection of the first must not silently
        # promote it into the entry observation.
        raw+="\n"+history(names,"\n".join(f"{n}: folds" for n,_ in names[:-1]),30,
                winner=names[-1][0],ident=3,button=max(1,size-2)).replace(
                    "2026/01/01 00:00:00", "2026/01/01 00:01:00")
    return rush+"\n"+raw,stacks


def load(c,path,size,**kwargs):
    text,stacks=archive(size,**kwargs)
    path.write_text(text,encoding="utf-8")
    counts,errors=store.import_paths(c,[path])
    assert not errors and counts["rush"]==1 and counts["final"]==(2 if kwargs.get("second") else 1)
    return stacks


def report(c):
    return explore(c,{"transitions":True})


@pytest.mark.parametrize("size",[6,7,8,9])
def test_valid_variable_roster(size,tmp_path):
    with closing(store.connect(":memory:")) as c:
        stacks=load(c,tmp_path/"synthetic.txt",size)
        d=report(c);m=d["metrics"];i=d["items"][0]
        assert (i["status"],i["first"],i["chips"])==("Probable start","BR2",1026)
        assert i["share"]==pytest.approx(100*1026/(1026+sum(stacks)))
        assert i["rank"]==1+sum(s>1026 for s in stacks)
        assert (m["finals"],m["probable"],m["incomplete"],m["carry_n"])==(1,1,0,1)
        assert m["carry"]==m["chips"]==m["median_chips"]==1026
        assert sum(d["bins"])==sum(d["chip_bins"])==1


@pytest.mark.parametrize("defect",["missing_rush","stack_gap","missing_seat","partial_copy","missing_roster","conflicting_level"])
def test_missing_or_conflicting_start_is_not_promoted(defect,tmp_path):
    with closing(store.connect(":memory:")) as c:
        load(c,tmp_path/"synthetic.txt",8,second=True)
        if defect=="missing_rush":
            c.execute("DELETE FROM hands WHERE id='BR1'")
        elif defect=="stack_gap":
            c.execute("UPDATE hands SET net=net-1 WHERE id='BR1'")
        elif defect=="missing_seat":
            c.execute("DELETE FROM players WHERE hand_id='BR2' AND name='P1'")
        elif defect=="partial_copy":
            c.execute("INSERT INTO partial_tournaments VALUES('1')")
        elif defect=="missing_roster":
            # A missing context row plus broken raw cannot prove a short roster.
            c.execute("DELETE FROM final_context WHERE hand_id='BR2'")
            c.execute("UPDATE hands SET raw='missing' WHERE id='BR2'")
        elif defect=="conflicting_level":
            c.execute("UPDATE hands SET level=10 WHERE id='BR1'")
        d=report(c);i=d["items"][0]
        assert i["status"]=="Incomplete" and "chips" not in i and "first" not in i
        assert d["metrics"]["carry_n"]==0 and d["metrics"]["carry"] is None



def test_legacy_short_context_falls_back_to_same_raw_hand(tmp_path):
    with closing(store.connect(":memory:")) as c:
        load(c,tmp_path/"synthetic.txt",7)
        c.execute("DELETE FROM final_context WHERE hand_id='BR2'")
        d=report(c)
        assert d["items"][0]["first"]=="BR2" and d["metrics"]["chips"]==1026
        # The raw hand still records all seven players, so loss of a row
        # cannot pass the fallback.
        c.execute("DELETE FROM players WHERE hand_id='BR2' AND name='P1'")
        assert report(c)["metrics"]["probable"]==0


def test_short_roster_conflict_with_verified_finish(tmp_path):
    from core import TournamentFinish
    from decimal import Decimal
    with closing(store.connect(":memory:")) as c:
        load(c,tmp_path/"synthetic.txt",6)
        store.retain_finishes(c,{"1":TournamentFinish(Decimal("1"),"2026/01/01 00:00:00",18,7)})
        d=report(c)
        assert d["items"][0]["reported_place"]==7 and "place" not in d["items"][0]
        assert d["items"][0]["reason"]=="Final roster conflicts with finish"
        assert d["metrics"]["carry"] is None

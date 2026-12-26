"""Small public synthetic histories with explicitly controlled opportunity mix."""
from contextlib import closing
from datetime import datetime, timedelta

import pytest

from decision_trends import DIRECT, Sample, summarize
from explorer import explore
import store
from tests.test_decision_state import archive


def opening(i, tour, stamp, button, raised, *, size=5, depth=200):
    seats = ["Hero", "S", "B", "U", "C"] if button else ["D", "S", "B", "Hero", "C"]
    before = "U: folds\nC: folds\n" if button else ""
    after = "" if button else "C: folds\nD: folds\n"
    play = before + ("Hero: raises 20 to 40\n" if raised else "Hero: folds\n") + after + "S: folds"
    if raised:
        play += "\nB: folds\nUncalled bet (20) returned to Hero"
    raw = archive(dict.fromkeys(seats, depth), play, 50 if raised else 30,
                  winner="Hero" if raised else "B", size=size,
                  hero="[As Ad]" if i % 2 else "[Qs Qd]")
    return raw.replace("#BR9:", f"#BR{i}:").replace("#77,", f"#{tour},").replace("2026/01/01 00:00:00", stamp)


def composition_fixture(path, *, change=False):
    """20 tournaments of four openings per side. BTN 80%, UTG 20% within each."""
    hands = []
    for tour in range(40):
        for j in range(4):
            i = 4*tour+j
            btn = j < (1 if tour < 20 else 3)
            hit = tour % 5 < (4 if btn else 1)
            if change and tour >= 20 and tour % 5 == (4 if btn else 1):
                hit = True
            stamp = datetime(2026,1,1) + timedelta(minutes=i)
            hands.append(opening(i+1, 100+tour, stamp.strftime("%Y/%m/%d %H:%M:%S"), btn, hit))
    path.write_text("\n".join(hands), encoding="utf-8")


def metric(result, name="RFI"):
    return next(row for row in result["rows"] if row["stat"] == name)


@pytest.mark.parametrize("change", [False, True])
def test_equal_mix_and_independent_leave_one_tournament_out(tmp_path, change):
    path = tmp_path / "mix.txt"
    composition_fixture(path, change=change)
    with closing(store.connect(":memory:")) as c:
        assert store.import_paths(c, [path])[0] == {"rush":160}
        result = explore(c, dict(stage="rush", decision_windows=100))
        a, b = [g["ids"] for g in result["groups"]]
        assert len(a) == len(b) == 20 and not set(a).intersection(b)
        row = metric(result)
        assert row["counts"] == [[28,80], [68 if change else 52,80]]
        assert row["covered"] == [80,80] and row["weight"] == 40
        assert row["matched_tournaments"] == [20,20]
        assert row["mix"]["cell"][0] == "BTN"
        assert row["mix"]["shares"] == [25,75]
        assert row["mix"]["counts"] == [[16,20],[60 if change else 48,60]]
        assert row["adjusted"]["rates"] == pytest.approx([50,70 if change else 50])
        # Brute force from independent SQL sums; each tour changes both position rates.
        def rate(ids, drop):
            selected = [k for k in ids if k!=drop]
            sql = """SELECT AVG(s.hits) FROM stats s JOIN players p USING(hand_id,name)
                     JOIN hands h ON h.id=p.hand_id WHERE s.stat='RFI' AND s.name='Hero'
                     AND h.tournament IN (""" + ",".join("?"*len(selected)) + ") GROUP BY p.position"
            return 50*sum(x[0] for x in c.execute(sql, selected))
        deltas = [rate(b,k)-rate(a,k) for k in a+b]
        assert row["adjusted"]["sensitivity"] == pytest.approx([min(deltas),max(deltas)])
        assert row["adjusted"]["delta"] == pytest.approx(20 if change else 0)
        # Neither the money won nor the EV drives selection, ranking, or sensitivity.
        c.execute("UPDATE hands SET net=-99999, ev=NULL")
        assert explore(c, dict(stage="rush", decision_windows=100)) == result


def test_filters_and_drilldown_partition_the_exact_same_sample(tmp_path):
    path = tmp_path / "mix.txt"
    composition_fixture(path)
    with closing(store.connect(tmp_path/"study.db")) as c:
        store.import_paths(c, [path])
        import performance_indexes
        assert performance_indexes.ensure(c)
        base = dict(stage="rush", min_bb="10", max_bb="20", buyin="2.50", bb_from="20", bb_to="20",
                    research={"holding":["AA"], "table_players":"5"})
        r = explore(c, dict(base, decision_windows=25))
        row = metric(r)
        assert [sum(v) for v in zip(*row["counts"])] == explore(c, base)["stats"]["RFI"]
        for i, group in enumerate(r["groups"]):
            ids = set()
            for item in row["contexts"]:
                assert item["cell"][1:] == ["mid10", 5, "2.5", ""]
                q = dict(base, stat="RFI", page=True, study_group=dict(ids=group["ids"],cell=item["cell"]))
                h,n = item["counts"][i]
                for outcome,count in (("hits",h),("missed",n-h),("opportunities",n)):
                    page = explore(c, dict(q,stat_outcome=outcome,compact_history=True))
                    assert page["count"] == count
                    if outcome != "opportunities":
                        assert not ids.intersection(r["id"] for r in page["rows"])
                        ids.update(r["id"] for r in page["rows"])
            whole = explore(c,dict(base,stat="RFI",page=True,study_group=dict(ids=group["ids"])))
            assert len(ids) == row["counts"][i][1]
            assert ids == {x["id"] for x in whole["rows"]}
        assert not explore(c, dict(base,bb_from="21",bb_to="",decision_windows=25))["rows"]
        assert not explore(c, dict(base,stage="final",decision_windows=25))["rows"]
        filtered = explore(c,dict(base,research={"pre_event":"open"},decision_windows=25))
        assert metric(filtered)["reason"] == "conditional"
        with pytest.raises(ValueError):
            explore(c,dict(base,decision_windows=True))
        with pytest.raises(ValueError):
            explore(c,dict(base,page=True,stat="RFI",study_group={"ids":[]}))


def test_unordered_missing_and_small_samples(tmp_path):
    stamp = "2026/01/01 00:00:00"
    path = tmp_path / "same.txt"
    path.write_text("\n".join(opening(i,i,stamp,True,True) for i in range(1,6)),encoding="utf-8")
    with closing(store.connect(":memory:")) as c:
        store.import_paths(c,[path])
        q = dict(stage="rush",decision_windows=25)
        assert metric(explore(c,q))["reason"] == "tied"
        c.execute("UPDATE hands SET played=NULL WHERE id!='BR1'")
        only = explore(c,q)
        assert [g["ids"] for g in only["groups"]] == [[],["1"]]
        assert metric(only)["adjusted"] is None
        c.execute("UPDATE hands SET played='2026/02/30 00:00:00'")
        assert not explore(c,q)["rows"]


def test_support_and_coverage_prevent_spurious_contrasts():
    def samples(n, per=1):
        a,b = Sample(),Sample()
        for i in range(n):
            a.add(i,0,per)
            b.add(i+n,per,per)
        return a,b

    key = ("BTN","mid10",5,"1","")
    for n, per in ((2,100),(14,3),(15,1)):
        assert summarize("RFI",{key:samples(n,per)})["adjusted"] is None
    enough = {key:samples(15,2)}
    assert summarize("RFI",enough)["adjusted"]["delta"] == 100
    enough[("UTG","mid10",5,"1","")] = (Sample(),samples(31)[1])
    limited = summarize("RFI",enough)
    assert limited["reason"] == "coverage" and limited["adjusted"] is None
    assert limited["mix"] is None


def test_direct_push_uses_shover_stack_and_coverage_not_table_depth(tmp_path):
    play = "D: folds\nS: raises 80 to 100 and is all-in\nHero: folds\nUncalled bet (80) returned to S"
    raw = archive({"D":500,"S":100,"Hero":300}, play, 40, winner="S")
    path = tmp_path/"push.txt"
    path.write_text(raw,encoding="utf-8")
    with closing(store.connect(":memory:")) as c:
        assert store.import_paths(c,[path])[0] == {"final":1}
        report = explore(c,dict(stage="final",decision_windows=100))
        row = metric(report,DIRECT)
        cell = row["contexts"][0]["cell"]
        assert cell == ["BB","under10",3,"2.5",DIRECT+" · Cover"]
        group = dict(ids=["77"],cell=cell)
        query = dict(stage="final",stat=DIRECT,study_group=group,page=True)
        page = explore(c,query)
        assert page["count"] == 1 and page["rows"][0]["effective_bb"] == 15
        cell[4] = DIRECT + " · Covered"
        assert not explore(c,query)["count"]

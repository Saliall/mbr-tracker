from contextlib import closing

import pytest

import store
from explorer import explore
from night_stats import detail
from tests.test_alpha8_stats import DELAY, OPEN_JAM, hu


def fixtures(tmp_path):
    a=tmp_path/"archive.txt"
    a.write_text("\n".join([hu(OPEN_JAM,40,ident=875),hu(DELAY,80,ident=876)]),encoding="utf-8")
    c=store.connect(tmp_path/"data.sqlite")
    assert store.import_paths(c,[a])==({"final":2},[])
    return c


def test_popup_same_denominator_and_local_intersection(tmp_path):
    with closing(fixtures(tmp_path)) as c:
        q=dict(stage="final",research={"holding":["AA"]},popup_scope={"seats":"2","position":"BTN/SB","depth":"under10"})
        report=explore(c,{**q,"popup_stats":["RFI","Open push"],"popup_group":"depth"})
        assert report["rows"]["under10"]["stats"]["Open push"]==[1,2]
        assert report["rows"]["under10"]["hands"]==2
        assert explore(c,{**q,"page":True,"stat":"Open push","hits":True})["count"]==1
        assert explore(c,{**q,"page":True,"stat":"Open push","hits":False})["count"]==2
        assert detail(c,{**q,"stat":"Open push"})["classes"]["AA"]["opportunities"]==2
        assert explore(c,{**q,"min_bb":10,"popup_stats":["RFI"],"popup_group":"depth"})["rows"]=={}


def test_result_buckets_match_graph_and_drilldown(tmp_path):
    with closing(fixtures(tmp_path)) as c:
        q=dict(stage="final")
        result=explore(c,{**q,"popup_results":True,"popup_group":"seats"})
        assert result["rows"]["2"]["net"]==60
        assert result["rows"]["2"]["non_showdown"]==60
        assert result["rows"]["2"]["showdown"] is None
        assert explore(c,{**q,"page":True,"popup_scope":{"result":"non_showdown"}})["count"]==2
        assert explore(c,{**q,"page":True,"popup_scope":{"result":"showdown"}})["count"]==0


def test_exact_blind_open_context_excludes_after_limp_and_checks_sizing(tmp_path):
    from tests.test_decision_state import archive
    names={"V":200,"S":200,"Hero":200}
    direct=archive(names,"V: raises 20 to 40\nS: folds\nHero: folds\nUncalled bet (20) returned to V",50,winner="V",size=5)
    after_call=archive(names,"V: raises 20 to 40\nS: calls 30\nHero: folds\n*** FLOP *** [2s 3d 4c]\nS: checks\nV: bets 20\nS: folds\nUncalled bet (20) returned to V",100,winner="V",size=5).replace("#BR9:", "#BR10:")
    a=tmp_path/"archive.txt"
    a.write_text(direct+"\n"+after_call,encoding="utf-8")
    with closing(store.connect(tmp_path/"data.sqlite")) as c:
        assert store.import_paths(c,[a])==({"rush":2},[])
        q=dict(stage="rush",popup_scope={"opener":"BTN","sizing":"small","direct":True,"position":"BB"})
        report=explore(c,{**q,"popup_stats":["Fold vs open","Call vs open","3bet","Rejam"],"popup_group":"opener"})
        row=report["rows"]["BTN"]
        assert row["hands"]==1 and row["stats"]["Fold vs open"]==[1,1]
        assert row["stats"]["Call vs open"]==[0,1] and row["stats"]["3bet"]==[0,1]
        assert explore(c,{**q,"page":True,"stat":"Fold vs open","hits":True})["count"]==1


@pytest.mark.parametrize("bad",[{"position":["BB"]},{"sizing":"bogus"},{"relative":"ip"},{"seats":10},{"group":"wrong"}])
def test_local_popup_enum_is_validated(tmp_path,bad):
    with closing(fixtures(tmp_path)) as c, pytest.raises(ValueError):
        explore(c,dict(stage="final",popup_scope=bad,page=True))


def test_templates_version_localization_and_stable_families():
    from pathlib import Path
    import json
    templates=json.loads(Path("src/popupTemplates.json").read_text(encoding="utf-8"))
    locale=json.loads(Path("src/catalogue.json").read_text(encoding="utf-8"))
    assert templates["schemaVersion"]==1
    rush,final=(templates["stages"][stage] for stage in ("rush","final"))
    assert len({c["id"] for c in rush})==len({c["id"] for c in final})==14
    assert {c["id"] for c in rush}=={c["id"] for c in final}
    assert rush[0]["id"]=="opening" and final[0]["id"]=="push"
    for template in rush+final:
        assert template["title"] in locale and template["note"] in locale
        assert template["axes"] and template["blocks"]
        for block in template["blocks"]:
            if block["kind"]=="rates":
                assert block["title"] in locale and len(block["stats"])==len(set(block["stats"]))


def test_opening_size_from_small_blind_includes_already_posted_blind(tmp_path):
    with closing(fixtures(tmp_path)) as c:
        # The response is Hero, not the opener named in the fixture; use a new hand.
        raw=hu("Other: raises 30 to 50\nHero: folds\nUncalled bet (30) returned to Other\nOther collected 40 from pot",
               40,hero_button=False,ident=999)
        a=tmp_path/"append.txt"
        a.write_text(raw,encoding="utf-8")
        assert store.import_paths(c,[a])==({"final":1},[])
        for band,expected in (("small",0),("medium",1),("large",0)):
            q={"stage":"final","popup_scope":{"position":"BB","opener":"BTN/SB","sizing":band,"direct":True}}
            assert explore(c,{**q,"page":True,"stat":"Fold vs open","hits":True})["count"]==expected

from contextlib import closing

import pytest

import store
from core import parse
from explorer import explore
from night_stats import detail


def hu(body, pot, *, hero=100, other=100, stage="final", bb=20, ident=830, hero_button=True):
    sb = bb // 2
    table = 9 if stage == "final" else 5
    small, big = ("Hero", "Other") if hero_button else ("Other", "Hero")
    return f"""Poker Hand #BR{ident}: Tournament #1, Mystery Battle Royale $1 Hold'em No Limit - Level1({sb}/{bb}(0)) - 2026/01/01 00:00:00
Table '1' {table}-max Seat #1 is the button
Seat 1: {small} ({hero if hero_button else other} in chips)
Seat 2: {big} ({other if hero_button else hero} in chips)
{small}: posts small blind {sb}
{big}: posts big blind {bb}
*** HOLE CARDS ***
Dealt to Hero [As Ad]
{body.strip()}
*** SUMMARY ***
Total pot {pot} | Rake 0
"""


OPEN_JAM = """Hero: raises 80 to 100 and is all-in
Other: folds
Uncalled bet (80) returned to Hero
Hero collected 40 from pot"""
FACING_SHORT = """Other: raises 5 to 25 and is all-in
Hero: folds
Uncalled bet (5) returned to Other
Other collected 40 from pot"""
DELAY = """Hero: raises 20 to 40
Other: calls 20
*** FLOP *** [2s 3d 4c]
Other: checks
Hero: checks
*** TURN *** [2s 3d 4c] [5h]
Other: checks
Hero: bets 20
Other: folds
Uncalled bet (20) returned to Hero
Hero collected 80 from pot"""


@pytest.mark.parametrize("stage", ["rush", "final"])
def test_open_jam_before_return(stage):
    p = parse(hu(OPEN_JAM,40,stage=stage)).hero
    assert (p.stats["Open push"],p.stats["RFI"]) == ((1,1),(1,1))
    assert "Call direct push" not in p.stats
    assert p.paid==20


@pytest.mark.parametrize("hero,other,given", [(100,25,"Cover"),(25,25,"Equal"),(24,25,"Covered")])
def test_direct_short_shove_facing_is_real_even_without_legal_reraise(hero,other,given):
    p = parse(hu(FACING_SHORT,40,hero=hero,other=other,hero_button=False)).hero
    assert p.stats["Call direct push"]==(0,1)
    assert p.stats["Fold direct push"]==(1,1)
    assert p.stats["Call direct push · "+given]==(0,1)
    assert "3bet" not in p.stats
    assert "Rejam" not in p.stats


@pytest.mark.parametrize("stage", ["rush","final"])
def test_checked_through_flop_is_not_a_flop_cbet_or_barrel(stage):
    h = parse(hu(DELAY,80,stage=stage))
    assert h.hero.stats["Flop cbet"]==(0,1)
    assert h.hero.stats["Missed Flop cbet"]==(1,1)
    assert h.hero.stats["Delayed Turn cbet"]==(1,1)
    assert "Turn cbet" not in h.hero.stats
    assert h.players["Other"].stats["Turn probe"]==(0,1)


def test_open_push_filtered_aggregate_matches_both_lists_and_detail(tmp_path):
    path=tmp_path/"t.txt"
    path.write_text(hu(OPEN_JAM,40,ident=830)+"\n"+hu(DELAY,80,ident=831),encoding="utf-8")
    with closing(store.connect(tmp_path/"data.sqlite")) as c:
        assert not store.import_paths(c,[path])[1]
        q=dict(stage="final",seats="2",profile_depth="under10",research={"holding":["AA"]})
        key="Open push"
        assert explore(c,{**q,"profile_only":True})["stats"][key]==[1,2]
        assert [r["id"] for r in explore(c,{**q,"page":True,"stat":key,"hits":True})["rows"]]==["BR830"]
        assert explore(c,{**q,"page":True,"stat":key,"hits":False})["count"]==2
        assert detail(c,{**q,"stat":key})["classes"]["AA"]==dict(hits=1,opportunities=2,hands=2)
        assert explore(c,{**q,"profile_depth":"mid10","profile_only":True})["n"]==0


def test_alpha7_upgrade_is_atomic_and_does_not_change_raw_or_results(tmp_path):
    path=tmp_path/"t.txt"
    path.write_text(hu(OPEN_JAM,40)+ "\n"+hu(DELAY,80,ident=831),encoding="utf-8")
    db=tmp_path/"test.sqlite"
    with closing(store.connect(db)) as c:
        assert not store.import_paths(c,[path])[1]
        baseline=[tuple(r) for r in c.execute("SELECT id,raw,stage,digest,net,ev,ev_status FROM hands ORDER BY id")]
        with c:
            c.execute("DELETE FROM stats WHERE stat='Open push'")
            c.execute("PRAGMA user_version=5")
            c.execute("UPDATE hands SET net=9999 WHERE id='BR831'")
    with pytest.raises(ValueError,match="BR831"):
        store.connect(db)
    with closing(store.connect(db,migrate=False)) as c:
        assert c.execute("PRAGMA user_version").fetchone()[0]==5
        assert not c.execute("SELECT 1 FROM stats WHERE stat='Open push'").fetchone()
        with c:
            c.execute("UPDATE hands SET net=40 WHERE id='BR831'")
    with closing(store.connect(db)) as c:
        assert [tuple(r) for r in c.execute("SELECT id,raw,stage,digest,net,ev,ev_status FROM hands ORDER BY id")]==baseline
        assert c.execute("SELECT hits FROM stats WHERE stat='Open push' AND name='Hero' AND hand_id='BR830'").fetchone()[0]==1


def test_final_outcome_cohorts_require_verified_summary_and_observed_start():
    from explorer import final_stack_placements
    observed=final_stack_placements([
        {"outcome":"Final","bb":8,"place":2},
        {"outcome":"Final","bb":8},
        {"outcome":"Final","place":1},
        {"outcome":"Final","bb":10,"place":5},
        {"outcome":"Bust"},
    ])
    assert observed["missing_start"]==1
    assert observed["rows"][0]==dict(group=0,starts=2,finishes=1,mean=2,top3=1)
    assert observed["rows"][1]==dict(group=1,starts=1,finishes=1,mean=5,top3=0)
    assert observed["rows"][2]["mean"] is None


def test_rejam_and_4bet_response_are_separate_opportunities():
    rebound = """Other: raises 20 to 40
Hero: raises 40 to 80
Other: raises 60 to 140
Hero: folds
Uncalled bet (60) returned to Other
Other collected 160 from pot"""
    h=parse(hu(rebound,160,hero=400,other=400,hero_button=False))
    assert h.hero.stats["Fold vs 4bet"]==(1,1)
    assert h.hero.stats["Call vs 4bet"]==(0,1)
    assert "Fold vs 4bet" not in h.players["Other"].stats
    assert h.hero.stats["Rejam"]==(0,1)



def test_limp_raise_is_not_an_open_and_cold_call_excludes_a_prior_limper():
    calls = """Hero: calls 10
Other: raises 20 to 40
Hero: calls 20
*** FLOP *** [2s 3d 4c]
Other: bets 20
Hero: folds
Uncalled bet (20) returned to Other
Other collected 80 from pot"""
    h=parse(hu(calls,80))
    assert h.players["Other"].stats["Iso"]==(1,1)
    assert h.hero.stats["Call vs open"]==(1,1)  # preserved legacy category
    assert "Cold call" not in h.hero.stats
    assert "Rejam" not in h.hero.stats


def test_check_call_then_reraise_is_not_the_first_response_check_raise(tmp_path):
    from tests.test_decision_state import archive
    raw=archive({"X":200,"Hero":200,"B":200},"""X: calls 20
Hero: calls 10
B: checks
*** FLOP *** [2s 3d 4c]
Hero: checks
B: checks
X: bets 20
Hero: calls 20
B: raises 20 to 40
X: calls 20
Hero: raises 20 to 60
B: folds
X: folds
Uncalled bet (20) returned to Hero""",180)
    assert parse(raw).hero.stats["Check raise"]==(0,1)
    path=tmp_path/"t.txt"
    path.write_text(raw,encoding="utf-8")
    with closing(store.connect(tmp_path/"data.sqlite")) as c:
        assert not store.import_paths(c,[path])[1]
        assert explore(c,dict(stage="final",page=True,research={"post_street":"flop","post_action":"check_raise"}))["count"]==0
        assert explore(c,dict(stage="final",page=True,stat="Flop check-raise",hits=False))["count"]==1


def test_stat_matrix_accepts_same_card_spacing_as_archived_parser(tmp_path):
    p=tmp_path/"t.txt"
    p.write_text(hu(OPEN_JAM,40).replace("As Ad","As   Ad"),encoding="utf-8")
    with closing(store.connect(tmp_path/"data.sqlite")) as c:
        assert not store.import_paths(c,[p])[1]
        record=detail(c,dict(stage="final",stat="Open push",research={"holding":["AA"]}))
        assert record["known_hands"]==record["seen"]==1

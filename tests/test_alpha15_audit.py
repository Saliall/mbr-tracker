"""Independent filter audit against parser-admitted synthetic hand histories."""
from contextlib import closing
import json

import pytest

from explorer import explore, scope
from store import connect, import_paths
from tests.fixtures import allin, walk
from tests.test_decision_state import archive, FLOP, TURN


def rule_line(street, *pairs, mode="exact", **extra):
    return dict(v=1,kind="line",street=street,mode=mode,
                steps=[dict(who=who,action=act) for who,act in pairs],**extra)


def ids(c, tree, stage="final", **f):
    return [r["id"] for r in explore(c,dict(stage=stage,research={"tree":tree},page=True,**f))["rows"]]


def load(c,path,text):
    path.write_text(text)
    result=import_paths(c,[path],detailed=True)
    assert not result[1],result[1]


def test_parser_forced_blind_counts_in_raise_to(tmp_path):
    # Mandatory blinds occur at street -1 in real stored actions. Hero SB
    # already contributed 10, raises to 60, adding 50.
    hand=archive({"Hero":200,"V":200},"Hero: raises 40 to 60\nV: folds\nUncalled bet (40) returned to Hero",40)
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"hands.txt",hand)
        assert any(row[0]==-1 for row in json.loads(c.execute("select actions from hands").fetchone()[0]))
        n=rule_line(0,("hero","raises"),mode="fragment")
        n["steps"][0].update(unit="toChips",min=60,max=60)
        assert ids(c,n)==["BR9"]
        n["steps"][0].update(unit="chips",min=50,max=50)
        assert ids(c,n)==["BR9"]
        n["steps"][0].update(unit="percent",min=100*50/30,max=100*50/30)
        assert ids(c,n)==["BR9"]


def test_card_known_only_at_showdown_unknown_under_not(tmp_path):
    first=allin(1)
    # Removing explicit dealt cards leaves exactly the same known cards at
    # showdown because the history contains Hero: shows [As Ad].
    later=first.replace("Dealt to Hero [As Ad]","Dealt to Hero")
    later=later.replace("#BR1:","#BR2:")
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"cards.txt",first+"\n"+later)
        q=dict(v=1,kind="card",value="As")
        assert ids(c,q,"rush")==["BR1"]
        assert ids(c,dict(v=1,kind="not",items=[q]),"rush")==[]
        unknown_or_true=dict(v=1,kind="or",items=[q,dict(kind="net",min=1)])
        assert sorted(ids(c,unknown_or_true,"rush"))==["BR1","BR2"]
        unknown_and_false=dict(v=1,kind="and",items=[q,dict(kind="net",max=-1)])
        assert ids(c,unknown_and_false,"rush")==[]


def test_multi_street_order_and_bound_opponent(tmp_path):
    # 5-max: Hero UTG opens, V BTN calls; Hero is OOP postflop.
    h=archive({"V":500,"S":500,"B":500,"Hero":500,"C":500},
        f"Hero: raises 40 to 60\nC: folds\nV: calls 60\nS: folds\nB: folds\n{FLOP}\nHero: bets 60\nV: calls 60\n{TURN}\nHero: checks\nV: bets 100\nHero: folds\nUncalled bet (100) returned to V",
        270,winner="V",size=5)
    nonmatch=archive({"V":500,"S":500,"B":500,"Hero":500,"C":500},
        f"Hero: raises 40 to 60\nC: folds\nV: calls 60\nS: folds\nB: folds\n{FLOP}\nHero: checks\nV: bets 60\nHero: calls 60\n{TURN}\nHero: checks\nV: bets 100\nHero: folds\nUncalled bet (100) returned to V",
        270,winner="V",size=5).replace("#BR9:","#BR10:")
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"lines.txt",h+"\n"+nonmatch)
        pre=rule_line(0,("hero","raises"),("villain","calls"),mode="ordered")
        flop=rule_line(1,("hero","bets"),("villain","calls"),role="call",position="BTN",min=25,max=25)
        turn=rule_line(2,("hero","checks"),("villain","bets"),("hero","folds"),role="call",position="BTN",min=25,max=25)
        tree=dict(v=1,kind="and",items=[pre,flop,turn])
        assert ids(c,tree,"rush")==["BR9"]
        # V called the open, V didn't open it: changing the bound role
        # must exclude this hand rather than match an arbitrary opponent.
        assert ids(c,dict(tree,items=[pre,dict(flop,role="open"),turn]),"rush")==[]
        assert ids(c,dict(tree,items=[pre,dict(flop,min=26,max=30),turn]),"rush")==[]
        assert ids(c,dict(tree,items=[pre,flop,dict(turn,position="CO")]),"rush")==[]
        assert sorted(ids(c,dict(tree,items=[pre,turn]),"rush"))==["BR10","BR9"]


def test_reject_ambiguous_line_and_unsupported_hero_role_fields():
    # Bound opponent must participate as an explicit villain in the line,
    # otherwise the selected role/position can be silently ignored.
    for n in (rule_line(0,("hero","raises"),position="BTN"),
              dict(v=1,kind="heroRole",role="open",position="BB",min=10)):
        with pytest.raises(ValueError):
            scope(dict(stage="rush",research={"tree":n}))


def test_tree_unknown_preserves_sql_logic(tmp_path):
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"walk.txt",walk(3))
        c.execute("UPDATE hands SET actions='[]'")
        lo=dict(kind="line",street=0,mode="ordered",steps=[dict(who="hero",action="raises")])
        hi=dict(kind="line",street=0,mode="ordered",steps=[dict(who="hero",action="calls")])
        assert ids(c,dict(v=1,kind="not",items=[dict(kind="or",items=[lo,hi])]),"rush")==[]


def test_multiway_same_role_cannot_steal_another_actors_line(tmp_path):
    h=archive({"V":400,"S":300,"B":500,"Hero":500,"C":200},
        f"Hero: raises 40 to 60\nC: calls 60\nV: calls 60\nS: folds\nB: folds\n{FLOP}\nHero: bets 60\nC: folds\nV: calls 60\n{TURN}\nHero: bets 20\nV: folds\nUncalled bet (20) returned to Hero",330,size=5)
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"multi.txt",h)
        n=rule_line(1,("villain","calls"),mode="fragment",role="call",min=20,max=20)
        assert ids(c,n,"rush")==["BR9"]
        assert ids(c,dict(n,min=10,max=10),"rush")==[]
        assert ids(c,dict(n,position="CO",min=10,max=10),"rush")==[]
        assert ids(c,dict(n,position="BTN"),"rush")==["BR9"]
        assert ids(c,dict(v=1,kind="participants",street=1,min=3,max=3),"rush")==["BR9"]
        assert ids(c,dict(v=1,kind="participants",street=2,min=2,max=2),"rush")==["BR9"]


def test_unknown_role_position_and_split_are_conservative(tmp_path):
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"one.txt",allin(1))
        c.execute("UPDATE players SET position='' WHERE name='UTG'")
        n=dict(v=1,kind="role",role="open",position="UTG")
        assert ids(c,n,"rush")==[]
        assert ids(c,dict(v=1,kind="not",items=[n]),"rush")==[]
        assert ids(c,dict(v=1,kind="holding",value="AA"),"rush")==["BR1"]
        c.execute("UPDATE hands SET ev_status='unknown'")
        assert ids(c,dict(v=1,kind="not",items=[dict(kind="adjusted")]),"rush")==[]


def test_split_single_recipient_known_even_with_side_layers():
    from line_filters import decode, evaluate
    players=[["Hero","BTN",100,100,250,0],["A","SB",50,50,0,0],["B","BB",100,100,0,0]]
    actions=[[0,"A","raises",50],[0,"B","calls",50],[0,"Hero","raises",100],[0,"B","calls",50]]
    facts=decode(json.dumps(actions),"[]",20,json.dumps(players))
    assert evaluate(dict(kind="split"),facts) is False


def test_group_fuses_roster_scan_without_changing_logic(tmp_path):
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"hands.txt",allin(1)+"\n"+walk(2))
        a=dict(kind="role",role="open",position="UTG",min=5,max=5)
        b=dict(kind="heroRole",role="3bet")
        tree=dict(v=1,kind="and",items=[a,dict(kind="net",min=1),b])
        sql,params=scope(dict(stage="rush",research={"tree":tree}))
        assert sql.count("mbr_line(")==1
        assert ids(c,tree,"rush")==["BR1"]
        # Contradictory position makes one predicate unknown, not false.
        c.execute("UPDATE players SET position='' WHERE name='UTG'")
        assert ids(c,dict(v=1,kind="not",items=[tree]),"rush")==["BR2"]


def test_pagination_complex_scope_equivalent_and_empty_offset(tmp_path):
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"hands.txt",allin(1)+"\n"+walk(2))
        tree=dict(v=1,kind="net",min=1)
        for sort in ("net","ev","played","position","effective"):
            for descending in (False,True):
                f=dict(stage="rush",page=True,sort=sort,descending=descending)
                a=explore(c,dict(f,research=dict(net_min="1")))
                b=explore(c,dict(f,research=dict(tree=tree)))
                assert a==b
        assert explore(c,dict(stage="rush",page=True,research=dict(tree=tree),offset=500))==dict(count=2,rows=[])


def test_local_card_and_showdown_match_global_definition(tmp_path):
    later=allin(2).replace("Dealt to Hero [As Ad]","Dealt to Hero")
    with closing(connect(":memory:")) as c:
        load(c,tmp_path/"cards.txt",allin(1)+"\n"+later+"\n"+walk(3))
        global_card=ids(c,dict(v=1,kind="card",value="As"),"rush")
        local=explore(c,dict(stage="rush",page=True,hero_card="As"))
        assert global_card==[r["id"] for r in local["rows"]]==["BR1","BR3"]
        for flag,tree in (("yes",dict(v=1,kind="showdown")),("no",dict(v=1,kind="not",items=[dict(kind="showdown")]))):
            actual=ids(c,tree,"rush")
            assert actual==[r["id"] for r in explore(c,dict(stage="rush",page=True,showdown=flag))["rows"]]
            assert actual==[r["id"] for r in explore(c,dict(stage="rush",page=True,research=dict(showdown=flag)))["rows"]]

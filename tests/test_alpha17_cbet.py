"""Independent chip-accounting controls, exact counts and drill-downs."""
from contextlib import closing
from tests.test_decision_state import archive,FLOP,TURN,RIVER
from store import connect,import_paths
from explorer import explore
from night_stats import detail

def hand(i,play,pot,*,stacks=None,winner="Hero",ante=0,size=9):
    return archive(stacks or {"V":300,"Hero":300},play,pot,winner=winner,ante=ante,size=size).replace("#BR9:",f"#BR{i}:")

def test_cbet_exact_boundaries_and_continuation(tmp_path):
    # HU Hero in BB, open re-raise to 40; pot 90 including two 5 antes.
    # Bet 30 is exactly 1/3; opponent calls. Turn pot 150, 75 exactly 1/2.
    a=hand(101,f"V: calls 10\nHero: raises 20 to 40\nV: calls 20\n{FLOP}\nHero: bets 30\nV: calls 30\n{TURN}\nHero: bets 75\nV: folds\nUncalled bet (75) returned to Hero",150,ante=5)
    b=hand(102,f"V: calls 10\nHero: raises 20 to 40\nV: calls 20\n{FLOP}\nHero: checks\nV: bets 30\nHero: folds\nUncalled bet (30) returned to V",90,winner="V",ante=5)
    f=tmp_path/"hands.txt";f.write_text(a+"\n"+b,encoding="utf-8")
    with closing(connect(tmp_path/"db.sqlite")) as c:
        assert import_paths(c,[f])==({"final":2},[])
        q=dict(stage="final",cbet_analysis=dict(mode="hero",street=1,relative="oop"))
        r=explore(c,q)["rows"]
        assert r["total"]["opportunities"]==2 and r["total"]["bets"]==1
        assert r["third"]["bets"]==1 and r["third"]["call"]==1
        assert r["third"]["bb100"]==375 # Hero +75 chips at 20 BB
        s={**q,"cbet_analysis":dict(mode="hero",street=2)}
        assert explore(c,s)["rows"]["half"]["fold"]==1
        m=dict(mode="missed",street=1,band="third",reaction="fold")
        assert explore(c,dict(stage="final",cbet_analysis=dict(mode="missed",street=1)))["rows"]["total"]["fold"]==1
        assert explore(c,dict(stage="final",cbet_filter=m,page=True))["count"]==1
        assert detail(c,dict(stage="final",cbet_filter=m,stat="@sample"))["seen"]==1

def test_multiway_specific_direct_responses_and_reraise(tmp_path):
    # Hero BTN bets 30 into 120 (25%); SB raises, BB folds to raise, not cbet.
    stacks={"Hero":300,"S":300,"B":300}
    a=hand(201,f"Hero: raises 20 to 40\nS: calls 30\nB: calls 20\n{FLOP}\nS: checks\nB: checks\nHero: bets 30\nS: raises 30 to 60\nB: folds\nHero: folds\nUncalled bet (30) returned to S",180,stacks=stacks,winner="S",size=5)
    b=hand(202,f"Hero: raises 20 to 40\nS: calls 30\nB: calls 20\n{FLOP}\nS: checks\nB: checks\nHero: bets 30\nS: folds\nB: calls 30\n{TURN}\nB: checks\nHero: checks\n{RIVER}\nB: checks\nHero: checks",180,stacks=stacks,size=5)
    f=tmp_path/"hands.txt";f.write_text(a+"\n"+b,encoding="utf-8")
    with closing(connect(tmp_path/"db.sqlite")) as c:
        assert import_paths(c,[f])==({"rush":2},[])
        r=explore(c,dict(stage="rush",cbet_analysis=dict(mode="hero",street=1,players="multi",relative="ip")))["rows"]["quarter"]
        assert (r["hands"],r["bets"],r["responses"],r["fold"],r["call"],r["raise"])==(2,2,3,1,1,1)
        for action in ("fold","call","raise"):
            assert explore(c,dict(stage="rush",page=True,cbet_filter=dict(mode="hero",street=1,band="quarter",reaction=action)))["count"]==1
        assert explore(c,dict(stage="rush",cbet_analysis=dict(mode="hero",street=3)))["rows"]["total"]["opportunities"]==0

def test_vs_cbet_and_allin_short_call(tmp_path):
    # Hero BB calls an all-in flop bet, cannot raise, still a direct response.
    a=hand(301,f"V: raises 20 to 40\nHero: calls 20\n{FLOP}\nHero: checks\nV: bets 25 and is all-in\nHero: calls 25\n{TURN}\n{RIVER}",130,stacks={"V":65,"Hero":300})
    f=tmp_path/"hands.txt";f.write_text(a,encoding="utf-8")
    with closing(connect(tmp_path/"db.sqlite")) as c:
        assert import_paths(c,[f])==({"final":1},[])
        r=explore(c,dict(stage="final",cbet_analysis=dict(mode="vs",street=1,relative="oop")))["rows"]["third"]
        assert (r["responses"],r["fold"],r["call"],r["raise"])==(1,0,1,0)
        assert explore(c,dict(stage="final",page=True,cbet_filter=dict(mode="vs",street=1,band="third",reaction="call")))["count"]==1

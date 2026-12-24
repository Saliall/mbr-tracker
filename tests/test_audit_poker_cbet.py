"""Numerators, denominators and original hand IDs; only public fictitious hands."""
from contextlib import closing

import pytest

from explorer import explore
from store import connect,import_paths
from tests.test_decision_state import archive,FLOP,TURN,RIVER


def example(street, size, ident, direct_fold=False):
    # Preflop PFA on the button; Hero defends BB. Prior barrels were called.
    actions=["V: raises 20 to 40","Hero: calls 20"]
    pot=80
    for s, board in enumerate((FLOP,TURN,RIVER),1):
        actions.extend((board,"Hero: checks","V: bets 20"))
        if s==street:
            if direct_fold: actions.extend(("Hero: folds","Uncalled bet (20) returned to V"))
            else:
                actions.extend(("Hero: raises 20 to 40","V: raises 20 to 60","Hero: folds","Uncalled bet (20) returned to V"))
                pot+=80
            break
        actions.append("Hero: calls 20"); pot+=40
    return archive({"V":400,"Hero":400},"\n".join(actions),pot,winner="V",size=size).replace("#BR9:",f"#BR{ident}:")


def multi(size, ident, hero_role):
    # A (SB) iso-raises; B (BB) and D (BTN) both call. Flop starts A,B,D.
    n={"A":"S","B":"B","D":"D"}
    n[hero_role]="Hero"
    a,b,d=(n[x] for x in "ABD")
    body=[f"{d}: calls 20",f"{a}: raises 20 to 40",f"{b}: calls 20",f"{d}: calls 20",FLOP]
    if hero_role=="missed": raise ValueError
    body.extend((f"{a}: bets 20",f"{b}: raises 20 to 40",f"{d}: calls 40",f"{a}: raises 20 to 60",f"{b}: folds",f"{d}: folds",f"Uncalled bet (20) returned to {a}"))
    return archive({d:400,a:400,b:400},"\n".join(body),240,winner=a,size=size).replace("#BR9:",f"#BR{ident}:")


def missed(size,ident):
    body=("D: calls 20\nHero: raises 20 to 40\nB: calls 20\nD: calls 20\n"+FLOP+
          "\nHero: checks\nB: bets 20\nD: raises 20 to 40\nHero: calls 40\nB: raises 20 to 60\nD: folds\nHero: folds\nUncalled bet (20) returned to B")
    return archive({"D":400,"Hero":400,"B":400},body,240,winner="B",size=size).replace("#BR9:",f"#BR{ident}:")


@pytest.mark.parametrize("size,stage",[(5,"rush"),(9,"final")])
@pytest.mark.parametrize("street",[1,2,3])
def test_original_cbet_not_reopened_by_reraise(tmp_path,size,stage,street):
    source=tmp_path/"synthetic.txt"
    source.write_text(example(street,size,810)+"\n"+example(street,size,811,True))
    label=("","Fold vs flop cbet","Fold vs Turn cbet","Fold vs River cbet")[street]
    with closing(connect(":memory:")) as db:
        assert import_paths(db,[source])==({stage:2},[])
        result=explore(db,dict(stage=stage,profile_only=True))
        assert result["stats"][label]==[1,2]
        def ids(hit):return {r["id"] for r in explore(db,dict(stage=stage,page=True,stat=label,hits=hit))["rows"]}
        assert ids(True)=={"BR811"} and ids(False)=={"BR810","BR811"}
        outcome=explore(db,dict(stage=stage,cbet_analysis=dict(mode="vs",street=street)))["rows"]["total"]
        assert (outcome["fold"],outcome["raise"],outcome["responses"])==(1,1,2)


@pytest.mark.parametrize("size,stage",[(5,"rush"),(9,"final")])
def test_reraise_cannot_restore_an_original_wager_for_new_responders(tmp_path,size,stage):
    source=tmp_path/"synthetic.txt";source.write_text("\n".join((multi(size,820,"D"),multi(size,821,"A"),missed(size,822))))
    with closing(connect(":memory:")) as db:
        assert import_paths(db,[source])==({stage:3},[])
        def view(mode):
            return explore(db,dict(stage=stage,cbet_analysis=dict(mode=mode,street=1)))["rows"]["total"]
        def ids(mode,react):
            return {r["id"] for r in explore(db,dict(stage=stage,page=True,cbet_filter=dict(mode=mode,street=1,reaction=react)))["rows"]}
        # BR820: Hero called an intervening raise, then folded to a 3bet.
        # BR821: Hero c-bet; exactly B raised directly, no other direct response.
        # BR822: Hero missed OOP but never directly faced the first bet.
        assert (view("vs")["responses"],view("hero")["responses"],view("missed")["responses"])==(0,1,0)
        assert ids("hero","raise")=={"BR821"} and ids("hero","fold")==set()
        assert ids("vs","response")==ids("missed","response")==set()


def test_repair_is_source_backed_targeted_and_idempotent(tmp_path):
    import json
    from audit_cbet_repair import repair
    f=tmp_path/"synthetic.txt"
    f.write_text(example(1,9,810)+"\n"+example(1,9,811,True)+"\n"+multi(5,820,"D"))
    with closing(connect(":memory:")) as db:
        assert import_paths(db,[f])==({"final":2,"rush":1},[])
        def allrows(name):
            return list(map(tuple,db.execute(f"SELECT * FROM {name} ORDER BY rowid")))
        unaffected={table:allrows(table) for table in ("hands","players","pokercraft_finishes")}
        canonical=sorted(allrows("stats")); contexts=allrows("final_context")
        with db:
            db.execute("UPDATE stats SET hits=1,opps=2 WHERE hand_id='BR810' AND name='Hero' AND stat='Fold vs flop cbet'")
            db.execute("INSERT INTO stats VALUES('BR820','Hero','Fold vs flop cbet',1,1)")
            x=json.loads(db.execute("SELECT decisions FROM final_context WHERE hand_id='BR810'").fetchone()[0])
            x[-1]["marks"]["Fold vs flop cbet"]=1
            db.execute("UPDATE final_context SET decisions=? WHERE hand_id='BR810'",(json.dumps(x),))
        with db:
            db.execute("BEGIN")
            assert repair(db)==dict(candidates=2,changed_hands=2)
            assert repair(db)==dict(candidates=2,changed_hands=0)
        assert sorted(allrows("stats"))==canonical
        assert allrows("final_context")==contexts
        assert unaffected=={table:allrows(table) for table in unaffected}
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"


def test_unclassified_short_table_keeps_no_analytical_ledger(tmp_path):
    from audit_cbet_repair import repair
    # Short table without tournament corroboration: no Rush/Final assertion.
    f=tmp_path/"short.txt";f.write_text(example(1,2,810))
    with closing(connect(":memory:")) as db:
        assert import_paths(db,[f])==({"unknown":1},[])
        count=lambda: db.execute("SELECT COUNT(*) FROM stats WHERE hand_id='BR810'").fetchone()[0]
        assert count()==0
        with db:
            db.execute("BEGIN")
            assert repair(db)==dict(candidates=0,changed_hands=0)
        assert count()==0

"""Small finished histories. Expected opportunities from specified chip boundaries,
not from tracker role labels, stored stats, or another parser implementation."""
from contextlib import closing
from itertools import product
import pytest

from decision_state import decisions
from store import connect, import_paths
from tests.test_decision_state import archive, FLOP, TURN, RIVER


def illustration(cap, opener, hero, bb, verb):
    # Actor on BTN opens to 100. Hero always acts BEFORE the third player.
    stack={"Actor":opener,"Hero":hero,"Last":bb}
    put={"Actor":100,"Hero":10,"Last":20}
    folded=set()
    story=["Actor: raises 80 to 100"+(" and is all-in" if opener==100 else "")]
    if verb=="folds":
        story.append("Hero: folds"); folded.add("Hero")
    elif verb=="calls":
        put["Hero"]=min(100,hero)
        story.append(f"Hero: calls {put['Hero']-10}"+(" and is all-in" if hero<=100 else ""))
    else:
        put["Hero"]=hero
        story.append(f"Hero: raises {hero-100} to {hero} and is all-in")
    if bb>20:
        story.append("Last: folds"); folded.add("Last")
    if verb=="raises" and opener>100:
        story.append("Actor: folds"); folded.add("Actor")
    high=sorted(put, key=put.get, reverse=True)
    excess=put[high[0]]-put[high[1]]
    if excess:
        put[high[0]]-=excess
        story.append(f"Uncalled bet ({excess}) returned to {high[0]}")
    live=[n for n in stack if n not in folded]
    if len(live)>1:
        for st in (FLOP,TURN,RIVER):
            story.append(st)
            if sum(stack[n]>put[n] for n in live)>1:
                story += [f"{n}: checks" for n in ("Hero","Last","Actor") if n in live and stack[n]>put[n]]
        story.append("*** SHOWDOWN ***")
    return archive(stack,"\n".join(story),sum(put.values()),winner=live[0],size=cap)


@pytest.mark.parametrize("cap",[5,9])
def test_three_player_choice_boundaries(tmp_path,cap):
    # Full size and short legal raise, no right vs HU-contestable all-in,
    # formal raises without any contestable increment, short player calling.
    cases=[]
    for o,h,b in product((100,250),(70,100,150,240),(20,40,100,101,300)):
        formal=h>100 and (o>100 or b>20)
        options=["calls","folds"]+(["raises"] if formal else [])
        for verb in options:
            raw=illustration(cap,o,h,b,verb)
            ident=1000+len(cases)
            raw=raw.replace("#BR9:",f"#BR{ident}:")
            cases.append((f"BR{ident}",raw,o,h,b,verb,formal))
    source=tmp_path/"constructed.txt"
    source.write_text("\n".join(c[1] for c in cases),encoding="utf-8")
    keys=("3bet","Push","Squeeze","Rejam","Cold call","Call vs open","Fold vs open","3Bet vs Steal","Call push","Call direct push")
    expect={k:{} for k in keys}
    for ident,raw,o,h,b,verb,formal in cases:
        raise_hit=verb=="raises"
        def entry(k,op,hit):
            if op: expect[k][ident]=(int(hit),1)
        entry("3bet",formal,raise_hit)
        entry("Push",formal,raise_hit)
        entry("Squeeze",False,False)  # no intervening call
        entry("Rejam",formal and o>100,raise_hit)
        entry("Cold call",b>100 and (o>100 or h>100),verb=="calls")
        entry("Call vs open",True,verb=="calls")
        entry("Fold vs open",True,verb=="folds")
        entry("3Bet vs Steal",formal,raise_hit)
        entry("Call push",o==100,verb=="calls")
        entry("Call direct push",False,False)  # BB still live even when forced all-in.
        s=decisions(raw)[0]
        assert s["can_raise"]==formal and s["call"]==min(h,100)-10
        assert s["effective"]["Last"]=={"start":min(b,h),"behind":min(b-20,h-10)}
        assert s["effective"]["Actor"]=={"start":min(o,h),"behind":min(o-100,h-10)}
        assert s["players"]["Hero"]["position"]=="SB"
    with closing(connect(":memory:")) as db:
        counts,errors=import_paths(db,[source])
        assert errors==[] and counts=={("rush" if cap==5 else "final"):len(cases)}
        for k,raw_expected in expect.items():
            stored={i:(a,b) for i,a,b in db.execute("SELECT hand_id,hits,opps FROM stats WHERE stat=? AND name='Hero'",(k,))}
            assert stored==raw_expected,k


@pytest.mark.parametrize("cap",[5,9])
def test_intervening_call_preserves_aggressor_but_new_raise_replaces_it(tmp_path,cap):
    stack={"Hero":300,"Second":300,"Third":300}
    first="Hero: raises 20 to 40\nSecond: raises 40 to 80\n"
    raised=archive(stack,first+"Third: raises 80 to 160\nHero: folds\nSecond: folds\nUncalled bet (80) returned to Third",200,winner="Third",size=cap)
    called=archive(stack,first+"Third: calls 60\nHero: folds\n"+FLOP+"\nSecond: bets 20\nThird: folds\nUncalled bet (20) returned to Second",200,winner="Second",size=cap)
    p=tmp_path/"intervened.txt"
    p.write_text(raised.replace("BR9:","BR910:")+"\n"+called.replace("BR9:","BR911:"),encoding="utf-8")
    with closing(connect(":memory:")) as db:
        counts,errors=import_paths(db,[p])
        assert errors==[] and sum(counts.values())==2
        ledger={tuple(r) for r in db.execute("""SELECT hand_id,name,stat,hits,opps FROM stats
                WHERE stat IN ('Fold vs 3bet','Call vs 3bet','Fold vs 4bet','Call vs 4bet')""")}
        assert ledger=={
            ("BR910","Second","Fold vs 4bet",1,1),("BR910","Second","Call vs 4bet",0,1),
            ("BR911","Hero","Fold vs 3bet",1,1),("BR911","Hero","Call vs 3bet",0,1),
        }


@pytest.mark.parametrize("cap",[5,9])
def test_limp_call_is_not_cold_call_and_matched_raise_can_be_squeezed(tmp_path,cap):
    # Four seats: A opens; Hero or A limps first in the second history. Seats
    # and initial Hero depth stay constant, but the available choice changes.
    stacks={"Hero":300,"SB":300,"BB":300,"A":300}
    squeeze=archive(stacks,"A: raises 20 to 40\nHero: calls 40\nSB: raises 60 to 100\nBB: folds\nA: folds\nHero: folds\nUncalled bet (60) returned to SB",140,winner="SB",size=cap)
    limp=archive(stacks,"A: calls 20\nHero: raises 40 to 60\nSB: folds\nBB: folds\nA: calls 40\n"+FLOP+"\nA: checks\nHero: bets 30\nA: folds\nUncalled bet (30) returned to Hero",150,size=cap)
    p=tmp_path/"iso.txt"
    p.write_text(squeeze.replace("BR9:","BR920:")+"\n"+limp.replace("BR9:","BR921:"),encoding="utf-8")
    with closing(connect(":memory:")) as db:
        counts,errors=import_paths(db,[p])
        assert errors==[] and sum(counts.values())==2
        facts={tuple(r) for r in db.execute("""SELECT hand_id,name,stat,hits,opps FROM stats
                   WHERE (name='A' AND stat='Cold call') OR (name='Hero' AND stat IN('Cold call','Iso'))
                   OR (name='SB' AND stat='Squeeze')""")}
        assert facts=={
            ("BR920","Hero","Cold call",1,1),("BR920","SB","Squeeze",1,1),
            ("BR921","Hero","Iso",1,1)}

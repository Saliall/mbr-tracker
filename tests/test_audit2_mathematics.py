"""Public synthetic PokerCraft; independent expectations, no player/archive identifiers."""
from contextlib import closing
from fractions import Fraction

import pytest

import store
from core import parse
from ev import adjusted
from tests.test_decision_state import archive


def split_history(hero_award):
    # The five folded seats paid 1,2,3,5,8; a live short stack locked 51.
    # These are 19 dead chips in ONE main pot, not five separate pots.
    play="""F1: folds
F4: calls 2
F5: calls 2
B: calls 2
C: calls 2
D: calls 2
Hero: calls 2
F2: folds
F3: checks
*** FLOP *** [2c 3d 4h]
F3: checks
F4: bets 2
F5: raises 3 to 5
B: calls 5
C: calls 5
D: calls 5
Hero: calls 5
F3: folds
F4: folds
*** TURN *** [2c 3d 4h] [7s]
F5: checks
B: bets 43 and is all-in
C: calls 43
D: calls 43
Hero: calls 43
F5: folds
*** RIVER *** [2c 3d 4h 7s] [9c]
C: bets 50 and is all-in
D: calls 49 and is all-in
Hero: calls 50 and is all-in
*** SHOWDOWN ***
B: shows [Ks Kd]
C: shows [Ah Ac]
D: shows [Qs Qd]"""
    return archive({'Hero':101,'F2':200,'F3':200,'F1':200,'F4':200,'F5':200,
                    'B':51,'C':101,'D':100},play,372,sb=1,bb=2,ante=1).replace(
        'Hero collected 372 from pot',f'Hero collected {hero_award} from pot\nC collected {372-hero_award} from pot')


@pytest.mark.parametrize('award,retained,ambiguous',[(185,74,False),(186,74.5,True),(187,75,False)])
def test_physical_pots_not_dead_contribution_caps(award,retained,ambiguous):
    notes=[]
    result,status=adjusted(parse(split_history(award)),notes)
    # Main pot 223 split by AA/AA on 36 of 40 rivers (two Q, two K beat both).
    assert result==pytest.approx(float(Fraction(223*36,80))+retained-101)
    assert status=='adjusted'
    assert notes==(['ambiguous_odd_chip'] if ambiguous else [])


def test_weighted_roi_zero_missing_and_nondup(tmp_path):
    from tests.test_financial import summary
    from financial import report
    records=[summary(10,nominal='0.25',cost='$0.125+$0.02+$0.105',payout='$0'),
             summary(11,payout='$2.00'),summary(12,payout=None)]
    files=[]
    for i,rec in enumerate(records):
        path=tmp_path/f'{i}.txt'
        path.write_text(rec);files.append(path)
    with closing(store.connect(':memory:')) as c:
        for inputs in (files,list(reversed(files))):
            store.import_paths(c,inputs)
            r=report(c,{})
            assert r['known']==3 and r['total']==dict(count=2,cost=125,payout=200,profit=75,roi=60.,average=37.5)
            assert r['graph'][-1]==[2,75]


def test_saved_mixed_award_repair_is_selective_and_idempotent(tmp_path):
    from ev import repair_dead_cap_awards
    path=tmp_path/'ledger.sqlite'
    text=tmp_path/'hands.txt'
    text.write_text(split_history(185)+'\n'+split_history(186).replace('#BR9:','#BR10:'),encoding='utf-8')
    with closing(store.connect(path)) as c:
        assert not store.import_paths(c,[text])[1]
        with c:
            c.execute("UPDATE hands SET ev=72.85 WHERE id='BR9'")
            c.execute("INSERT OR REPLACE INTO ev_diagnostics VALUES('BR9','ambiguous_odd_chip')")
        fields='id,raw,digest,net,actions'
        observed=list(c.execute(f'SELECT {fields} FROM hands ORDER BY id'))
        ambiguous=c.execute("SELECT ev FROM hands WHERE id='BR10'").fetchone()[0]
        with c: assert repair_dead_cap_awards(c)==1
        with c: assert repair_dead_cap_awards(c)==0
        assert list(c.execute(f'SELECT {fields} FROM hands ORDER BY id'))==observed
        assert c.execute("SELECT ev FROM hands WHERE id='BR9'").fetchone()[0]==pytest.approx(73.35)
        assert tuple(c.execute("SELECT hand_id,reason FROM ev_diagnostics").fetchone())==('BR10','ambiguous_odd_chip')
        assert c.execute("SELECT ev FROM hands WHERE id='BR10'").fetchone()[0]==ambiguous


def test_known_multiway_turn_with_side_and_refund_all_seat_perspectives():
    from audit2.math.pot_oracle import claims,value
    from fractions import Fraction as F
    p={'A':('As','Ad'),'B':('Kh','Kc'),'C':('Qs','Qd')}
    board=('2c','3d','7h','9s')
    gross={'A':100,'B':200,'C':300}
    expected=[F(300*38,42)-100,F(300*2+200*40,42)-200,F(500*2,42)-200]
    # The unpaired 100 top chips are guaranteed back to C; never contested.
    for (n,_),want in zip(p.items(),expected,strict=True):
        paid,samples=value(p,board,claims(gross,p),n)
        assert samples==42 and paid-gross[n]==want
    assert sum(expected)==0
    actions="""A: calls 20
B: calls 10
C: checks
*** FLOP *** [2c 3d 7h]
B: checks
C: checks
A: checks
*** TURN *** [2c 3d 7h] [9s]
B: bets 180 and is all-in
C: calls 180
A: calls 80 and is all-in
*** RIVER *** [2c 3d 7h 9s] [Qc]
*** SHOWDOWN ***
{shows}"""
    for n,want in zip(p,expected,strict=True):
        # Equivalent net after correct refund: C's 100 excess never entered the pool.
        def who(a):return 'Hero' if a==n else a
        text=actions.format(shows='\n'.join(f'{a}: shows [{" ".join(v)}]' for a,v in p.items() if a!=n))
        text=relabel(text,n)
        h=parse(archive({who(a):s for a,s in gross.items()},text,500,winner=who('C'),
                        hero='['+' '.join(p[n])+']'))
        result,state=adjusted(h)
        assert state=='adjusted' and result==pytest.approx(float(want))


def relabel(text,n):
    import re
    return re.sub('^'+n+':', 'Hero:', text,flags=re.M)


def test_chip_by_chip_settlement_ko_and_tie_properties():
    from random import Random
    from mbr_math import settle
    from collections import Counter
    rng=Random(1703)
    for _ in range(250):
        size=rng.randrange(2,10);seats=range(size)
        paid=[rng.randrange(1,21) for i in seats]
        rank=[rng.randint(0,2) for i in seats]
        # Two largest are live; a folded stack may still fund all of a shorter pot.
        top=sorted(seats,key=paid.__getitem__)[-2:]
        for i in seats:
            if i not in top and rng.randrange(3)==0:rank[i]=None
        stack=[v+(rng.randint(1,9) if rank[i] is None or v==max(paid) else 0) for i,v in enumerate(paid)]
        order=list(seats);rng.shuffle(order)
        end=[s-p for s,p in zip(stack,paid)]
        caps=Counter()
        for chip in range(1,max(paid)+1):
            contributors=[i for i in seats if paid[i]>=chip]
            if len(contributors)==1:
                end[contributors[0]]+=1;continue
            elig=tuple(i for i in contributors if rank[i] is not None)
            caps[elig]+=len(contributors)
        last={}
        for elig,amount in caps.items():
            winners=[i for i in order if i in elig and rank[i]==max(rank[j] for j in elig)]
            for j in range(amount):end[winners[j%len(winners)]]+=1
            for i in elig:last[i]=winners
        ko=Counter()
        for i,n in enumerate(end):
            if n==0:
                for w in last[i]:ko[w]+=Fraction(1,len(last[i]))
        obs=settle(stack,paid,rank,stage='final',button=0,odd_order=order)
        assert list(obs.stacks)==end and list(obs.shares)==pytest.approx([float(ko[i]) for i in seats])


def remainder_history():
    play="""C: calls 4
Hero: calls 4
F: folds
B: checks
*** FLOP *** [2c 3d 4h]
B: checks
C: checks
Hero: checks
*** TURN *** [2c 3d 4h] [5s]
B: bets 47 and is all-in
C: calls 47
Hero: calls 47
*** RIVER *** [2c 3d 4h 5s] [6c]
C: bets 50 and is all-in
Hero: calls 50 and is all-in
*** SHOWDOWN ***
B: shows [Kh Kc]
C: shows [Qh Qc]"""
    return archive({'Hero':101,'F':110,'B':51,'C':101},play,255,sb=2,bb=4).replace(
        'Hero collected 255 from pot','Hero collected 53 from pot\nB collected 51 from pot\nC collected 51 from pot\nHero collected 50 from pot\nC collected 50 from pot')


def test_recorded_three_way_remainder_can_go_to_one_winner():
    from audit2.math.pot_oracle import value
    cards={'Hero':('As','Ad'),'B':('Kh','Kc'),'C':('Qh','Qc')}
    exp,_=value(cards,('2c','3d','4h','5s'),{tuple(cards):155})
    # 155 = 51*3 + 2. Source may award 53/51/51, then 50/50 in river side.
    notes=[]
    result,state=adjusted(parse(remainder_history()),notes)
    assert result==pytest.approx(float(exp)+50-101)
    assert state=='adjusted' and notes==[]


def test_conflicting_mixed_awards_preserve_recorded_result_without_claiming_computed_ev():
    # Awards sum to the pot, but Hero cannot have 184: minimum on recorded board is 185.
    notes=[]
    result,state=adjusted(parse(split_history(184)),notes)
    assert (result,state,notes)==(83.,'unresolved',['inconsistent_mixed_award'])


def test_repaired_legacy_and_fresh_import_have_identical_values_and_diagnostics(tmp_path):
    from ev import repair_dead_cap_awards
    fixture=tmp_path/'cases.txt'
    fixture.write_text('\n'.join(raw.replace('#BR9:',f'#BR{n}:') for n,raw in enumerate(
                        [split_history(185),split_history(186),split_history(187),remainder_history(),split_history(184)],1)))
    with closing(store.connect(tmp_path/'old.db')) as old,closing(store.connect(tmp_path/'new.db')) as fresh:
        for c in (old,fresh):
            assert not store.import_paths(c,[fixture])[1]
        q="""SELECT id,raw,digest,net,actions,ev,ev_status,reason FROM hands LEFT JOIN ev_diagnostics
        ON hand_id=id ORDER BY id"""
        with old:
            old.execute("UPDATE hands SET ev=CASE id WHEN 'BR1' THEN 72.85 WHEN 'BR3' THEN 74.85 WHEN 'BR4' THEN 90.57142857142858 WHEN 'BR5' THEN 71.85 ELSE ev END,ev_status='adjusted'")
            old.execute("INSERT OR REPLACE INTO ev_diagnostics SELECT id,'ambiguous_odd_chip' FROM hands")
        with old: assert repair_dead_cap_awards(old)==4
        with old: assert repair_dead_cap_awards(old)==0
        assert list(old.execute(q))==list(fresh.execute(q))

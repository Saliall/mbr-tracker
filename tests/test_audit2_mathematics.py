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

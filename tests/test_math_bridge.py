"""Independent terminal-pot and Decision State integration cases."""
import pytest
import decision_state as ds
import mbr_math as math
from tests.test_decision_state import archive, RUN


def test_folded_chips_do_not_create_extra_odd_chips():
    out = math.settle([10]*5, [4,4,1,2,3], [1,1,None,None,None],
                      stage='final', odd_order=range(5))
    assert out.stacks == (13,13,9,8,7)
    assert out.pots == ((4,14,(0,1)),)


def test_open_betting_and_missing_scores_rejected():
    with pytest.raises(ValueError):
        math.settle([10,10], [2,5], [1,2], stage='final')
    with pytest.raises(ValueError):
        math.settle([10,10], [2,5], [None,None], stage='final')
    with pytest.raises(ValueError):
        math.future([float('inf'),1], 1)


def table():
    raw = archive({'Hero':200,'S':100,'B':70,'A':30,'F':300},
                  'A: raises 10 to 30 and is all-in\nF: folds\nHero: raises 70 to 100\n'
                  'S: calls 90 and is all-in\nB: calls 50 and is all-in\n'+RUN, 300)
    return raw.replace('$2.50 ', '$1 ')


def test_state_side_pots_folded_stack_and_noninterference():
    raw = table()
    s = ds.decision(raw,0)
    paid = dict(Hero=100,S=100,B=70,A=30,F=0)
    scores = dict(Hero=3,S=1,B=4,A=2,F=None)
    branch = math.Branch(1,paid,scores)
    def value(state):
        return math.evaluate_state(state, {'raise':[branch]}, complete=True, profile='GG-EU')['raise']
    result = value(s)
    assert result == value(ds.decision(raw.replace('Hero collected','B collected').replace('2c','7h'),0))
    ref = ds.settle(s,paid,[{'B':120},{'B':120},{'Hero':60}])
    assert ref['stacks']==dict(Hero=160,S=0,B=240,A=0,F=300)
    assert result['prize_icm_usd']==pytest.approx(math.icm([160,240,300],1).usd[0])
    assert result['chip_ev']==-40 and result['immediate_usd']==pytest.approx(.945)
    assert result['future_model']=='chip_proportional_approximation'
    for bad in [dict(s,stage='rush'),dict(s,field_size=6),dict(s,buyin_usd='2.50')]:
        with pytest.raises(ValueError):
            value(bad)
    with pytest.raises(ValueError):
        math.evaluate_state(s, {'raise':[branch]})
    for bad in [dict(scores,F=5),dict(scores,A=None),{'Hero':1}]:
        with pytest.raises(ValueError):
            math.evaluate_state(s, {'raise':[math.Branch(1,paid,bad)]},complete=True,profile='GG-EU')


def test_short_win_does_not_knock_out_covering_player():
    raw = archive({'Hero':15,'Deep':100},
                  'Hero: calls 5 and is all-in\nUncalled bet (5) returned to Deep\n'+RUN,
                  30).replace('$2.50 ', '$1 ')
    state = ds.decision(raw,0)
    actions = {
        'call':[math.Branch(1, {'Hero':15,'Deep':20}, {'Hero':2,'Deep':1})],
        'fold':[math.Branch(1, {'Hero':10,'Deep':20}, {'Hero':None,'Deep':1})],
    }
    out = math.evaluate_state(state,actions,complete=True,profile='GG-EU')
    assert out['call']['immediate_usd'] == 0
    assert out['call']['chip_ev'] == 15
    assert out['fold']['chip_ev'] == -10
    assert out['fold']['prize_icm_usd'] == pytest.approx(math.icm([5,110],1).usd[0])


def test_last_side_pot_bounty_split_with_folded_money():
    out = math.settle([2,6,10,10,12],[2,6,10,10,4],[5,1,3,3,None],stage='final')
    assert out.pots == ((2,10,(0,)),(6,14,(2,3)),(10,8,(2,3)))
    assert out.stacks == (10,0,11,11,8)
    assert out.shares == (0,0,.5,.5,0)

"""Synthetic-only challenge: oracle must reject three controlled defects.
A mutant is injected in the process only, never persisted in the product.
"""
from contextlib import closing
import zipfile

import pytest

from audit.qa.raw_action_oracle import verify
import store
from tests.test_alpha8_stats import hu, OPEN_JAM


FLOP = '*** FLOP *** [2s 3d 4c]'
TURN = '*** TURN *** [2s 3d 4c] [5h]'
RIVER = '*** RIVER *** [2s 3d 4c 5h] [6c]'


def synthetic(path):
    split = '\n'.join(('Hero: calls 10','Other: checks',FLOP,'Hero: checks','Other: checks',
                       TURN,'Hero: checks','Other: checks',RIVER,'Hero: checks','Other: checks',
                       '*** SHOWDOWN ***','Hero collected 20 from pot','Other collected 20 from pot'))
    # Both hands have a voluntary action; only one contains a raise. One
    # showdown awards half a tied pot to Hero, for a zero net chip result.
    hands = [hu(OPEN_JAM,40,stage='rush',ident=110),
             hu(split,40,stage='rush',ident=111)]
    # Heads-up the big blind acts first postflop.
    hands[1] = hands[1].replace('Hero: checks\nOther: checks','Other: checks\nHero: checks')
    with zipfile.ZipFile(path,'w') as archive:
        archive.writestr('synthetic.txt','\n'.join(hands))


@pytest.mark.parametrize('mutant',[None,'received_is_net_profit','pfr_is_vpip','swap_pfr_ids'])
def test_independent_source_oracle_distinguishes_controlled_mutants(tmp_path,monkeypatch,mutant):
    import core
    original = core.parse
    def changed(raw):
        hand = original(raw)
        marks=hand.hero.stats
        if mutant=='received_is_net_profit' and 'WWSF' in marks:
            marks['WWSF'] = (int(hand.hero.won>hand.hero.paid),1)
        if mutant=='pfr_is_vpip' and 'VPIP' in marks:
            marks['PFR'] = marks['VPIP']
        if mutant=='swap_pfr_ids' and 'PFR' in marks:
            hits,opps=marks['PFR']
            marks['PFR'] = (opps-hits,opps)
        return hand
    if mutant:
        monkeypatch.setattr(store,'parse',changed)
    source=tmp_path/'generated.zip'
    synthetic(source)
    db=tmp_path/'archive.db'
    with closing(store.connect(db)) as c:
        assert store.import_paths(c,[source]) == ({'rush':2},[])
    result=verify(db,[source])
    assert result['exact_source_universe']
    mismatch=result['mismatches']
    if not mutant:
        assert mismatch==[]
        assert result['results']['rush']['WWSF']==[1,1]
        assert result['results']['rush']['PFR']==[1,2]
    else:
        assert [x for x in mismatch if x[2]=='raw/ledger']
        assert [x for x in mismatch if x[2]=='hits']
        if mutant=='swap_pfr_ids':
            # Aggregates survive this mutation: the exact membership must fail.
            assert not [x for x in mismatch if x[2]=='matrix/profile totals']

def test_raw_oracle_excludes_forced_nominal_call_after_large_dead_ante_refund():
    from audit.qa.raw_action_oracle import observation
    from tests.test_real_integrity import ante_refund_hand
    raw = (ante_refund_hand().replace('50/100(20)','50/100(95)')
           .replace('Hero: posts the ante 20','Hero: posts the ante 95')
           .replace('Uncalled bet (17)','Uncalled bet (92)'))
    assert observation(raw) == {}

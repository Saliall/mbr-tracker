"""Profile drilldown and replay presentation; no change to the statistic ledger."""
from contextlib import closing
import pytest
import store
from explorer import explore
from night_stats import detail
from tests.test_alpha8_stats import DELAY, OPEN_JAM, hu
from tests.test_hand_replay import replay
from tests.test_decision_state import archive, RUN


def test_compact_history_exact_holding_and_missed_opportunity(tmp_path):
    src=tmp_path/'hands.txt'
    src.write_text("\n".join([hu(OPEN_JAM,40,ident=875),hu(DELAY,80,ident=876)]),encoding='utf8')
    with closing(store.connect(':memory:')) as c:
        assert store.import_paths(c,[src])==({'final':2},[])
        scope=dict(stage='final',chosen=['BTN/SB'],profile_depth='under10',popup_scope={'holding':'AA'})
        assert detail(c,{**scope,'stat':'Open push'})['classes']['AA']['opportunities']==2
        q={**scope,'page':True,'stat':'Open push','compact_history':True}
        hit=explore(c,{**q,'stat_outcome':'hits'})
        miss=explore(c,{**q,'stat_outcome':'missed'})
        all_rows=explore(c,{**q,'stat_outcome':'opportunities'})
        assert [x['id'] for x in hit['rows']]==['BR875']
        assert [x['id'] for x in miss['rows']]==['BR876']
        assert all_rows['count']==2
        assert hit['rows'][0]['actions']
        assert hit['rows'][0]['roster']['Hero']=='BTN/SB'
        assert explore(c,{**q,'chosen':['BB'],'stat_outcome':'hits'})['count']==0
        with pytest.raises(ValueError):
            explore(c,{**q,'stat_outcome':'invented'})


def test_multiway_short_call_odds_exclude_the_entire_side_pot():
    raw=archive({'Hero':100,'S':200,'B':200},
                f'Hero: calls 20\nS: raises 180 to 200 and is all-in\nB: calls 180 and is all-in\nHero: calls 80 and is all-in\n{RUN}',
                500).replace('Hero collected 500 from pot','Hero collected 300 from pot\nS collected 200 from pot')
    data=replay(raw)
    assert data['level']==7
    f=next(f for f in data['frames'] if f.get('decision',{}).get('call')==80)
    assert f['pot']==420
    assert f['decision']['odds']==pytest.approx(80/300)
    assert f['decision']['eligible_pot']==300
    assert 'decision' not in data['frames'][-1]

"""Contradictory placement is recorded evidence, not a verified finish for aggregation."""
from contextlib import closing
from decimal import Decimal

import pytest
from core import TournamentFinish
from explorer import explore
from store import connect, retain_finishes
from tests.test_alpha18_final_start import load


@pytest.mark.parametrize('place,expected',[(1,1),(6,6),(7,None),(11,None)])
def test_observed_roster_vetoes_impossible_finish_on_both_surfaces(tmp_path,place,expected):
    with closing(connect(':memory:')) as c:
        load(c,tmp_path/'sample.txt',6)
        retain_finishes(c,{'1':TournamentFinish(Decimal('1'),'2026/01/01 00:00:00',18,place)})
        data=explore(c,{'transitions':True});s=explore(c,{'session_id':'1','session_detail':True})
        for metrics in (data['metrics'],s['outcomes']):
            assert metrics['mean_place']==expected
            assert metrics['placements_n']==int(expected is not None)
            if expected is None:assert metrics['top3_rate'] is None
        row=data['items'][0];assert row.get('place')==expected
        assert data['placements']==({expected:1} if expected else {})
        if expected is None:
            assert row['reported_place']==place and row['reason']=='Final roster conflicts with finish'
            assert row['outcome']=='Final' and row['status']=='Incomplete'
            assert data['metrics']['carry'] is None


def test_later_roster_also_constrains_finish(tmp_path):
    from store import import_paths
    from tests.test_final_tables import history
    with closing(connect(':memory:')) as c:
        load(c,tmp_path/'sample.txt',8)
        # The first Final has eight actual deals and would permit 7th, but
        # Hero is subsequently dealt into a three-player Final in this same ID.
        late=history([('Hero',1000),('P1',8000),('P2',9000)],'Hero: folds\nP1: folds',30,
                     winner='P2',ident=3,button=1).replace('00:00:00','00:03:00')
        path=tmp_path/'later.txt';path.write_text(late)
        assert not import_paths(c,[path])[1]
        retain_finishes(c,{'1':TournamentFinish(Decimal('1'),'2026/01/01 00:00:00',18,7)})
        row=explore(c,{'transitions':True})['items'][0];assert row['reported_place']==7 and 'place' not in row
        assert explore(c,{'session_id':'1','session_detail':True})['outcomes']['placements_n']==0

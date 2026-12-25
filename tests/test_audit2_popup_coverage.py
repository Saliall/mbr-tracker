"""Independent signed-chip examples; legacy sources can have unavailable net values."""
from contextlib import closing

import pytest
from explorer import explore
from store import connect
from tests.test_alpha16_stacks import insert


@pytest.mark.parametrize('bucket,folded,wtsd', [('showdown',0,1),('non_showdown',1,0),('unknown',0,None)])
def test_incomplete_amount_is_not_a_complete_bucket_subtotal(bucket,folded,wtsd):
    with closing(connect(':memory:')) as c:
        for i,net in enumerate([20,None,-20],1):
            insert(c,i,'BB',200,20,net,net,folded,wtsd)
        q=dict(stage='rush',popup_results=True,popup_group='total')
        rows=explore(c,q)['rows']['total']
        assert rows[bucket+'_hands']==3
        assert rows[bucket] is None, 'two known values cancel; a third unknown cannot be treated as zero'
        c.execute('UPDATE hands SET net=0 WHERE id=\'BR2\'')
        assert explore(c,q)['rows']['total'][bucket] == 0

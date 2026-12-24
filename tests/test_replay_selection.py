"""Selection pages carry summaries, never complete histories."""
from contextlib import closing
import json

import store
from explorer import explore


def test_replay_explicit_page_preserves_order_duplicates_and_metadata():
    with closing(store.connect(":memory:")) as c:
        for i in range(3):
            c.execute("""INSERT INTO hands(id,tournament,stage,played,bb,net,ev,raw,digest,buyin,board)
            VALUES(?,1,'final','2026/01/01',20,?,10,'history not to be returned','x','1',?)""",
                      (f'BR{i}', i*5, json.dumps(['As','Kd','Qh'])))
            c.execute("INSERT INTO players(hand_id,name,position,cards) VALUES(?,'Hero','SB',?)",
                      (f'BR{i}', json.dumps(['2c','3s'])))
        order=['BR2','BR0','BR2','BR1']
        page=explore(c,{'replay_ids':order})
        assert [x['id'] for x in page['rows']]==order
        assert [x['net'] for x in page['rows']]==[10,0,10,5]
        for x in page['rows']:
            assert x['board']==['As','Kd','Qh'] and x['cards']==['2c','3s']
            assert x['position']=='SB' and x['bb']==20
            assert 'raw' not in x and 'actions' not in x and 'roster' not in x
        missing=explore(c,{'replay_ids':['BR2','BR999999','BR1']})['rows']
        assert len(missing)==3 and missing[1] is None

from contextlib import closing
import json
import pytest
from explorer import explore
from store import connect,import_paths
from tests.fixtures import allin,walk


def insert(c,i,pos,stack,bb,net,ev,folded,wtsd=None,opp=None,stage='rush',actions=None,board='[]',coverage='adjusted'):
    ident=f'BR{i}'
    c.execute('INSERT INTO hands(id,tournament,stage,played,bb,raw,digest,board,actions,net,ev,ev_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
              (ident,'1',stage,f'2026/01/01 00:00:{i:02d}',bb,'',str(i),board,json.dumps(actions or [[0,'Hero','folds',0]]),net,ev,coverage))
    c.execute('INSERT INTO players(hand_id,name,position,stack,effective_bb,paid,won,folded) VALUES(?,?,?,?,?,?,?,?)',(ident,'Hero',pos,stack,999,1,1,folded))
    for name,p,s in opp or [('V','BB',200)]:
        c.execute('INSERT INTO players(hand_id,name,position,stack,paid,won,folded) VALUES(?,?,?,?,?,?,?)',(ident,name,p,s,1,1,0))
    if wtsd is not None:c.execute('INSERT INTO stats VALUES(?,?,?,?,?)',(ident,'Hero','WTSD',wtsd,1))
    c.execute('INSERT INTO stats VALUES(?,?,?,?,?)',(ident,'Hero','VPIP',i%2,1))


def config(**kw):return dict(basis='hero',edges=[5,10,15,20],**kw)

def report(c,spec=None,mode='stacks',**f):return explore(c,dict(stage='rush',stack_report=dict(spec=spec or config(),mode=mode),**f))

def select(c,spec,cells,**f):return explore(c,dict(stage='rush',stack_filter=dict(spec=spec,cells=cells),page=True,**f))

def test_boundaries_unknown_and_weighted_totals():
    with closing(connect(':memory:')) as c:
        insert(c,1,'BTN',99,20,20,10,0,1);insert(c,2,'BTN',100,20,-40,-20,1,0)
        insert(c,3,'BB',200,20,60,30,1,0);insert(c,4,'BB',300,20,0,0,0,None)
        insert(c,5,'BTN',None,20,-20,-20,1,0);insert(c,6,'BB',400,20,80,40,0,1)
        d=report(c);rows={r['band']:r for r in d['rows']};assert {k:v['n'] for k,v in rows.items()}=={-1:1,0:1,1:1,2:1,3:1,4:1}
        t=d['total'];assert t['n']==6;assert t['net_bb']==5;assert t['rate']==pytest.approx(500/6)
        assert t['ev_bb']==2;assert t['adjusted']==pytest.approx(200/6)
        assert t['showdown_bb']==5 and t['non_showdown_bb']==0 and t['unknown_bb']==0
        assert rows[3]['unknown_n']==1;assert sum(r['n'] for r in rows.values())==6
        assert select(c,config(),[{'band':1}])['count']==1
        assert select(c,config(),[{'band':-1}])['rows'][0]['id']=='BR5'
        d=report(c,mode='cross');assert sum(r['n'] for r in d['rows'])==6
        q=select(c,config(),[{'band':1,'position':'BTN'},{'band':2,'position':'BB'}]);assert {r['id'] for r in q['rows']}=={'BR2','BR3'}
        q=select(c,config(),[{'band':1,'position':'BB'},{'band':2,'position':'BTN'}]);assert q['count']==0


def test_effective_unique_role_and_same_position():
    with closing(connect(':memory:')) as c:
        insert(c,1,'Hero',400,20,20,20,1,0,opp=[('V','BTN',100),('W','CO',300)],actions=[[0,'V','raises',40],[0,'W','calls',40],[0,'Hero','folds',0]])
        insert(c,2,'BB',400,20,20,20,1,0,opp=[('V','BTN',100),('W','CO',300)],actions=[[0,'Hero','raises',40],[0,'V','calls',40],[0,'W','calls',40]])
        insert(c,3,'SB',400,20,20,20,1,0,opp=[('V','BB',200)],actions=[[0,'V','raises',40],[0,'Hero','folds',0]])
        q=dict(basis='opponent',role='open',edges=[5,10,15,20]);assert select(c,q,[{'band':1}])['rows'][0]['id']=='BR1'
        assert select(c,q,[{'band':2}])['rows'][0]['id']=='BR3'
        q=dict(basis='opponent',role='call',edges=[5,10,15,20]);assert select(c,q,[{'band':-3}])['count']==1
        assert select(c,q,[{'band':-1}])['count']==0
        d=report(c,q);assert d['excluded']==1 and d['all_hands']==3 and d['total']['n']==2
        assert select(c,q,[])['count']==2
        q['position']='CO';assert {r['id'] for r in select(c,q,[{'band':3}])['rows']}=={'BR1','BR2'}
        q=dict(basis='opponent',role='sole',edges=[5,10,15,20]);assert select(c,q,[{'band':2}])['rows'][0]['id']=='BR3'
        assert select(c,q,[{'band':-3}])['count']==2


def test_graph_scope_and_filters_consistent(tmp_path):
    with closing(connect(':memory:')) as c:
        source=tmp_path/'hands.txt';source.write_text(allin(1)+'\n'+walk(2));assert not import_paths(c,[source])[1]
        spec=config();d=report(c,spec); assert sum(r['n'] for r in d['rows'])==2
        for row in d['rows']:
            scope=dict(spec=spec,cells=[dict(band=row['band'])]);f=dict(stage='rush',stack_filter=scope)
            history=explore(c,dict(f,page=True));graph=explore(c,dict(f,graph_only=True,breakdown=True));assert history['count']==graph['n']==row['n']
            assert graph['graph'][-1][1]==pytest.approx(row['net_bb']);assert graph['graph'][-1][2]==pytest.approx(row['ev_bb'])
        all_graph=explore(c,dict(stage='rush',stack_compare=spec,graph_only=True,breakdown=False));assert all_graph['n']==2
        assert sum(v[-1] for v in all_graph['lines'].values())==pytest.approx(all_graph['graph'][-1][1])


def test_validation_rejects_bad_edges_and_cells():
    with closing(connect(':memory:')) as c:
        for edges in ([5,5],[10,5],[0,10],[float('nan')],[],[True,5]):
            with pytest.raises(ValueError):report(c,dict(basis='hero',edges=edges))
        with pytest.raises(ValueError):select(c,config(),[{'band':42}])


def test_recent_comparison_has_exact_window_and_coverage():
    with closing(connect(':memory:')) as c:
        insert(c,1,'BTN',80,20,20,10,1,0,coverage='partial')
        insert(c,2,'BB',200,20,-40,-20,1,0)
        insert(c,3,'BTN',300,20,60,30,0,1)
        insert(c,4,'BB',400,40,-20,-10,1,0)
        for chips in (False,True):
            d=explore(c,dict(stage='rush',graph_only=True,breakdown=True,stack_compare=config(),graph_range=-50,chips=chips))
            assert d['n']==2 and d['graph'][0]==[0,0,0]
            assert d['graph'][-1][1]==pytest.approx(40 if chips else 2.5)
            assert d['graph'][-1][2]==pytest.approx(20 if chips else 1.25)
            assert d['summary']['unresolved']==0
            assert d['summary']['chips']==40 and d['summary']['ev']==20
            assert sum(v[-1] for v in d['lines'].values())==pytest.approx(d['graph'][-1][1])
            assert sum(d['line_counts'].values())==2
            assert sum(d['breakdown'][k][-1] for k in ('showdown','non_showdown','unknown'))==pytest.approx(d['graph'][-1][1])


def test_missing_net_and_blind_never_create_zero_rate():
    with closing(connect(':memory:')) as c:
        insert(c,1,'BTN',100,None,None,None,1,0,coverage='unresolved')
        d=report(c);assert d['rows'][0]['band']==-1 and d['total']['rate'] is None and d['total']['adjusted'] is None
        result=explore(c,dict(stage='rush',graph_only=True,stack_compare=config()))
        assert result['graph']==[] and result['summary']['bb100'] is None and result['summary']['evbb100'] is None
        assert result['summary']['unresolved']==1


def test_final_and_alpha15_scope_intersect():
    with closing(connect(':memory:')) as c:
        insert(c,1,'BTN',200,20,20,10,0,1,stage='final',opp=[('V','BB',100)],actions=[[0,'V','raises',40],[0,'Hero','calls',40]])
        insert(c,2,'BB',400,20,-20,-10,1,0,stage='final',opp=[('V','BTN',100),('W','CO',300)],actions=[[0,'V','raises',40],[0,'W','calls',40],[0,'Hero','folds',0]])
        spec=dict(basis='opponent',role='open',edges=[5,10,15]);tree=dict(v=1,kind='role',role='open',position='BB')
        f=dict(stage='final',research=dict(tree=tree),stack_filter=dict(spec=spec,cells=[dict(band=1,position='BTN')]))
        d=explore(c,dict(f,stack_report=dict(spec=spec,mode='cross')));assert d['total']['n']==1 and d['total']['counts']['VPIP']==[1,1]
        g=explore(c,dict(f,graph_only=True,breakdown=True));assert g['n']==1 and g['graph'][-1][1]==1
        assert explore(c,dict(f,page=True))['rows'][0]['id']=='BR1'
        d=explore(c,dict(f,stack_filter=dict(spec=spec,cells=[dict(band=1,position='BB')]),stack_report=dict(spec=spec,mode='cross')));assert d['total']['n']==0 and d['total']['rate'] is None


def test_position_table_profile_projection_matches_graph_weighted():
    with closing(connect(':memory:')) as c:
        insert(c,1,'BTN',100,20,20,10,1,0);insert(c,2,'BTN',200,40,120,40,0,1);insert(c,3,'BB',200,20,-40,-20,1,0)
        for chosen in ([],['BTN'],['BB']):
            base=explore(c,dict(stage='rush',chosen=chosen));new=explore(c,dict(stage='rush',chosen=chosen,profile_only=True))
            assert base['positions']==new['positions'] and base['stats']==new['stats']
            assert base['summary']['n']==new['summary']['n']
            for k in ('chips','ev','bb100','evbb100','unresolved'):assert base['summary'][k]==pytest.approx(new['summary'][k])

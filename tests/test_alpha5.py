from contextlib import closing

import pytest

import store
from explorer import explore
from night_archive import route
from tests.fixtures import walk
from tests.test_completion_math import four_seats
from tests.test_ux_import import early, changed_table, finished_summary


def test_candidate_selects_real_one_opponent_even_with_four_seats(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(four_seats(),encoding='utf-8')
    with closing(store.connect(tmp_path/'a.db')) as c:
        store.import_paths(c,[p])
        candidates=route(c,'night_candidates',{},database_id=1)
        row=candidates['rows'][0]
        assert row['street']=='river' and row['call']==39 and row['opponent']=='V'
        ctx=route(c,'night_context',{'hand':row['id']},database_id=1)
        supported=next(d for d in ctx['decisions'] if d['index']==row['index'])
        assert supported['player_count']==4 and supported['equity_reason'] is None
        assert ctx['decisions'][0]['equity_reason']


@pytest.mark.parametrize('reverse',[False,True])
def test_separated_pokercraft_import_survives_restart(tmp_path,reverse):
    h,s=tmp_path/'hands.txt',tmp_path/'summary.txt'
    h.write_text(early()+'\n'+changed_table(),encoding='utf-8')
    s.write_text(finished_summary(),encoding='utf-8')
    archives=[s,h] if reverse else [h,s]
    for path in archives:
        with closing(store.connect(tmp_path/'a.db')) as c:
            assert not store.import_paths(c,[path])[1]
    with closing(store.connect(tmp_path/'a.db')) as c:
        assert tuple(c.execute("select stage,net from hands where id='BR20'").fetchone())==('rush',-714)
        assert store.import_paths(c,[h,s])[0].get('duplicates')==2
        assert c.execute('select count(*) from hands').fetchone()[0]==2


@pytest.mark.parametrize('chips',[False,True])
@pytest.mark.parametrize('cut',[1000,5000,10000,-25,-50])
def test_graph_rebases_exact_filtered_tail_before_sampling(tmp_path,chips,cut):
    p=tmp_path/'hands.txt'
    p.write_text(walk(1),encoding='utf-8')
    with closing(store.connect(tmp_path/'a.db')) as c:
        store.import_paths(c,[p])
        hand=list(c.execute('select * from hands').fetchone())
        hero=list(c.execute("select * from players where name='Hero'").fetchone())
        with c:
            c.execute('delete from hands')
            for i in range(1,11004):
                raw=hand.copy()
                raw[0]=f'BR{i:05d}'
                raw[5]='1' if i%2 else '2'
                raw[7]=20 if i%3 else 40
                raw[12]=i%13-6
                raw[13]=raw[12]+3
                p0=hero.copy()
                p0[0]=raw[0]
                c.execute('insert into hands values('+','.join('?'*len(raw))+')',raw)
                c.execute('insert into players values('+','.join('?'*len(p0))+')',p0)
                c.execute("insert into stats values(?,'Hero','WTSD',?,1)",(raw[0],i%3==0))
        got=explore(c,dict(stage='rush',graph_only=True,breakdown=True,buyin='1',chips=chips,graph_range=cut))
        expected=[i for i in range(1,11004,2)]
        size=(-cut*len(expected)+99)//100 if cut<0 else min(cut,len(expected))
        tail=expected[-size:]
        net=[(i%13-6)/(1 if chips else 20 if i%3 else 40) for i in tail]
        ev=[(i%13-3)/(1 if chips else 20 if i%3 else 40) for i in tail]
        assert got['graph'][0]==[0,0,0]
        assert got['graph'][-1]==pytest.approx([size,sum(net),sum(ev)])
        assert got['breakdown']['showdown'][-1]==pytest.approx(sum(a for i,a in zip(tail,net) if i%3==0))
        assert got['breakdown']['non_showdown'][-1]==pytest.approx(sum(a for i,a in zip(tail,net) if i%3))


def test_carry_excludes_missing_final_stack_and_keeps_confirmed_rush_zero():
    from explorer import metrics
    data=[dict(outcome='Final',chips=1200,bb=12,share=15,rank=2,status='Probable start',history='End unverified',rush=10),
          dict(outcome='Final',status='Incomplete',history='End unverified',rush=3),
          dict(outcome='Bust',status='Confirmed bust',history='Bust observed',rush=4),
          dict(outcome=None,status='Incomplete',history='Unverified',rush=2)]
    m=metrics(data)
    assert (m['carry'],m['carry_n'],m['chips'],m['median_chips'])==(600,2,1200,1200)
    assert (m['finals'],m['terminal'],m['probable'])==(2,1,1)


def test_archive_filters_compose_before_pagination(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(four_seats(),encoding='utf-8')
    with closing(store.connect(tmp_path/'a.db')) as c:
        store.import_paths(c,[p])
        scope=dict(stage='final',page=True,hero_card='2c',street='river',action='calls',
                   pot_type='unraised',allin='yes',showdown='yes',seats=4)
        assert [x['id'] for x in explore(c,scope)['rows']]==['BR9']
        assert explore(c,dict(scope,action='checks'))['count']==0
        assert explore(c,dict(scope,hero_card='As'))['count']==0


def test_turn_and_river_barrels_need_prior_continuation_and_bet_opportunity():
    from core import parse
    from tests.test_decision_state import archive
    actions="""Hero: raises 20 to 40
V: calls 20
*** FLOP *** [2c 3s 4d]
V: checks
Hero: bets 20
V: calls 20
*** TURN *** [2c 3s 4d] [9c]
V: checks
Hero: bets 30
V: calls 30
*** RIVER *** [2c 3s 4d 9c] [Th]
V: checks
Hero: checks"""
    h=parse(archive({'Hero':200,'V':200},actions,180))
    assert h.hero.stats['Turn cbet']==(1,1)
    assert h.hero.stats['River cbet']==(0,1)
    assert h.players['V'].stats['Fold vs Turn cbet']==(0,1)
    assert h.hero.stats['Steal']==(1,1)
    assert h.players['V'].stats['Call vs Steal']==(1,1)
    without_previous=actions.replace('Hero: bets 30\nV: calls 30','Hero: checks')
    no_river=parse(archive({'Hero':200,'V':200},without_previous,120))
    assert 'River cbet' not in no_river.hero.stats


def test_final_roster_breakdown_records_dealt_seats_not_remaining_pot_players(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(four_seats(),encoding='utf-8')
    with closing(store.connect(tmp_path/'a.db')) as c:
        store.import_paths(c,[p])
        out=explore(c,dict(stage='final',roster_breakdown=True))
        assert len(out['rows'])==1 and out['rows'][0]['seats']==4
        assert out['rows'][0]['hands']==1


def test_alpha4_migration_preserves_recovered_rush_raw_and_financial_totals(tmp_path):
    p=tmp_path/'hands.txt'
    s=tmp_path/'summary.txt'
    p.write_text(early()+'\n'+changed_table()+'\n'+four_seats(),encoding='utf-8')
    s.write_text(finished_summary(),encoding='utf-8')
    target=tmp_path/'a.db'
    with closing(store.connect(target)) as c:
        assert not store.import_paths(c,[p,s])[1]
        baseline=[tuple(row) for row in c.execute('SELECT id,stage,raw,digest,net,ev,ev_status FROM hands ORDER BY id')]
        with c:
            c.execute('PRAGMA user_version=4')
            c.execute("DELETE FROM stats WHERE stat='Steal'")
    with closing(store.connect(target)) as c:
        assert c.execute('PRAGMA user_version').fetchone()[0]==store.ANALYSIS_VERSION
        assert [tuple(row) for row in c.execute('SELECT id,stage,raw,digest,net,ev,ev_status FROM hands ORDER BY id')]==baseline
        assert c.execute("SELECT COUNT(*) FROM stats WHERE stat='Steal'").fetchone()[0]>0

import json
import pytest
from strategy_lab import command, blank, model, UNIT


def test_study_roundtrip_and_stale_links(tmp_path):
    def run(action, **p):
        return command(tmp_path/'study.sqlite3',dict(action=action,**p))
    doc = blank()
    rid = run('new', name='Open')['created']
    cfg = dict(weights={rid:2}, folds={}, hands=['AKs'], count=20, rng=True, skipFolds=False)
    assert run('study_set',name='A',config=cfg)['sets'][0]['config']==cfg
    with pytest.raises(ValueError):
        run('study_set',name='A',config={**cfg,'count':0})
    assert run('study_index')['sets'][0]['config']==cfg
    meta = [doc['actions'],doc['context'].copy()]
    assert not run('study_bind',scope='btn',id=rid,metadata=meta,actions=['raise','allin'])['stale']
    assert run('study_link',scope='bb') is None
    doc['context']['hero']='BB'
    run('text_update',id=rid,text=json.dumps(doc))
    stale = run('study_link',scope='btn')
    assert stale['stale'] and stale['context'] == meta[1]
    with pytest.raises(ValueError):
        run('study_bind',scope='btn',id=rid,metadata=meta,actions=['raise'])
    data=dict(spots={rid:dict(name='Open',actions=doc['actions'],context={})},
              answers=[dict(id=rid,combo=model()['AKs'][0],hand='AKs',mix={'call':UNIT},roll=0,choice='raise')])
    key=run('study_finish',name='A',data=data)
    run('delete',kind='range',id=rid)
    assert run('study_link',scope='btn') is None
    assert run('study_session',id=key)==data
    data['answers'][0]['mix']['call']-=1
    with pytest.raises(ValueError):
        run('study_finish',name='A',data=data)
    assert run('study_index')['total']==1
    assert run('study_remove',name='A')['sets']==[]


def test_distance_excludes_retries_other_context_pure_and_other_rng(tmp_path):
    def run(action, **p):
        return command(tmp_path/'study.sqlite3',dict(action=action,**p))
    spot = dict(name='A',actions=blank()['actions'],context={'hero':'BTN'})
    row = dict(id='s',hand='AA',combo=model()['AA'][0],mix={'call':1,'raise':UNIT-1},roll=1,choice='raise')
    for retry,hero in [(True,'BTN'), (False,'CO'), (False,'BTN')]:
        run('study_finish', name='A', data=dict(
            retry=retry,spots={'s':{**spot,'context':{'hero':hero}}},
            answers=[row,dict(row,roll=None),dict(row,mix={'raise':UNIT})]))
    assert run('study_distance',id='s',spot=spot,rng=True)==[row]
    assert run('study_distance',id='s',spot=spot,rng=False)==[dict(row,roll=None)]

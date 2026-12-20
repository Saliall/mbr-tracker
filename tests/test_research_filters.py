from contextlib import closing

from explorer import explore
from night_stats import detail
from store import connect, import_paths
from tests.fixtures import allin, walk
from tests.test_decision_state import archive, FLOP


def test_research_scope_consistent_for_graphs_profiles_pages_and_stat_detail(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(allin(1)+'\n'+walk(2).replace('Dealt to Hero [As Ad]','Dealt to Hero [Kh Kd]'),encoding='utf-8')
    with closing(connect(':memory:')) as c:
        _,errors=import_paths(c,[p])
        assert not errors
        f=dict(stage='rush',research=dict(holding=['AA']))
        page=explore(c,dict(f,page=True))
        assert [x['id'] for x in page['rows']]==['BR1']
        assert explore(c,dict(f,graph_only=True,breakdown=True))['n']==1
        assert explore(c,dict(f,profile_only=True))['n']==1
        assert detail(c,dict(f,stat='PFR'))['seen']==1


def test_research_from_actions_street_and_relative_position(tmp_path):
    raw=archive({"Hero":200,"V":200},f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: bets 40\nV: folds\nUncalled bet (40) returned to Hero",40)
    p=tmp_path/'hands.txt'
    p.write_text(raw,encoding='utf-8')
    with closing(connect(':memory:')) as c:
        assert not import_paths(c,[p])[1]
        def hits(**research):
            return explore(c,dict(stage='final',research=research,page=True))['count']
        assert hits(post_street='flop',post_action='bets',relative='ip',opponent='BB')==1
        assert hits(post_street='flop',relative='oop')==0
        assert hits(post_street='river')==0
        assert hits(pre_event='limp',pots='unraised')==1
        assert hits(pre_event='fourbet')==0


def test_full_stack_shove_remains_a_hit_after_uncalled_return(tmp_path):
    raw=archive({"Hero":180,"V":100},
                "Hero: raises 160 to 180 and is all-in\nV: folds\nUncalled bet (160) returned to Hero",40)
    p=tmp_path/'hands.txt'
    p.write_text(raw,encoding='utf-8')
    with closing(connect(':memory:')) as c:
        _,errors=import_paths(c,[p])
        assert not errors
        f=dict(stage='final',research=dict(pre_event="push"),page=True)
        assert [x['id'] for x in explore(c,f)['rows']]==['BR9']
        assert not explore(c,{**f,'research':dict(pre_event='call_push')})['count']


def test_suited_offsuit_known_only_later_and_global_pagination(tmp_path):
    p=tmp_path/'hands.txt'
    a=walk(1).replace("Dealt to Hero [As Ad]","Dealt to Hero [Ks   As]")
    b=walk(2).replace("Dealt to Hero [As Ad]","Dealt to Hero [As Kd]")
    # This player did not receive a recorded deal line, only a public reveal.
    hidden=walk(3).replace("Dealt to Hero [As Ad]\n","").replace("Hero collected","Hero: shows [Qc Qd]\nHero collected")
    ordinary=[walk(i).replace("Dealt to Hero [As Ad]","Dealt to Hero [As Kd]") for i in range(4,120)]
    p.write_text("\n".join([a,b,hidden]+ordinary),encoding="utf-8")
    with closing(connect(':memory:')) as c:
        _,errors=import_paths(c,[p])
        assert not errors
        def page(holding,**other):
            return explore(c,dict(stage='rush',research=dict(holding=[holding]),page=True,**other))
        assert [x['id'] for x in page("AKs")['rows']]==["BR1"]
        assert page("QQ")['count']==0
        assert page("AKo",offset=100,sort="net")['count']==117
        assert len(page("AKo",offset=100,sort="net")['rows'])==17

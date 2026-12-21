"""Global posted-BB bounds retain old level presets and exact Leak Tracker scope."""
from contextlib import closing
import pytest
import store
from desktop import overview,snapshot
from explorer import explore
from night_stats import detail
from leak_tracker import normalize_source


def test_posted_blind_range_and_stage_choices(tmp_path):
    p=tmp_path/'hands.txt'
    # walk fixture BB=20; change only headers and scale all chip amounts via
    # a separate valid raw fixture constructed from the existing builder.
    from tests.test_decision_state import archive
    def raw(i,bb,stage):
        sb=bb//2
        return archive({'Hero':1000,'V':1000},'Hero: folds',sb+bb,
                       winner='V',size=9 if stage=='final' else 5,sb=sb,bb=bb).replace('#BR9:',f'#BR{i}:')
    p.write_text('\n'.join([raw(101,20,'rush'),raw(102,40,'rush'),raw(103,60,'final')]),encoding='utf8')
    with closing(store.connect(':memory:')) as c:
        counts,errors=store.import_paths(c,[p])
        assert not errors and counts=={'rush':2,'final':1}
        assert overview(c)['blind_sizes']=={'rush':[20,40],'final':[60]}
        q={'stage':'rush','bb_from':'20','bb_to':'20'}
        assert explore(c,{**q,'page':True})['count']==1
        assert explore(c,{'stage':'rush','bb_from':'20','bb_to':'40','profile_only':True})['n']==2
        assert explore(c,{'stage':'final','bb_from':'40','bb_to':'40','page':True})['count']==0
        assert snapshot(c,{'bb_from':'40','bb_to':'40'},ui_shell=True)['rows'][0]['bb']==40
        assert detail(c,{**q,'stat':'VPIP'})['seen']==1
        q['level']='7'
        assert explore(c,{**q,'page':True})['count']==1
        assert normalize_source({'stat':'VPIP','query':q,'expected':[0,1]})['query']==q
        assert explore(c,{'stage':'rush','level':'7','page':True})['count']==2
        assert explore(c,{'stage':'rush','bb_to':'20','page':True})['count']==1
        assert explore(c,{'stage':'rush','bb_from':'40','page':True})['count']==1
        for bad in [{'bb_from':'9.5'},{'bb_to':'-1'},{'bb_from':'40','bb_to':'20'}]:
            with pytest.raises(ValueError):explore(c,{'stage':'rush',**bad,'page':True})

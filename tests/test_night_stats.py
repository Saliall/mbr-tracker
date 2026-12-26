from contextlib import closing
from night_stats import activity
from store import connect,import_paths
from tests.test_night_analyzer import river

def test_postflop_activity_keeps_counts_and_denominators(tmp_path):
    p=tmp_path/"archive.txt"
    p.write_text(river(),encoding="utf-8")
    with closing(connect(":memory:")) as c:
        _,errors=import_paths(c,[p])
        assert not errors
        allrows=activity(c,{"stage":"final"})
        assert allrows["River"] == dict(aggressive=0,calls=1,actions=1,factor=0,share=0)
        assert allrows["Flop"]["factor"] is None
        empty=activity(c,{"stage":"rush"})
        assert empty["River"]["share"] is None


def test_physical_detail_uses_only_dealt_cards_and_same_opportunities(tmp_path):
    from night_stats import detail
    from tools.ui_layout_fixture import build_alpha242
    p = tmp_path / 'fixture.txt'
    build_alpha242(p)
    with closing(connect(':memory:')) as c:
        _, errors = import_paths(c, [p])
        assert not errors
        f = dict(stage='rush', stat='RFI', popup_scope={'position':'UTG'})
        basic = detail(c, f)
        extra = detail(c, dict(f, physical=True))
        physical = extra.pop('physical')
        assert basic == extra
        assert physical['KhAh'] == [1, 1]
        assert physical['KcAc'] == [0, 1]
        assert sum(o for h,o in physical.values()) == basic['known_opps']
        assert sum(h for h,o in physical.values()) == basic['known_hits']
        assert not detail(c, dict(f, physical=True, seats=2))['physical']

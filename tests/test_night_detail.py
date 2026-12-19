from contextlib import closing
from night_stats import detail
from store import connect,import_paths
from tests.fixtures import allin


def test_stat_card_mass_excludes_hero_revealed_only_on_showdown(tmp_path):
    p=tmp_path/"archive.txt"
    a=allin(1)
    b=allin(2).replace("Dealt to Hero [As Ad]","Dealt to Hero")
    p.write_text(a+"\n"+b,encoding="utf-8")
    with closing(connect(":memory:")) as c:
        _,errors=import_paths(c,[p])
        assert not errors
        d=detail(c,{"stage":"rush","stat":"3bet"})
        assert (d["hits"],d["opportunities"],d["known_opps"])==(2,2,1)
        assert d["classes"]["AA"]==dict(hits=1,opportunities=1,hands=1)
        assert "KK" not in d["classes"]
        assert detail(c,{"stage":"final","stat":"3bet"})["known_opps"]==0

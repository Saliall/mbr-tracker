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

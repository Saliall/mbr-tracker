from contextlib import closing
import pytest
from explorer import explore
from store import connect,import_paths
from tests.fixtures import walk,allin

@pytest.mark.parametrize("chips",[False,True])
def test_graph_parts_sum_and_unknown_is_not_relabelled(tmp_path,chips):
    p=tmp_path/"archive.txt"
    p.write_text(allin(8)+"\n"+walk(9),encoding="utf-8")
    with closing(connect(":memory:")) as c:
        _,errors=import_paths(c,[p])
        assert not errors
        graph=explore(c,{"stage":"rush","chips":chips,"breakdown":True})
        b=graph["breakdown"]
        assert b["counts"]==dict(showdown=1,non_showdown=1,unknown=0)
        assert [sum(values) for values in zip(b["showdown"],b["non_showdown"],b["unknown"])]==pytest.approx([p[1] for p in graph["graph"]])
        c.execute("DELETE FROM stats WHERE hand_id='BR8' AND name='Hero' AND stat='WTSD'")
        d=explore(c,{"stage":"rush","chips":chips,"breakdown":True})["breakdown"]
        assert d["counts"]["unknown"]==1

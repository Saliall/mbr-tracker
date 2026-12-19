"""Global pagination must be ranked by SQL, not by the visible rows."""
from contextlib import closing

import pytest

from explorer import explore
import store
from tests.fixtures import walk


def test_sort_all_rows_then_paginate_with_numeric_values(tmp_path):
    p=tmp_path/"archive.txt"
    p.write_text("\n".join(walk(i,sb=i,bb=i*3,ante=i%9) for i in range(1,223)),encoding="utf-8")
    with closing(store.connect(tmp_path/"tracker.db")) as c:
        assert store.import_paths(c,[p])[0]=={"rush":222}
        def fetch(sort,descending,offset,chips=True):
            return explore(c,dict(stage="rush",page=True,sort=sort,descending=descending,offset=offset,chips=chips))
        rows=[r for off in (0,100,200) for r in fetch("net",True,off)["rows"]]
        assert len(rows)==len({r["id"] for r in rows})==222
        assert [r["net"] for r in rows]==sorted((r["net"] for r in rows),reverse=True)
        assert all(r["cards"]==["As","Ad"] and r["board"]==[] for r in rows)
        bb=fetch("net",True,0,False)["rows"]
        assert [r["net"]/r["bb"] for r in bb]==sorted((r["net"]/r["bb"] for r in bb),reverse=True)
        with c:
            c.execute("UPDATE hands SET ev=NULL WHERE id='BR1'")
        assert fetch("ev",False,200)["rows"][-1]["id"]=="BR1"
        with pytest.raises(ValueError,match="sort"):
            fetch("net; DROP TABLE hands",True,0)

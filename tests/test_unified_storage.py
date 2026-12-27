"""Independent storage checks. Only synthetic sessions and strategies."""
from contextlib import closing
import sqlite3
import json
import pytest
from strategy_lab import blank, model, command
from scripts.bench_unified_history import LEGACY
from range_library import SCHEMA

SPOT = dict(actions=blank()["actions"],context={"hero":"CO","stack":"10"},name="S")
def sample(i):
    return dict(id="s",hand="AA",combo=model()["AA"][0],mix={"raise":75000000,"call":25000000},
                roll=i,choice="call")
def study(db,a,**p):
    return command(db,dict(action=a,**p))

def test_indexed_distance_exact_identity_order_limit_and_legacy(tmp_path):
    db=tmp_path/"study.db"
    with closing(sqlite3.connect(db)) as c,c:
        c.executescript(SCHEMA+LEGACY)
        for sid in range(20):
            rows=[sample(sid*100+j) for j in range(100)]
            rev_context={"stack":"10","hero":"CO"}
            spot=dict(SPOT,context=rev_context if sid!=5 else {"hero":"BTN"})
            data=dict(spots={"s":spot},answers=rows,retry=sid==13)
            c.execute("insert into training_log_v1(id,name,count,data) values(?,?,?,?)",
                      (str(sid),"S",100,json.dumps(data)))
    expected=[n for n in range(1999,-1,-1) if n//100 not in (5,13)][:1000]
    for _ in range(2):
        result=study(db,"study_distance",id="s",spot=SPOT,rng=True)
        assert [r["roll"] for r in result]==expected
        assert study(db,"study_index")["total"]==20
        assert not study(db,"study_distance",id="s",spot=SPOT,rng=False)

def test_reader_does_not_wait_on_reserved_writer(tmp_path,monkeypatch):
    db=tmp_path/"study.db"
    study(db,"study_index")
    conn=sqlite3.connect
    with closing(conn(db)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        monkeypatch.setattr(sqlite3,"connect",lambda path:conn(path,timeout=0))
        assert study(db,"study_index")["total"]==0
        assert study(db,"list")["ranges"]==[]

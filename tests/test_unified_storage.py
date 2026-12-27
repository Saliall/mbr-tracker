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

def test_index_failure_is_atomic_and_derived_rows_are_lookup(tmp_path):
    db=tmp_path/"study.db"
    study(db,"study_index")
    with closing(sqlite3.connect(db)) as c,c:
        c.execute("""create trigger forced before insert on training_candidates_v1
                     begin select raise(abort,'simulated interruption'); end""")
    data=dict(spots={"s":SPOT},answers=[sample(7)])
    with pytest.raises(sqlite3.IntegrityError,match="simulated interruption"):
        study(db,"study_finish",name="R",data=data)
    assert study(db,"study_index")["total"]==0
    with closing(sqlite3.connect(db)) as c,c:
        c.execute("drop trigger forced")
    key=study(db,"study_finish",name="R",data=data)
    assert study(db,"study_session",id=key)==data
    from training_store import DISTANCE_SQL,fingerprint
    with closing(sqlite3.connect(db)) as c:
        plan=c.execute("EXPLAIN QUERY PLAN "+DISTANCE_SQL,("s",True,fingerprint(SPOT))).fetchall()
        assert any("SEARCH k USING INDEX training_candidates_lookup_v1" in p[3] for p in plan)
        assert not any("TEMP B-TREE" in p[3] for p in plan)
        assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
        assert c.execute("PRAGMA foreign_key_check").fetchall()==[]

def test_staged_snapshot_is_complete_or_invisible(tmp_path):
    db=tmp_path/"study.db"
    ids=[f"{i:032x}" for i in range(200)]
    spots={k:dict(SPOT,context={"a":"♠"*2000,"b":"я"*2000,"c":"中"*2000}) for k in ids}
    rows=[dict(sample(i),id=k) for i,k in enumerate(ids)]
    token="a"*32
    study(db,"study_stage",token=token,part=1,spots={k:spots[k] for k in ids[100:]})
    with pytest.raises(ValueError):
        study(db,"study_finish",name="R",token=token,parts=2,data=dict(answers=rows))
    assert study(db,"study_index")["total"]==0
    study(db,"study_stage",token=token,part=0,spots={k:spots[k] for k in ids[:100]})
    with pytest.raises(ValueError):
        study(db,"study_finish",name="R",token=token,parts=2,data=dict(answers=[]))
    assert study(db,"study_index")["total"]==0
    key=study(db,"study_finish",name="R",token=token,parts=2,data=dict(answers=rows))
    assert study(db,"study_session",id=key)==dict(answers=rows,spots=spots)
    with closing(sqlite3.connect(db)) as c:
        assert c.execute("SELECT COUNT(*) FROM training_stage_v1").fetchone()==(0,)
        assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)

def test_legacy_client_append_after_upgrade(tmp_path):
    db=tmp_path/"study.db"
    def data(i):return dict(spots={"s":SPOT},answers=[sample(i)])
    new=lambda i:study(db,"study_finish",name="R",data=data(i))
    def old(i):
        with closing(sqlite3.connect(db)) as c,c:
            c.execute("insert into training_log_v1(id,name,count,data) values(?,?,?,?)",
                      (str(i),"R",1,json.dumps(data(i))))
    new(0);old(1)
    fetch=lambda:[r["roll"] for r in study(db,"study_distance",id="s",spot=SPOT,rng=True)]
    assert fetch()==[1,0]
    old(2);old(3);new(4)
    assert fetch()==[4,3,2,1,0]

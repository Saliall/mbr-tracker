from contextlib import closing
from datetime import datetime
import sqlite3

from explorer import explore
from store import connect,import_paths
from tests.test_alpha8_stats import hu, OPEN_JAM, DELAY

def add(c, tmp_path, ident, stamp, body=OPEN_JAM, pot=40, stage="final"):
    p=tmp_path/f"{ident}.txt"
    p.write_text(hu(body,pot,ident=ident,stage=stage).replace("2026/01/01 00:00:00",stamp))
    assert not import_paths(c,[p])[1]

def test_goal_freezes_counts_scope_and_played_cutoff(tmp_path, monkeypatch):
    from leak_tracker import command
    with closing(connect(':memory:')) as c, closing(sqlite3.connect(tmp_path/'catalog.sqlite')) as catalog:
        catalog.row_factory=sqlite3.Row
        add(c,tmp_path,1,"2026/01/01 00:00:00")
        add(c,tmp_path,2,"2026/01/02 00:00:00",DELAY,80)
        source=dict(stat="Open push",query=dict(stage="final",chosen=["BTN/SB"],date_from="2026/01/01",date_to="2026/01/03"),expected=[1,2])
        db={"id":1,"path":str(tmp_path/"one.sqlite")}
        now=lambda:datetime(2026,1,3,12)
        preview=command(c,catalog,db,dict(action="preview",database_id=1,source=source),now=now)
        assert preview["baseline"]["hits"]==1 and preview["baseline"]["opps"]==2
        goal=command(c,catalog,db,dict(action="create",database_id=1,source=source,preview=preview,config=dict(name="Push",comment="note",direction="increase",target=60,pinned=True)),now=now)
        catalog.commit()
        add(c,tmp_path,3,"2026/01/02 12:00:00")
        add(c,tmp_path,4,"2026/01/04 00:00:00")
        add(c,tmp_path,5,"2026/01/05 00:00:00",DELAY,80)
        add(c,tmp_path,6,"2026/01/05 01:00:00",stage="rush")
        r=command(c,catalog,db,dict(action="detail",database_id=1,id=goal["id"],mode="since"),now=now)
        assert r["baseline"]["hits"]==1 and r["baseline"]["opps"]==2
        assert r["current"]["hits"]==1 and r["current"]["opps"]==2
        assert r["current"]["hands"]==2
        assert [x["opps"] for x in r["points"]]==[1,1]
        assert {x["id"] for x in explore(c,{**r["history"],"page":True})["rows"]}=={"BR4","BR5"}
        custom=command(c,catalog,db,dict(action="detail",database_id=1,id=goal["id"],mode="custom",date_from="2026-01-02",date_to="2026-01-04"))
        assert custom["current"]["opps"]==1 and custom["current"]["hits"]==1
        other={"id":2,"path":str(tmp_path/"two.sqlite")}
        assert command(c,catalog,other,dict(action="list",database_id=2))==[]
        changed=command(c,catalog,db,dict(action="edit",database_id=1,id=goal["id"],config=dict(name="Push2",direction="range",low=40,high=70,pinned=False,comment="x")))
        assert changed["baseline"]==goal["baseline"]
        archived=command(c,catalog,db,dict(action="archive",database_id=1,id=goal["id"]),now=lambda:datetime(2026,1,6))
        assert archived["archived_at"]
        restored=command(c,catalog,db,dict(action="restore",database_id=1,id=goal["id"]))
        assert not restored["archived_at"]
        catalog.commit()
    with closing(sqlite3.connect(tmp_path/'catalog.sqlite')) as catalog:
        catalog.row_factory=sqlite3.Row
        with closing(connect(':memory:')) as c:
            assert command(c,catalog,db,dict(action="list",database_id=1))[0]["name"]=="Push2"


def test_exact_contexts_and_derived_counts(tmp_path):
    from leak_tracker import counts, normalize_source, derived_rules
    from tests.test_alpha17_cbet import hand,FLOP,TURN
    from store import import_paths
    # Hero raises first from BB, bets exactly a third of pot and gets call.
    a=hand(101,f"V: calls 10\nHero: raises 20 to 40\nV: calls 20\n{FLOP}\nHero: bets 30\nV: calls 30\n{TURN}\nHero: bets 75\nV: folds\nUncalled bet (75) returned to Hero",150,ante=5)
    b=hand(102,f"V: calls 10\nHero: raises 20 to 40\nV: calls 20\n{FLOP}\nHero: checks\nV: bets 30\nHero: folds\nUncalled bet (30) returned to V",90,winner="V",ante=5)
    f=tmp_path/"h.txt";f.write_text(a+"\n"+b)
    with closing(connect(':memory:')) as c:
        assert not import_paths(c,[f])[1]
        q=dict(stage="final",chosen=["BB"],stack_filter={"spec":{"basis":"hero","edges":[10,20]},"cells":[{"band":1}]})
        spec=dict(mode="hero",street=1,relative="oop",players="hu")
        rows=explore(c,{**q,"cbet_analysis":spec})["rows"]
        for metric,band,expected in [("frequency","total",[1,2]),("distribution","third",[1,1]),("call","third",[1,1]),("fold","third",[0,1])]:
            s=normalize_source(dict(stat=f"continuation.hero.{metric}",query=q,expected=expected,derived={"spec":spec,"metric":metric,"band":band}))
            current,points=counts(c,s,q,interval="day")
            assert [current["hits"],current["opps"]]==expected
            assert sum(p["opps"] for p in points)==expected[1]
            from cbet_stats import register
            register(c)
            _,den=derived_rules(s["derived"])
            assert explore(c,{**q,"cbet_filter":den,"page":True})["count"]==current["eligible_hands"]
        assert rows["total"]["opportunities"]==2
        ledger=explore(c,{**q,"profile_only":True})["stats"]
        s=normalize_source(dict(stat="Flop cbet",query=q,expected=ledger["Flop cbet"]))
        assert [counts(c,s,q)[0][k] for k in ("hits","opps")]==ledger["Flop cbet"]


def test_last_n_limits_stage_before_context_and_ties(tmp_path):
    from leak_tracker import detail, FORMAT,SEMANTIC
    from store import ANALYSIS_VERSION
    with closing(connect(':memory:')) as c:
        # Seed minimum ledger rows only; no math/import. 5002 chronological
        # records tied at same second, so stable hand ID is the tie-break.
        for i in range(5002):
            ident=f"BR{i:05}"
            c.execute("INSERT INTO hands(id,tournament,stage,played,bb,raw,digest,board,actions,net,ev,ev_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(ident,"T","rush","2026/01/04 00:00:00",20,"",ident,"[]","[]",0,0,"actual"))
            c.execute("INSERT INTO players(hand_id,name,position,stack,effective_bb,paid,won,folded) VALUES(?,?,?,?,?,?,?,?)",(ident,"Hero","BTN" if i in (0,1,2,5001) else "BB",100,5,0,0,0))
            c.execute("INSERT INTO stats VALUES(?,?,?,?,?)",(ident,"Hero","VPIP",i%2,1))
        s=dict(stat="VPIP",query=dict(stage="rush",chosen=["BTN"]),expected=[0,0])
        g=dict(id="g",compatible=True,format=FORMAT,semantic=SEMANTIC,analysis=ANALYSIS_VERSION,source=s,baseline={"hits":0,"opps":0,"value":None},cutoff="2026/01/03 00:00:00",archived_at=None)
        r=detail(c,g,dict(mode="5000"))
        assert r["window"]["n"]==5000
        assert r["current"]["opps"]==2 and r["current"]["hits"]==1
        assert {r["id"] for r in explore(c,{**r["history"],"page":True})["rows"]}=={"BR00002","BR05001"}


def test_incompatible_and_zero_sample_information(tmp_path):
    from leak_tracker import command,information
    with closing(connect(':memory:')) as c, closing(sqlite3.connect(':memory:')) as cat:
        cat.row_factory=sqlite3.Row
        db={"id":1,"path":"one"}
        source=dict(stat="4bet",query={"stage":"rush"},expected=[0,0])
        p=command(c,cat,db,dict(action="preview",database_id=1,source=source))
        g=command(c,cat,db,dict(action="create",database_id=1,source=source,preview=p,config=dict(name="4bet",direction="observe")))
        r=command(c,cat,db,dict(action="detail",database_id=1,id=g["id"]))
        assert r["current"]["value"] is None and r["delta"] is None and r["information"]["level"]=="none"
        cat.execute("UPDATE leak_goals SET semantic='future'")
        assert command(c,cat,db,dict(action="detail",database_id=1,id=g["id"]))["incompatible"]
        assert information(dict(hits=5,opps=10,value=50),dict(hits=6,opps=10,value=60))["level"] in ("limited","early")
        assert information(dict(hits=500,opps=1000,value=50),dict(hits=600,opps=1000,value=60))["level"]=="clearer"


def test_desktop_catalog_identity_and_pinned_cache(tmp_path,monkeypatch):
    from desktop import run
    from archive_cache import ArchiveCache
    from database_manager import session
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    db=run("status",{})["database_id"]
    # Initialize and import two tiny hands through the established catalogue.
    with session() as manager, closing(manager.connect()) as c:
        add(c,tmp_path,423,"2026/01/01 00:00:00")
    scope=dict(stage="final",chosen=["BTN/SB"])
    for stat,hits,opps in [("VPIP",1,1),("PFR",1,1),("Open push",1,1),("RFI",1,1),("Cold call",0,0)]:
        s=dict(stat=stat,query=scope,expected=[hits,opps])
        pre=run("leak",dict(action="preview",database_id=db,source=s))
        run("leak",dict(action="create",database_id=db,source=s,preview=pre,config=dict(name=stat,pinned=True,direction="observe")))
    cache=ArchiveCache()
    try:
        req=dict(action="pinned",database_id=db)
        a=run("leak",req,archive_cache=cache);assert a["total"]==5 and len(a["rows"])==4
        b=run("leak",req,archive_cache=cache);assert a==b and cache.hits==4
        assert len(run("leak",{**req,"offset":4},archive_cache=cache)["rows"])==1
        with session() as manager:
            with closing(manager.connect()) as c:
                add(c,tmp_path,424,"2027/01/01 00:00:00")
        after=run("leak",req,archive_cache=cache)
        assert any(g["current"]["opps"]>0 for g in after["rows"])
        assert all(g["baseline"]["hands"]==1 for g in after["rows"])
        with session() as manager:
            other=manager.create("other")
            # manager.create returns id; switch using existing active operation
            manager.db.execute("UPDATE files SET active=CASE WHEN id=? THEN 1 ELSE 0 END",(other,))
        actual=run("status",{})["database_id"]
        assert actual!=db and run("leak",dict(action="list",database_id=actual))==[]
    finally:cache.close()

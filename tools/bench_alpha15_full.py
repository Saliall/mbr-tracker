"""Reproducible paired backend import/query benchmark using varied synthetic histories.

Generate one deterministic archive, split into cumulative increments, use the
same bytes and query definitions on both releases. New predicates are measured
on the candidate only; equivalent legacy predicates provide output oracles.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import threading
import time
import zipfile


def generate(root,n):
    from tools.equity_import_bench import generate as generate_archive
    root.mkdir(parents=True,exist_ok=True)
    full=root/"full.zip"
    generate_archive(full,n,.1)
    cuts=[x for x in (50000,100000,500000) if x<=n]
    if n not in cuts:cuts.append(n)
    previous=0
    with zipfile.ZipFile(full) as z:
        for cut in cuts:
            with zipfile.ZipFile(root/f"next-{cut}.zip","w",zipfile.ZIP_DEFLATED) as out:
                for name in z.namelist():
                    first=int(Path(name).stem)
                    if previous<first<=cut:
                        out.writestr(name,z.read(name))
            previous=cut
    full.unlink()


def query_definitions(candidate):
    common=[
        ("profile",{"stage":"rush","profile_only":True}),
        ("holding",{"stage":"rush","research":{"holding":["AA","AKs"]},"page":True}),
        ("combined_legacy",{"stage":"rush","research":{"pots":"single","post_street":"flop","post_action":"bets"},"page":True}),
        ("legacy_line_equivalent",{"stage":"rush","research":{"post_street":"flop","post_action":"bets"},"page":True}),
        ("legacy_net_equivalent",{"stage":"rush","research":{"net_min":"1"},"page":True}),
        ("graph",{"stage":"rush","graph_only":True,"breakdown":True}),
        ("filtered_graph",{"stage":"rush","graph_only":True,"breakdown":True,"research":{"pots":"single","post_street":"flop","post_action":"bets"}}),
        ("popup",{"stage":"rush","popup_stats":["RFI","PFR","WTSD"],"popup_group":"seats"}),
        ("final_profile",{"stage":"final","profile_only":True}),
        ("matrix",{"stage":"rush","stat":"WTSD"}),
    ]
    if candidate:
        pre=dict(kind="role",role="open",position="UTG",min=4,max=10)
        hero_bet=dict(kind="line",mode="fragment",street=1,steps=[{"who":"hero","action":"bets"}])
        role_line=dict(kind="line",mode="ordered",street=0,steps=[dict(who="villain",action="raises"),dict(who="hero",action="push")])
        combined=dict(v=1,kind="and",items=[dict(kind="or",items=[pre,dict(kind="role",role="call",position="CO")]),dict(kind="not",items=[dict(kind="heroRole",role="limp")]),dict(kind="raises",min=1)])
        common += [
            ("new_net_equivalent",dict(stage="rush",page=True,research=dict(tree=dict(v=1,kind="net",min=1)))),
            ("new_line_equivalent",dict(stage="rush",page=True,research=dict(tree=dict(v=1,**hero_bet)))),
            ("role",dict(stage="rush",page=True,research=dict(tree=dict(v=1,**pre)))),
            ("ordered_line",dict(stage="rush",page=True,research=dict(tree=dict(v=1,**role_line)))),
            ("logical_group",dict(stage="rush",page=True,research=dict(tree=combined))),
            ("logical_graph",dict(stage="rush",graph_only=True,breakdown=True,research=dict(tree=combined))),
            ("logical_popup",dict(stage="rush",popup_stats=["RFI","PFR","WTSD"],popup_group="seats",research=dict(tree=combined))),
        ]
    return common


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def run(paths,db,out,candidate):
    import psutil
    from store import connect,import_paths
    from performance_indexes import ensure
    from archive_cache import ArchiveCache
    from explorer import explore,scope
    from night_stats import detail
    peak=0;stop=threading.Event()
    p=psutil.Process()
    def sample():
        nonlocal peak
        while not stop.is_set():
            peak=max(peak,p.memory_info().rss)
            stop.wait(.1)
    thread=threading.Thread(target=sample,daemon=True);thread.start()
    results=[];cumulative=0
    try:
        with closing(connect(db)) as c:
            for path in paths:
                peak=0
                t=time.perf_counter()
                imp=import_paths(c,[path],detailed=True,batch_size=64,workers=3)
                elapsed=time.perf_counter()-t;cumulative+=elapsed
                assert not imp[1] and imp[2]["hand_errors"]==0 and imp[2]["source_errors"]==0,imp[2]
                ensure(c)
                n=c.execute("SELECT COUNT(*) FROM hands").fetchone()[0]
                data=dict(hands=n,import_increment=imp[2],import_seconds=elapsed,cumulative_import_seconds=cumulative,import_rss_mib=peak/2**20,queries={})
                for label,payload in query_definitions(candidate):
                    cache=ArchiveCache()
                    def compute():
                        return detail(c,payload) if label=="matrix" else explore(c,payload)
                    times=[]
                    # Fresh result cache; OS and SQLite pages intentionally not cold.
                    for i in range(2):
                        start=time.perf_counter()
                        result=cache.get(db,label,payload,compute,lambda:False)
                        times.append(time.perf_counter()-start)
                    data["queries"][label]=dict(cold_ms=times[0]*1000,warm_ms=times[1]*1000,cache_hits=cache.hits,sha256=fingerprint(result),
                         n=result.get("count",result.get("n",None)),bytes=len(json.dumps(result)))
                    cache.close()
                if candidate:
                    # Check equivalent SQL and action semantics on every measured size.
                    for old,new in (("legacy_net_equivalent","new_net_equivalent"),("legacy_line_equivalent","new_line_equivalent")):
                        assert data["queries"][old]["sha256"]==data["queries"][new]["sha256"],(n,old,new)
                    rule=dict(v=1,kind="and",items=[dict(kind="role",role="open",position="UTG"),dict(kind="heroRole",role="3bet")])
                    q,args=scope(dict(stage="rush",research=dict(tree=rule)))
                    data["complex_query_plan"]=[list(r) for r in c.execute("EXPLAIN QUERY PLAN SELECT count(*)"+q,args)]
                    # Compare fused path with deliberately separate equivalent predicates.
                    qa,aa=scope(dict(stage="rush",research=dict(tree=rule["items"][0]|{"v":1})))
                    qb,ab=scope(dict(stage="rush",research=dict(tree=rule["items"][1]|{"v":1})))
                    # Strip only the known shared scope prefix; the second predicate is AND-ed explicitly.
                    suffix=qb.split(" WHERE h.stage=?",1)[1]
                    seq=qa+suffix
                    samples=[]
                    for label,sql,params in (("separate",seq,aa+ab[1:]),("fused",q,args)):
                        t=time.perf_counter();count=c.execute("SELECT count(*)"+sql,params).fetchone()[0]
                        samples.append((label,count,(time.perf_counter()-t)*1000))
                    assert samples[0][1]==samples[1][1]
                    data["fusion_comparison"]=samples
                data["peak_rss_mib"]=peak/2**20
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                data["db_bytes"]=db.stat().st_size
                data["integrity"]=c.execute("PRAGMA quick_check").fetchone()[0]
                results.append(data);out.write_text(json.dumps(results,indent=2))
                print(f"{n}: import {elapsed:.3f}s cumulative {cumulative:.3f}s; queries="+json.dumps({k:round(v["cold_ms"],1) for k,v in data["queries"].items()}),flush=True)
    finally:
        stop.set();thread.join()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--generate",type=Path)
    p.add_argument("--size",type=int,default=500000)
    p.add_argument("--archives",type=Path,nargs="+")
    p.add_argument("--db",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--candidate",action="store_true")
    a=p.parse_args()
    if a.generate:generate(a.generate,a.size)
    else:run(a.archives,a.db,a.output,a.candidate)

"""Repeatable SQLite timings on an explicitly synthetic archive.

Run as python -m tools.overnight_bench --workdir /dedicated/empty/path.
Inputs and DB stay local. Every checkpoint grows the same DB by a fresh delta.
"""
import argparse
from contextlib import closing
from datetime import date,timedelta
import json
from pathlib import Path
import platform
try:
    import resource
except ImportError:
    resource=None  # ru_maxrss is unavailable on Windows.
import sqlite3
from time import perf_counter

from explorer import explore
from hand_replay import load_replay
from night_review import fetch_page,review
from night_stats import activity,detail
import store
from tests.fixtures import walk
from tests.test_night_analyzer import river


def elapsed(fn):
    a=perf_counter()
    result=fn()
    return round(perf_counter()-a,4),result


def synthetic(i):
    if i%50==0:
        body=river().replace("Hand #BR9:",f"Hand #BR{i}:")
    else:
        body=walk(i)
    stamp=(date(2026,1,1)+timedelta(days=i%365)).strftime("%Y/%m/%d")
    return body.replace("2026/01/01",stamp).replace("Tournament #1,",f"Tournament #{i},").replace("Tournament #77,",f"Tournament #{i},")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--workdir",type=Path,required=True)
    parser.add_argument("--sizes",nargs="+",type=int,default=[50000,100000,500000,1000000])
    args=parser.parse_args()
    args.workdir.mkdir(parents=True,exist_ok=True)
    path=args.workdir/"bench.sqlite3"
    raw=args.workdir/"chunk.txt"
    if path.exists() or raw.exists():
        raise SystemExit("Bench target already exists; choose an empty directory")
    print(json.dumps(dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,platform=platform.platform(),
                          methodology="98% blind walks; 2% HU Final river all-in. 5k-hand TXT chunks, native C++ EV, local SQLite WAL. Query timings in seconds; first connection + second same-connection repeat, no OS cache flush.")),flush=True)
    previous=0
    for target in args.sizes:
        if target<=previous:
            raise SystemExit("Sizes must increase")
        import_sec=0.0
        with closing(store.connect(path)) as c:
            for start in range(previous+1,target+1,5000):
                end=min(target+1,start+5000)
                raw.write_text("\n".join(synthetic(i) for i in range(start,end)),encoding="utf-8")
                duration,(counts,errors)=elapsed(lambda:store.import_paths(c,[raw]))
                if errors or sum(counts.values())!=end-start:
                    raise RuntimeError(f"Synthetic import errors: {counts}, {errors[:1]}")
                import_sec+=duration
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        open_sec,c=elapsed(lambda:store.connect(path,migrate=False))
        with closing(c):
            timings={}
            for name,fn in {
                "rush_stats": lambda: explore(c,{"stage":"rush"}),
                "scoped_filter":lambda:explore(c,{"stage":"final","date_from":"2026/06/01","date_to":"2026/07/01"}),
                "graphs_breakdown":lambda:explore(c,{"stage":"rush","breakdown":True}),
                "profile_final":lambda:activity(c,{"stage":"final"}),
                "stat_detail_final":lambda:detail(c,{"stage":"final","stat":"WTSD"}),
                "replay":lambda:load_replay(c,"BR50"),
                "review_100":lambda:review(fetch_page(c,{},database_id=1),{}),
                "review_scored":lambda:review(fetch_page(c,{"filters":{"buyin":"2.50"}},database_id=1),
                    {"range":"KsKd,9h9d","assumed":True,"complete":True,"profile":{"room":"Synthetic","payouts":[4,3,2],"outcomes":[[1,1]]},"samples":1000,"seed":2718}),
            }.items():
                timings[name]=[elapsed(fn)[0],elapsed(fn)[0]]
            n=c.execute("SELECT count(*) FROM hands").fetchone()[0]
        if n!=target:
            raise RuntimeError("Checkpoint count mismatch")
        print(json.dumps(dict(count=n,delta=n-previous,import_seconds=round(import_sec,3),open_seconds=open_sec,
                              query_seconds=timings,db_bytes=path.stat().st_size,
                              max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None)),flush=True)
        previous=target


if __name__=="__main__":
    main()

"""Profile on reproducibly varied synthetic histories with repeated query timings."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import platform
import sqlite3
from statistics import median, quantiles
from time import perf_counter

from explorer import explore
from hand_replay import load_replay
from night_review import fetch_page, review
from night_stats import activity, detail
import store
from tools.representative import PROFILES, synthetic


def timed(fn):
    start=perf_counter()
    result=fn()
    return result, perf_counter()-start


def metrics(values):
    return {"first_ms":round(1000*values[0],3),"median_ms":round(1000*median(values[1:]),3),
            "p95_ms":round(1000*quantiles(values[1:], n=20,method="inclusive")[-1],3)}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workdir",type=Path,required=True)
    cli.add_argument("--size",type=int,default=10000)
    cli.add_argument("--profile",choices=PROFILES,default="mixed")
    cli.add_argument("--repeats",type=int,default=9)
    args=cli.parse_args()
    if args.repeats<3 or args.size<1:
        cli.error("Use at least three repeats and a positive size")
    args.workdir.mkdir(parents=True,exist_ok=True)
    path=args.workdir/"bench.sqlite3"
    raw=args.workdir/"chunk.txt"
    if path.exists() or raw.exists():
        cli.error("Choose an empty benchmark directory")
    print(json.dumps(dict(profile=args.profile,size=args.size,repeats=args.repeats,
        platform=platform.platform(),python=platform.python_version(),sqlite=sqlite3.sqlite_version)),flush=True)
    timings={}
    import_seconds=0.
    with closing(store.connect(path)) as c:
        for i in range(1,args.size+1,2000):
            end=min(i+2000,args.size+1)
            raw.write_text("\n".join(synthetic(j,args.profile) for j in range(i,end)),encoding="utf-8")
            (counts,errors),duration=timed(lambda:store.import_paths(c,[raw]))
            if errors or sum(counts.values())!=end-i:
                raise RuntimeError(f"Synthetic import errors: {counts}, {errors[:1]}")
            import_seconds+=duration
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        stages=dict(c.execute("SELECT stage,count(*) FROM hands GROUP BY stage"))
    conn,opened=timed(lambda:store.connect(path,migrate=False))
    with closing(conn) as c:
        for label, fn in dict(
            combined_positions=lambda:explore(c,{"stage":"rush"}),
            filtered_final=lambda:explore(c,{"stage":"final","date_from":"2026/06/01","date_to":"2026/07/01"}),
            profile=lambda:activity(c,{"stage":"final"}),
            detail=lambda:detail(c,{"stage":"final","stat":"WTSD"}),
            replay=lambda:load_replay(c,"BR3"),
            review=lambda:review(fetch_page(c,{},database_id=1),{}),
        ).items():
            values=[timed(fn)[1] for _ in range(args.repeats)]
            timings[label]=metrics(values)
        graph={}
        for stage in ("rush","final"):
            f={"stage":stage,"breakdown":True}
            times={"before":[],"after":[]}
            capture=[]
            c.set_trace_callback(capture.append)
            old=explore(c,f)
            statements=len(capture)
            plan=[row[3] for q in capture for row in c.execute("EXPLAIN QUERY PLAN "+q).fetchall()]
            capture.clear()
            new=explore(c,dict(f,graph_only=True))
            saved=statements-len(capture)
            c.set_trace_callback(None)
            for key in ("n","graph","volume","breakdown","summary","trend","lines"):
                if old[key]!=new[key]:
                    raise RuntimeError(f"Graph result differs: {key}")
            sizes={}
            for name,obj in [("before",old),("after",new)]:
                targets=[timed(lambda:len(json.dumps(obj,separators=(",",":")).encode())) for _ in range(args.repeats)]
                sizes[name]=dict(bytes=targets[0][0],**metrics([t for _,t in targets]))
            for i in range(args.repeats):
                order=[("before",lambda:explore(c,f)),("after",lambda:explore(c,dict(f,graph_only=True)))]
                for name,run in order[::(-1 if i%2 else 1)]:
                    times[name].append(timed(run)[1])
            graph[stage]=dict(before=metrics(times["before"]),after=metrics(times["after"]),
                              skipped_statements=saved,serialization=sizes,plan=plan)
    print(json.dumps(dict(stages=stages,import_seconds=round(import_seconds,3),open_ms=round(opened*1000,3),
                         bytes=path.stat().st_size, timings=timings, graph=graph)),flush=True)


if __name__=="__main__":
    main()

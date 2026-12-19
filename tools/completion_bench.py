"""Measure exact synthetic archive cuts; no schema, index or timing thresholds."""
import argparse
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import platform
import sqlite3
from statistics import median, quantiles
from time import perf_counter

from desktop import snapshot
from explorer import explore
from hand_replay import load_replay
from night_review import fetch_page,review
from night_stats import activity,detail
import database_manager as db


def sample(fn, repetitions):
    runs=[]
    size=0
    serial=[]
    for i in range(repetitions):
        t=perf_counter()
        obj=fn()
        runs.append((perf_counter()-t)*1000)
        t=perf_counter()
        size=len(json.dumps(obj,separators=(",",":"),allow_nan=False).encode())
        serial.append((perf_counter()-t)*1000)
    return dict(first_ms=round(runs[0],3),median_ms=round(median(runs[1:]),3),
                p95_ms=round(quantiles(runs[1:],n=20,method="inclusive")[-1],3),
                json_ms=round(median(serial[1:]),3),bytes=size)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--repeats",type=int,default=5)
    p.add_argument("--baseline-explorer",type=Path)
    a=p.parse_args()
    if a.repeats<3:
        p.error("Use at least three repeats")
    source=a.archive.resolve(strict=True)
    t=perf_counter()
    c=sqlite3.connect(db.uri(source),uri=True)
    opened=(perf_counter()-t)*1000
    with closing(c):
        c.row_factory=sqlite3.Row
        c.execute("BEGIN")
        baseline=None
        if a.baseline_explorer:
            spec=importlib.util.spec_from_file_location("explorer_baseline",a.baseline_explorer)
            baseline=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(baseline)
        stages=dict(c.execute("SELECT stage,count(*) FROM hands GROUP BY stage"))
        results=dict(stages=stages,archive_size=source.stat().st_size,open_ms=round(opened,3),
                     sqlite=sqlite3.sqlite_version,platform=platform.platform(),repeats=a.repeats)
        print(json.dumps(results),flush=True)
        for label, fn in dict(
            overview=lambda:explore(c,{"stage":"rush"}),
            positions=lambda:explore(c,{"stage":"final"}),
            explorer_filtered=lambda:explore(c,{"stage":"final","date_from":"2026/06/01","date_to":"2026/07/01"}),
            overview_shell=lambda:snapshot(c,{},ui_shell=True),
            rush_graph=lambda:explore(c,{"stage":"rush","breakdown":True,"graph_only":True}),
            final_graph=lambda:explore(c,{"stage":"final","breakdown":True,"graph_only":True}),
            profile=lambda:explore(c,{"stage":"final","profile_only":True}),
            profile_activity=lambda:activity(c,{"stage":"final"}),
            stat_detail=lambda:detail(c,{"stage":"final","stat":"WTSD"}),
            replay=lambda:load_replay(c,"BR3"),
            review=lambda:review(fetch_page(c,{},database_id=1),{}),
        ).items():
            print(json.dumps({label:sample(fn,a.repeats)}),flush=True)
        if a.baseline_explorer:
            durations, sizes=[], []
            after=[]
            for i in range(a.repeats):
                for shell in ([False,True] if i%2==0 else [True,False]):
                    t=perf_counter();data=snapshot(c,{},ui_shell=shell)
                    if shell:
                        after.append((perf_counter()-t)*1000)
                        reduced=len(json.dumps(data,separators=(",",":")).encode())
                    else:
                        durations.append((perf_counter()-t)*1000)
                        sizes.append(len(json.dumps(data,separators=(",",":")).encode()))
            print(json.dumps({"shell_ab":dict(before=stats(durations),after=stats(after),
                         original_bytes=sizes[0],after_bytes=reduced)}),flush=True)
        if baseline:
            for label,scope in [("overview",{"stage":"rush"}),("positions",{"stage":"final"}),
                                ("profile",{"stage":"final"}),("explorer_filtered",{"stage":"final","date_from":"2026/06/01","date_to":"2026/07/01"})]:
                new_scope=dict(scope,profile_only=True) if label=="profile" else scope
                fns=(lambda:baseline.explore(c,scope),lambda:explore(c,new_scope))
                results=[[],[]]
                sizes=[[],[]]
                for i in range(a.repeats):
                    for mode in ([0,1] if i%2==0 else [1,0]):
                        start=perf_counter();data=fns[mode]();results[mode].append((perf_counter()-start)*1000)
                        sizes[mode].append(len(json.dumps(data,separators=(",",":")).encode()))
                print(json.dumps({label+"_ab":dict(before=stats(results[0]),after=stats(results[1]),
                    original_bytes=sizes[0][0],after_bytes=sizes[1][0])}),flush=True)

    try:
        import resource
        print(json.dumps(dict(process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),flush=True)
    except ImportError:
        pass


def stats(v):
    return dict(median_ms=round(median(v[1:]),3),p95_ms=round(quantiles(v[1:],n=20,method="inclusive")[-1],3))


if __name__=="__main__":
    main()

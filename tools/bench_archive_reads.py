"""Reproduce the beta shell-read comparison locally; never modify the source DB.

python tools/bench_archive_reads.py /path/to/finished-archive.sqlite3 --runs 9
Requires temporary free space for one copy + indexes. Timings are warm local
SQLite/Python reads, NOT Qt UI, import, startup or Windows timings.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from desktop import overview, snapshot
from performance_indexes import INDEXES
from store import normalize_limits


def median_read(call, runs):
    value=call()
    samples=[]
    for _ in range(runs):
        then=time.perf_counter()
        current=call()
        samples.append((time.perf_counter()-then)*1000)
        if current!=value: raise ValueError("Non-reproducible read")
    return value,round(statistics.median(samples),3)


def measure(path,runs):
    with tempfile.TemporaryDirectory() as tmp, closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as src:
        with closing(sqlite3.connect(Path(tmp)/"benchmark.sqlite3")) as c:
            src.backup(c)
            c.row_factory=sqlite3.Row
            c.execute("DROP INDEX IF EXISTS perf_stage_options")
            for name in ("perf_hand_order","perf_hero_ledger"): c.execute(INDEXES[name])
            # Compare exactly the hot, already-canonical read path.
            with c: normalize_limits(c)
            from limit_key import limit_key
            def old_limits():
                for (v,) in c.execute("SELECT DISTINCT buyin FROM hands WHERE buyin IS NOT NULL AND buyin != ''"):
                    try: canonical=limit_key(v)
                    except ValueError: continue
                    if canonical!=v: raise ValueError("Expected normalized benchmark copy")
            _,old_norm=median_read(old_limits,runs)
            changes=c.total_changes
            _,new_norm=median_read(lambda:normalize_limits(c),runs)
            if changes!=c.total_changes: raise ValueError("Normalized DB unexpectedly changed")
            calls={"overview":lambda:overview(c),
                   "rush_shell":lambda:snapshot(c,{},ui_shell=True,shell_lite=True)}
            old={key:median_read(fn,runs) for key,fn in calls.items()}
            started=time.perf_counter()
            c.execute(INDEXES["perf_stage_options"])
            build_ms=round((time.perf_counter()-started)*1000,3)
            new={key:median_read(fn,runs) for key,fn in calls.items()}
            results={}
            for key in calls:
                if old[key][0]!=new[key][0]: raise ValueError("Result changed: "+key)
                clean={k:v for k,v in new[key][0].items() if k!="path"}
                digest=hashlib.sha256(json.dumps(clean,sort_keys=True,default=str).encode()).hexdigest()
                results[key]={"baseline_ms":old[key][1],"patched_ms":new[key][1],"response_sha256":digest}
            return {"hands":c.execute("SELECT count(*) FROM hands").fetchone()[0],
                    "sqlite":sqlite3.sqlite_version,"runs":runs,"index_build_ms":build_ms,
                    "canonical_read":{"baseline_ms":old_norm,"patched_ms":new_norm},"reads":results}


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archive",type=Path)
    ap.add_argument("--runs",type=int,default=9)
    args=ap.parse_args()
    if not 1<=args.runs<=99: ap.error("--runs must be between 1 and 99")
    print(json.dumps(measure(args.archive,args.runs),indent=2))

"""Reproducible, disposable pre-migration archive/history fixture. Times in ms."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import statistics
import sys
import tempfile
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from range_library import SCHEMA
from strategy_lab import blank, command, model
from training_store import encode

LEGACY = """
CREATE TABLE training_log_v1(id TEXT PRIMARY KEY, created INTEGER NOT NULL
 DEFAULT (unixepoch()), name TEXT NOT NULL, count INTEGER NOT NULL, data TEXT NOT NULL);
CREATE TABLE training_sets_v1(name TEXT PRIMARY KEY,config TEXT NOT NULL);
CREATE TABLE training_links_v1(scope TEXT PRIMARY KEY,
 strategy TEXT NOT NULL REFERENCES ranges(id) ON DELETE CASCADE,
 metadata TEXT NOT NULL,actions TEXT NOT NULL);
"""
def run(n, archives, repetitions):
    with tempfile.TemporaryDirectory() as d:
        db = Path(d)/"study.db"
        doc = blank()
        combos = list(k for group in model().values() for k in group)[:350]
        doc["combos"] = {k: {"call": 50000000, "raise": 50000000} for k in combos}
        doc_text = encode(doc)
        spot = dict(actions=doc["actions"], context={"hero":"BTN"}, name="s")
        samples = []
        for key in ("common","rare"):
            row = dict(id=key, hand="AA", combo=model()["AA"][0], choice="call",
                       mix={"call":50000000, "raise":50000000},roll=None)
            samples.append(encode(dict(spots={key:spot}, answers=[row]*20)))
        with closing(sqlite3.connect(db)) as c, c:
            c.executescript(SCHEMA+LEGACY)
            c.executemany("INSERT INTO ranges VALUES(?,?,?,?)",(
                (f"s{i}","root",f"S{i:05}",doc_text) for i in range(archives)))
            c.executemany("INSERT INTO training_log_v1(id,name,count,data) VALUES(?,?,?,?)", (
                (str(i),"D",20,samples[int(i%100==0)]) for i in range(n)))
        def call(a,**p): return command(db,dict(action=a,**p))
        result = dict(archives=archives, sessions=n, answers=n*20, reps=repetitions,
                      python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)
        def timed(key, f, reps=repetitions):
            times=[]
            for _ in range(reps):
                start=perf_counter(); obj=f(); times.append((perf_counter()-start)*1000)
            result[key+"_ms"]=round(statistics.median(times),2)
            return obj
        assert timed("first_history_open", lambda:call("study_index"),1)["total"]==n
        assert len(timed("history_page",lambda:call("study_index",offset=(n//25-1)*25))["history"])==25
        for key,expected in [("rare",min(1000,((n+99)//100)*20)),("missing",0),("common",min(1000,(n-(n+99)//100)*20))]:
            assert len(timed("distance_"+key,lambda:call("study_distance",id=key,spot=spot,rng=False)))==expected
        assert len(timed("archive_list",lambda:call("list"))["ranges"])==archives
        assert timed("archive_get",lambda:call("get",id="s0"))["text"]==doc_text
        with closing(sqlite3.connect(db)) as c:
            assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
            assert not c.execute("PRAGMA foreign_key_check").fetchall()
        result["db_MiB"]=round(db.stat().st_size/2**20,2)
        print(json.dumps(result,sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--sessions",type=int,default=10000)
    p.add_argument("--archives",type=int,default=1000)
    p.add_argument("--reps",type=int,default=5)
    a=p.parse_args(); run(a.sessions,a.archives,a.reps)

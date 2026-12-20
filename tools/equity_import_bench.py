"""Paired, reproducible import benchmark. Only aggregate outputs are retained."""
import argparse
from collections import defaultdict
from contextlib import closing
import ctypes
import hashlib
import json
from pathlib import Path
import random
import re
import threading
import time
import zipfile

from tools.representative import synthetic
from test_core import HAND

CARDS=tuple(r+s for r in "23456789TJQKA" for s in "cdhs")


def preflop_hand(i,rng,ranker):
    cards=rng.sample(range(52),9)
    hero,opp,board=cards[:2],cards[2:4],cards[4:]
    def score(hand):
        return ranker((ctypes.c_int*7)(*(hand+board)))
    a,b=score(hero),score(opp)
    h=HAND.replace("#BR1:",f"#BR{i}:").replace("Tournament #1,",f"Tournament #{i//25+1},")
    hole_map={"[As Ad]":f"[{' '.join(CARDS[c] for c in hero)}]",
              "[Ks Kd]":f"[{' '.join(CARDS[c] for c in opp)}]"}
    h=re.sub(r"\[As Ad\]|\[Ks Kd\]",lambda m:hole_map[m[0]],h)
    # Substitute board in all four cumulative lines, without reusing replacements.
    raw=[CARDS[c] for c in board]
    mapping={"2c":raw[0],"3c":raw[1],"4d":raw[2],"7s":raw[3],"9h":raw[4]}
    h="\n".join(re.sub(r"\b(2c|3c|4d|7s|9h)\b",lambda m:mapping[m[0]],line)
                if line.startswith(("*** FLOP","*** TURN","*** RIVER","Board [")) else line
                for line in h.splitlines())+"\n"
    if a<b:h=h.replace("Hero collected 242 from pot","UTG collected 242 from pot")
    elif a==b:h=h.replace("Hero collected 242 from pot","Hero collected 121 from pot\nUTG collected 121 from pot")
    if i%2:h=h.replace("5-max","9-max")
    return h


def generate(path,n,frequency):
    import ev
    f=ev.library().evaluate7
    f.argtypes=[ctypes.POINTER(ctypes.c_int)]
    f.restype=ctypes.c_int
    rng=random.Random(141)
    selected=random.Random(141001)
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
        for i in range(1,n+1,2000):
            rows=[preflop_hand(j,rng,f) if selected.random()<frequency else synthetic(j)
                  for j in range(i,min(i+2000,n+1))]
            z.writestr(f"{i}.txt","\n".join(rows))


def run(paths,db):
    import ev
    import store
    import psutil
    from explorer import explore
    from night_stats import detail
    counts=defaultdict(lambda:[0,0.0])
    lock=threading.Lock()
    native=ev.payout
    def prof(players,board,masks,amounts):
        start=time.perf_counter()
        result=native(players,board,masks,amounts)
        category=f"{len(players)}p-{len(board)}board"
        with lock:
            counts[category][0]+=1
            counts[category][1]+=time.perf_counter()-start
        return result
    ev.payout=prof
    p=psutil.Process()
    stop=threading.Event()
    peak=0
    def sample():
        nonlocal peak
        while not stop.is_set():
            peak=max(peak,p.memory_info().rss)
            stop.wait(.1)
    thread=threading.Thread(target=sample,daemon=True);thread.start()
    try:
        with closing(store.connect(db)) as c:
            t=time.perf_counter()
            result=store.import_paths(c,paths,detailed=True,batch_size=64,workers=3)
            elapsed=time.perf_counter()-t
            imp=dict(counts)
            t=time.perf_counter()
            repeat=store.import_paths(c,paths,detailed=True,batch_size=64,workers=3)
            repeated=time.perf_counter()-t
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            fingerprints={}
            for table,order in [('hands','id'),('players','hand_id,name'),('stats','hand_id,name,stat'),('final_context','hand_id'),('pokercraft_finishes','tournament')]:
                h=hashlib.sha256()
                for row in c.execute(f"SELECT * FROM {table} ORDER BY {order}"):
                    h.update(json.dumps(tuple(row),ensure_ascii=False,separators=(',',':')).encode());h.update(b'\n')
                fingerprints[table]=h.hexdigest()
            for stage in ('rush','final'):
                for label,fn,f in [('profile',explore,dict(profile_only=True)),('graph',explore,dict(graph_only=True,breakdown=True)),('filter',explore,dict(graph_only=True,research=dict(holding=['AA'],pots='single',post_street='flop',post_action='bets'))),('popup',explore,dict(popup_stats=['RFI','PFR','WTSD'],popup_group='seats')),('matrix',detail,dict(stat='WTSD'))]:
                    fingerprints[stage+label]=hashlib.sha256(json.dumps(fn(c,dict(stage=stage,**f)),sort_keys=True).encode()).hexdigest()
            return dict(audit=result[2],repeat=repeat[2],seconds=elapsed,duplicate_seconds=repeated,
                        peak_mib=round(peak/2**20,2),size=db.stat().st_size,
                        integrity=c.execute("PRAGMA quick_check").fetchone()[0],
                        stages=dict(c.execute("SELECT stage,count(*) FROM hands GROUP BY stage")),
                        payout_categories=imp,fingerprints=fingerprints)
    finally:
        ev.payout=native
        stop.set();thread.join()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("paths",type=Path,nargs="+")
    p.add_argument("--db",type=Path)
    p.add_argument("--generate",type=int)
    p.add_argument("--frequency",type=float,default=.1)
    a=p.parse_args()
    if a.generate:generate(a.paths[0],a.generate,a.frequency)
    else:print(json.dumps(run(a.paths,a.db)),flush=True)

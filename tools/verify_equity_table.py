"""Stratified W/T verification with the original MBR C++ evaluator."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
from pathlib import Path
import random
from collections import defaultdict
import time

from preflop_table import HEADER, RECORD, BOARDS, TABLE_SIZE, decode, table
from tools.generate_equity_table import keys


def verify(oracle, workers, sample):
    start=time.perf_counter()
    raw=table()
    assert raw is not None
    rows=list(RECORD.iter_unpack(raw[HEADER.size:]))
    assert len(rows)==TABLE_SIZE
    assert [k for k,_,_ in rows]==keys()
    groups=defaultdict(list)
    for k,w,t in rows:
        a,b,c,d=decode(k)
        assert w+t<=BOARDS
        groups[(len({a//4,b//4,c//4,d//4}),len({a%4,b%4,c%4,d%4}),
                a//4==b//4,c//4==d//4,a%4==b%4,c%4==d%4,
                t==0,t>BOARDS//2)].append((k,w,t))
    rng=random.Random(141)
    selected=set(rng.sample(rows,min(sample,len(rows))))
    for group in groups.values():
        selected.update(rng.sample(group,min(8,len(group))))
        selected.add(min(group,key=lambda x:x[2]))
        selected.add(max(group,key=lambda x:x[2]))
    lib=ctypes.CDLL(str(oracle.resolve()))
    f=lib.mbr_counts
    f.argtypes=[ctypes.POINTER(ctypes.c_int),ctypes.POINTER(ctypes.c_uint32)]
    f.restype=None
    def check(row):
        k,w,t=row
        out=(ctypes.c_uint32*3)()
        f((ctypes.c_int*4)(*decode(k)),out)
        assert tuple(out)==(w,t,BOARDS),(decode(k),tuple(out),(w,t,BOARDS))
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(check,sorted(selected)))
    return dict(records=len(rows),strata=len(groups),exact_w_t_matches=len(selected),
                total_verified_boards=len(selected)*BOARDS,seconds=time.perf_counter()-start)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("oracle",type=Path)
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--sample",type=int,default=4096)
    a=p.parse_args()
    print(json.dumps(verify(a.oracle,a.workers,a.sample)))

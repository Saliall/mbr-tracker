"""Reproducible, resumable exact table generation. No user hand histories."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import os
from itertools import combinations
from pathlib import Path
import time

from preflop_table import BOARDS, TABLE_SIZE, MAGIC, HEADER, RECORD, canonical, decode


def keys():
    reps = [(r*4, r*4+1) for r in range(13)]
    for a,b in combinations(range(13), 2):
        reps.extend(((4*a,4*b),(4*a,4*b+1)))
    result = set()
    for hand in reps:
        for other in combinations((c for c in range(52) if c not in hand), 2):
            result.add(canonical(hand+other)[0])
    assert len(result) == TABLE_SIZE
    return sorted(result)


def atomic_write(path, data):
    temporary = path.with_suffix(path.suffix+".tmp")
    with temporary.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def build(oracle, checkpoint, output, workers):
    lib = ctypes.CDLL(str(oracle.resolve()))
    fn = lib.independent_counts
    fn.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_uint32)]
    fn.restype = None
    start = time.perf_counter()
    expected = keys()
    print(f"{len(expected)} canonical keys in {time.perf_counter()-start:.3f}s", flush=True)
    identity = hashlib.sha256(oracle.read_bytes()).hexdigest()
    marker = checkpoint.with_suffix(checkpoint.suffix+'.oracle')
    if checkpoint.exists() and (not marker.exists() or marker.read_text() != identity):
        raise ValueError("checkpoint belongs to a different generator")
    if not marker.exists():
        atomic_write(marker, identity.encode())
    if checkpoint.exists():
        previous = checkpoint.read_bytes()
        if len(previous) % RECORD.size:
            raise ValueError("truncated checkpoint, preserve and repair before resuming")
    else:
        previous = b""
    rows = list(RECORD.iter_unpack(previous))
    assert [r[0] for r in rows] == expected[:len(rows)]
    assert all(w+t <= BOARDS for _,w,t in rows)
    def count(k):
        h = (ctypes.c_int*4)(*decode(k))
        out = (ctypes.c_uint32*2)()
        fn(h,out)
        w,t = out
        assert w+t <= BOARDS
        return RECORD.pack(k,w,t)
    with ThreadPoolExecutor(workers) as pool:
        for offset in range(len(rows), len(expected), 256):
            previous += b"".join(pool.map(count, expected[offset:offset+256]))
            atomic_write(checkpoint, previous)
            if offset % 4096 == 0:
                print(offset, round(time.perf_counter()-start,2), flush=True)
    raw = HEADER.pack(MAGIC,TABLE_SIZE,BOARDS)+checkpoint.read_bytes()
    assert len(raw) == HEADER.size + TABLE_SIZE*RECORD.size
    atomic_write(output, raw)
    print(f"SHA256={hashlib.sha256(raw).hexdigest()} elapsed={time.perf_counter()-start:.3f}s",flush=True)


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("oracle",type=Path)
    p.add_argument("checkpoint",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--workers",type=int,default=4)
    a=p.parse_args()
    build(a.oracle,a.checkpoint,a.output,a.workers)

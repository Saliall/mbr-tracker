"""Bounded parser workers. Only the calling process writes SQLite."""
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import contextmanager
from itertools import islice
import hashlib
import multiprocessing
import sqlite3

def prepare(raw):
    from store import parse, adjusted
    try:
        h=parse(raw)
        ev=adjusted(h) if h.stage in ('rush','final') else (None,'not analyzed')
        return h,ev,None
    except (ValueError,OverflowError,KeyError,IndexError) as e:
        return None,None,str(e)

@contextmanager
def parser_pool(workers):
    if workers<2:
        yield None
    else:
        with ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context('spawn')) as pool:
            yield pool

def ordered(c,raws,pool,chunk=96):
    it=iter(raws)
    while group:=list(islice(it,chunk)):
        keys=[raw.split(':',1)[0].split('#')[-1] for raw in group]
        existing=dict(c.execute("SELECT id,digest FROM hands WHERE id IN ("+",".join('?' for _ in keys)+")",keys))
        jobs=[raw for raw,ident in zip(group,keys) if ident not in existing and raw[:14].lower()=='poker hand #br']
        if pool and jobs:
            try: prepared=iter(list(pool.map(prepare,jobs,chunksize=8)))
            except BrokenProcessPool: prepared=iter(map(prepare,jobs))
        else:
            prepared=iter(map(prepare,jobs))
        for raw,ident in zip(group,keys):
            digest=hashlib.sha256(raw.encode()).hexdigest()
            value=next(prepared) if ident not in existing and raw[:14].lower()=='poker hand #br' else None
            yield raw,ident,digest,value

class Batch:
    """One savepoint per hand, commit a bounded set without relaxing SQLite durability."""
    def __init__(self,c,size,counts,reason):
        from collections import Counter
        self.c=c; self.size=size; self.counts=counts; self.reason=reason
        self.pending=Counter()

    @contextmanager
    def hand(self,stage):
        if not self.c.in_transaction:self.c.execute('BEGIN IMMEDIATE')
        self.c.execute('SAVEPOINT import_hand')
        try:
            yield
        except BaseException:
            if self.c.in_transaction:
                self.c.execute('ROLLBACK TO import_hand')
                self.c.execute('RELEASE import_hand')
            raise
        self.c.execute('RELEASE import_hand')
        self.pending[stage]+=1
        if sum(self.pending.values())>=self.size:self.commit()

    def duplicate(self):
        if self.c.in_transaction:self.pending['duplicates']+=1
        else:self.counts['duplicates']+=1

    def commit(self):
        if self.c.in_transaction:self.c.commit()
        self.counts.update(self.pending)
        self.reason['stage_unproven']+=self.pending['unknown']
        if not self.reason['stage_unproven']:del self.reason['stage_unproven']
        self.pending.clear()

    def abort(self):
        lost=sum(self.pending.values())
        self.c.rollback()
        self.pending.clear()
        return lost

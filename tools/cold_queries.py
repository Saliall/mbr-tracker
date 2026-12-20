"""Synthetic backend benchmark. No application cache or UI."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import platform
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from archive_cache import ArchiveCache
from explorer import explore
from night_stats import detail
from performance_indexes import ensure
import store

CASES = {
    'matrix': (detail, dict(stage='final', stat='WTSD')),
    'sample': (detail, dict(stage='rush', stat='@sample')),
    'profile': (explore, dict(stage='final', profile_only=True)),
    'graph': (explore, dict(stage='rush', graph_only=True, breakdown=True,
                           research=dict(holding=['AA'], pots='single', post_street='flop', post_action='bets'))),
    'popup': (explore, dict(stage='rush', popup_stats=['RFI','VPIP','PFR','WTSD'], popup_group='seats')),
    'page': (explore, dict(stage='rush', page=True)),
}


def generate(path, size):
    from tools.representative import synthetic
    with TemporaryDirectory() as work, closing(store.connect(path)) as c:
        raw = Path(work)/'chunk.txt'
        for i in range(1, size+1, 2000):
            raw.write_text('\n'.join(synthetic(j,'mixed') for j in range(i,i+2000)),encoding='utf8')
            counts, errors = store.import_paths(c,[raw])
            if errors or sum(counts.values()) != 2000:
                raise RuntimeError((counts,errors[:1]))
        c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        t = perf_counter()
        if not ensure(c):
            raise RuntimeError('missing performance indexes')
        print('index seconds',perf_counter()-t,flush=True)
        c.execute('PRAGMA wal_checkpoint(TRUNCATE)')


def cached(path, name, filters, result):
    def unexpected_miss():
        raise AssertionError('unexpected cache miss')
    timings = []
    with closing(ArchiveCache()) as cache:
        cache.get(path, name, filters, lambda: result, lambda: False)
        for _ in range(21):
            start = perf_counter()
            hit = cache.get(path, name, filters, unexpected_miss, lambda: False)
            timings.append(perf_counter()-start)
            assert hit == result
        assert cache.hits == len(timings)
    print('  cache median ms', round(median(timings)*1000, 4))


def run(path):
    with closing(store.connect(path.as_uri()+'?mode=ro',migrate=False)) as c:
        print(platform.python_version(),sqlite3.sqlite_version,dict(c.execute('SELECT stage,count(*) FROM hands GROUP BY stage')))
        for name,(fn,f) in CASES.items():
            sql=[]
            c.set_trace_callback(sql.append)
            t=perf_counter()
            result=fn(c,f)
            elapsed=perf_counter()-t
            c.set_trace_callback(None)
            digest=hashlib.sha256(json.dumps(result,sort_keys=True,allow_nan=False).encode()).hexdigest()
            print(name,round(elapsed,4),digest,result.get('seen',result.get('n',result.get('count',''))),flush=True)
            cached(path, name, f, result)
            for statement in sql:
                print('  ',*[r[3] for r in c.execute('EXPLAIN QUERY PLAN '+statement)],sep=' | ')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('path',type=Path)
    cli.add_argument('--generate',type=int,choices=(100000,500000))
    args=cli.parse_args()
    if args.generate:
        args.path.touch(exist_ok=False)
        generate(args.path,args.generate)
    run(args.path.resolve(strict=True))

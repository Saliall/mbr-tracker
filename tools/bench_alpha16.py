"""Paired read-only backend benchmark on identical imported synthetic databases."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import time
import hashlib

from store import connect,import_paths
from performance_indexes import ensure
from explorer import explore
from archive_cache import ArchiveCache


def queries(candidate=False):
    f=dict(stage='rush');base=[('positions',f),('profile',dict(f,profile_only=True)),('results_graph',dict(f,graph_only=True,breakdown=True)),('filtered_positions',dict(f,research=dict(holding=['AA','AKs'])))]
    if candidate:
        own=dict(basis='hero',edges=[5,10,15,20,30,40]);role=dict(basis='opponent',role='open',edges=[5,10,15,20,30,40]);cell=dict(spec=own,cells=[dict(band=2,position='BTN')]);
        base.extend([('stack_own',dict(f,stack_report=dict(spec=own,mode='stacks'))),('stack_cross',dict(f,stack_report=dict(spec=own,mode='cross'))),('stack_role',dict(f,stack_report=dict(spec=role,mode='stacks'))),('stack_filtered_cross',dict(f,stack_report=dict(spec=own,mode='cross'),research=dict(holding=['AA','AKs']))),('cross_history',dict(f,stack_filter=cell,page=True)),('cross_graph',dict(f,stack_filter=cell,graph_only=True,breakdown=True)),('stack_comparison',dict(f,stack_compare=own,graph_only=True)),('role_comparison',dict(f,stack_compare=role,graph_only=True,graph_range=1000))])
    return base


def fingerprint(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def run(db,candidate):
    assert db.is_file()
    result={'db_bytes':db.stat().st_size,'queries':{}}
    with closing(connect(db,migrate=False)) as c:
        result['hands']=c.execute('select count(*) from hands').fetchone()[0]
        for name,f in queries(candidate):
            cache=ArchiveCache();times=[]
            for _ in range(2):
                start=time.perf_counter();x=cache.get(db,name,f,lambda:explore(c,f),lambda:False);times.append((time.perf_counter()-start)*1000)
            result['queries'][name]=dict(cold_ms=times[0],warm_ms=times[1],sha256=fingerprint(x),n=x.get('count',x.get('n',x.get('total',{}).get('n'))),bytes=len(json.dumps(x)),cache_hits=cache.hits)
            cache.close()
        result['stages']=dict(c.execute('select stage,count(*) from hands group by stage'))
    return result


def append(db,path):
    with closing(connect(db)) as c:
        r=import_paths(c,[path],detailed=True,batch_size=64,workers=3);assert not r[1] and r[2]['hand_errors']==0
        ensure(c);c.execute('PRAGMA wal_checkpoint(TRUNCATE)');return r[2]


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,required=True);p.add_argument('--output',type=Path);p.add_argument('--candidate',action='store_true');p.add_argument('--append',type=Path);a=p.parse_args()
    if a.append:print(json.dumps(append(a.db,a.append)),flush=True)
    else:
        data=run(a.db,a.candidate);a.output.write_text(json.dumps(data,indent=2));print(data['hands'],[(k,round(v['cold_ms'],1),round(v['warm_ms'],2)) for k,v in data['queries'].items()],flush=True)

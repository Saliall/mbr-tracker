"""Read-only, repeatable stress of the actual desktop preview route, aggregate output."""
from pathlib import Path
import argparse
from contextlib import closing
import json
import resource
import sqlite3
import statistics
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from desktop import read_import_snapshot

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('database',type=Path);p.add_argument('--rounds',type=int,default=5)
    a=p.parse_args()
    times=[]; differences=0;rows=0
    with closing(sqlite3.connect(a.database.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        controls={}
        for stage in ('rush','final'):
            for desc in (False,True):
                seq=[r[0] for r in c.execute("SELECT id FROM hands WHERE stage=? AND bb>=40 AND bb<=300 ORDER BY net "+("DESC" if desc else "ASC")+", id ASC",(stage,))]
                for pos in ('first','mid','last'):
                    off={'first':0,'mid':len(seq)//2,'last':max(0,len(seq)-47)}[pos]
                    controls[(stage,desc,pos)]=off,len(seq),seq[off:off+100]
        for j in range(a.rounds):
            for pos in ('mid','last','first'):
                for desc in (bool(j%2),not bool(j%2)):
                    for stage in ('final','rush'):
                        off,n,ids=controls[stage,desc,pos]
                        query=dict(page=True,stage=stage,bb_from=40,bb_to=300,sort='net',chips=True,descending=desc,offset=off)
                        t=time.monotonic()
                        got=read_import_snapshot({'path':a.database,'name':'private'},'explore',query)
                        times.append(time.monotonic()-t)
                        differences+=n!=got['count'] or ids!=[r['id'] for r in got['rows']]
                        rows+=len(got['rows'])
    res=dict(requests=len(times),returned_rows=rows,incorrect_requests=differences,
             median_s=round(statistics.median(times),4),max_s=round(max(times),4),
             p95_s=round(sorted(times)[int(.95*(len(times)-1))],4),
             linux_peak_process_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1))
    print(json.dumps(res));raise SystemExit(bool(differences))

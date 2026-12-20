"""Reproducible, synthetic import benchmarks; only aggregate results leave this run."""
from contextlib import closing
import argparse, json, hashlib, threading, time, sys
from pathlib import Path
import zipfile

def generate(path,size):
    from tools.representative import synthetic
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for i in range(1,size+1,2000):
            z.writestr(f'{i}.txt','\n'.join(synthetic(j) for j in range(i,min(size+1,i+2000))))

def run(path,db,fast):
    import store
    import psutil
    from explorer import explore
    from night_stats import detail
    peak=0;stop=threading.Event()
    p=psutil.Process()
    def sample():
        nonlocal peak
        while not stop.is_set():
            total=0
            for proc in [p,*p.children(recursive=True)]:
                try:total+=proc.memory_info().rss
                except psutil.Error:pass
            peak=max(peak,total)
            stop.wait(.1)
    thread=threading.Thread(target=sample,daemon=True);thread.start()
    opts=dict(batch_size=64,workers=3) if fast else {}
    try:
        with closing(store.connect(db)) as c:
            t=time.perf_counter(); result=store.import_paths(c,[path],detailed=True,**opts); duration=time.perf_counter()-t
            t=time.perf_counter(); repeat=store.import_paths(c,[path],detailed=True,**opts); duplicate=time.perf_counter()-t
            c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
            fingerprints={}
            for table,order in [('hands','id'),('players','hand_id,name'),('stats','hand_id,name,stat'),('final_context','hand_id'),('pokercraft_finishes','tournament')]:
                h=hashlib.sha256()
                for row in c.execute(f'SELECT * FROM {table} ORDER BY {order}'):
                    h.update(json.dumps(tuple(row),ensure_ascii=False,separators=(',',':')).encode());h.update(b'\n')
                fingerprints[table]=h.hexdigest()
            for stage in ('rush','final'):
                for label,fn,f in [('profile',explore,dict(profile_only=True)),('graph',explore,dict(graph_only=True,breakdown=True)),('filter',explore,dict(graph_only=True,research=dict(holding=['AA'],pots='single',post_street='flop',post_action='bets'))),('popup',explore,dict(popup_stats=['RFI','PFR','WTSD'],popup_group='seats')),('matrix',detail,dict(stat='WTSD'))]:
                    fingerprints[stage+label]=hashlib.sha256(json.dumps(fn(c,dict(stage=stage,**f)),sort_keys=True).encode()).hexdigest()
            return dict(audit=result[2],repeat=repeat[2],seconds=duration,duplicate_seconds=duplicate,peak_tree_mib=round(peak/2**20,2),size=db.stat().st_size,
                        integrity=c.execute('PRAGMA quick_check').fetchone()[0],fingerprints=fingerprints)
    finally:
        stop.set();thread.join()

if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    q=argparse.ArgumentParser()
    q.add_argument('archive',type=Path);q.add_argument('--generate',type=int);q.add_argument('--db',type=Path);q.add_argument('--fast',action='store_true')
    a=q.parse_args()
    if a.generate:generate(a.archive,a.generate)
    else:print(json.dumps(run(a.archive,a.db,a.fast)),flush=True)

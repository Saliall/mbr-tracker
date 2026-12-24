"""Private copy migration, source tuple integrity and targeted change accounting."""
import argparse
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import time
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import store


def audit(before, after):
    if after.exists():
        raise ValueError("Choose a NEW output file in a private folder")
    src_uri=before.resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(src_uri,uri=True)) as src, closing(sqlite3.connect(after)) as dst:
        src.backup(dst)
    start=time.monotonic()
    with closing(store.connect(after.resolve().as_uri()+'?mode=rw')) as c:
        seconds=time.monotonic()-start
        c.execute('ATTACH DATABASE ? AS old',(src_uri,))
        def one(q): return c.execute(q).fetchone()[0]
        def split(table):
            return {k:v for k,v in c.execute(f'SELECT stage,count(*) FROM {table}.hands GROUP BY stage')}
        r=dict(before_stages=split('old'),after_stages=split('main'),seconds=round(seconds,2),
               altered_source_hands=one("""SELECT count(*) FROM hands n JOIN old.hands o USING(id) WHERE
               n.raw IS NOT o.raw OR n.digest IS NOT o.digest OR n.net IS NOT o.net OR n.actions IS NOT o.actions
               OR n.board IS NOT o.board OR n.buyin IS NOT o.buyin OR n.played IS NOT o.played OR
               n.tournament IS NOT o.tournament OR n.table_size IS NOT o.table_size OR n.level IS NOT o.level OR n.bb IS NOT o.bb"""),
               id_added=one("SELECT count(*) FROM (SELECT id FROM hands EXCEPT SELECT id FROM old.hands)"),
               id_removed=one("SELECT count(*) FROM (SELECT id FROM old.hands EXCEPT SELECT id FROM hands)"),
               ev_number_changed=one("SELECT count(*) FROM hands n JOIN old.hands o USING(id) WHERE n.ev IS NOT o.ev"),
               stage_rows_changed=one("SELECT count(*) FROM hands n JOIN old.hands o USING(id) WHERE n.stage!=o.stage"),
               ev_status_changes=[list(x) for x in c.execute("""SELECT o.ev_status,n.ev_status,count(*) FROM hands n
               JOIN old.hands o USING(id) WHERE o.ev_status IS NOT n.ev_status GROUP BY 1,2""")])
        r['stats_changed']={s:list(v) for s,*v in c.execute("""WITH
            changed AS (SELECT * FROM stats EXCEPT SELECT * FROM old.stats),
            gone AS (SELECT * FROM old.stats EXCEPT SELECT * FROM stats),
            tally AS (SELECT stat,1 added,0 removed FROM changed UNION ALL SELECT stat,0,1 FROM gone)
            SELECT stat,sum(added),sum(removed) FROM tally GROUP BY stat""")}
        r['integrity']=one('PRAGMA integrity_check')
        r['foreign_key_errors']=len(c.execute('PRAGMA foreign_key_check').fetchall())
        r['markers']=one("SELECT count(*) FROM audit_stage_evidence_state")
    with closing(store.connect(after)) as c:
        r['second_open_total_writes']=c.total_changes
    r['snapshots']=len(list(after.parent.glob(after.name+'.pre-*')))
    return r


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('baseline',type=Path);p.add_argument('fresh_copy',type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.baseline,a.fresh_copy),sort_keys=True,ensure_ascii=False))

"""Private read-only audit2 before/migrated/fresh comparisons; emits counts only.

Usage: python audit2/coordinator/migration_equivalence.py OLD.sqlite3 MIGRATED.sqlite3 FRESH.sqlite3
Prepare both latter DBs with the exact integrated version. This is a transport/
migration equivalence check, not an independent oracle for analytic correctness.
No identifiers or raw hand/finance records are printed or retained in output.
"""
from contextlib import closing
from pathlib import Path
import argparse, json, sqlite3

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('old',type=Path); p.add_argument('migrated',type=Path); p.add_argument('fresh',type=Path)
a=p.parse_args()
uri=lambda path:path.resolve().as_uri()+'?mode=ro'
with closing(sqlite3.connect(uri(a.migrated),uri=True)) as c:
    c.execute('ATTACH DATABASE ? AS old',(uri(a.old),));c.execute('ATTACH DATABASE ? AS fresh',(uri(a.fresh),))
    c.execute('BEGIN')
    def scalar(q):return c.execute(q).fetchone()[0]
    def compare(cols,table,left,right):
        return [scalar(f'SELECT count(*) FROM (SELECT {cols} FROM {left}.{table} EXCEPT SELECT {cols} FROM {right}.{table})'),scalar(f'SELECT count(*) FROM (SELECT {cols} FROM {right}.{table} EXCEPT SELECT {cols} FROM {left}.{table})')]
    # These are source identities and accounting facts, not recalculable model fields.
    raw='id,tournament,table_size,played,buyin,level,bb,raw,digest,board,actions,net'
    participant='hand_id,name,seat,stack,paid,won,cards,folded'
    unchanged={table:compare(cols,table,'old','main') for table,cols in [('hands',raw),('players',participant),('pokercraft_finishes','*'),('tournament_finance','*'),('summary_diagnostics','*')]}
    exact={table:compare('*',table,'main','fresh') for table in ('hands','players','stats','final_context','pokercraft_finishes','tournament_finance','partial_tournaments','ev_diagnostics','summary_diagnostics')}
    stage_changes=[list(r) for r in c.execute('SELECT o.stage,m.stage,count(*) FROM old.hands o JOIN main.hands m USING(id) WHERE o.stage IS NOT m.stage GROUP BY 1,2')]
    ev_changes=[list(r) for r in c.execute('SELECT o.ev_status,m.ev_status,count(*) FROM old.hands o JOIN main.hands m USING(id) WHERE o.ev_status IS NOT m.ev_status OR o.ev IS NOT m.ev GROUP BY 1,2')]
    changed_stats=[list(r) for r in c.execute('WITH new AS (SELECT * FROM main.stats EXCEPT SELECT * FROM old.stats), gone AS (SELECT * FROM old.stats EXCEPT SELECT * FROM main.stats), tally AS (SELECT stat,1 added,0 removed FROM new UNION ALL SELECT stat,0,1 FROM gone) SELECT stat,sum(added),sum(removed) FROM tally GROUP BY stat')]
    r=dict(preserved_source_symmetric_difference=unchanged,migrated_vs_clean_symmetric_difference=exact,stage_changes=stage_changes,ev_changes=ev_changes,changed_stats=changed_stats,integrity=scalar('PRAGMA main.integrity_check'),foreign_key_errors=len(c.execute('PRAGMA main.foreign_key_check').fetchall()))
    print(json.dumps(r,indent=2,ensure_ascii=False))
    assert all(v==[0,0] for v in unchanged.values()),'source or money changed'
    assert all(v==[0,0] for v in exact.values()),'migrated and clean imported database differ'
    assert r['integrity']=='ok' and not r['foreign_key_errors'],'integrity error'

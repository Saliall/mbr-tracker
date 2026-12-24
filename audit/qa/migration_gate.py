"""One-time independent verification of migrating an untouched database copy.
Only aggregate results are printed. Invoke from repository root with PYTHONPATH=.
"""
from pathlib import Path
from contextlib import closing
import argparse
import json
import sqlite3
import time

def parity(db, table):
    """Compare every column on every row on a primary-key join. Avoid exporting IDs."""
    spec=db.execute(f'PRAGMA main.table_info({table})').fetchall()
    cols=[r[1] for r in spec]
    pk=[r[1] for r in sorted(spec,key=lambda r:r[5]) if r[5]]
    # New evidence-derived columns, if any, are not part of legacy raw parity.
    initial={r[1] for r in db.execute(f'PRAGMA orig.table_info({table})')}
    cols=[k for k in cols if k in initial]
    if table=='hands':
        cols=[k for k in cols if k not in ('ev','ev_status','stage')]
    if table=='final_context':
        cols=[k for k in cols if k!='decisions']
    assert pk
    cond=' AND '.join('a.'+k+'=b.'+k for k in pk)
    comp=' OR '.join('a.'+k+' IS NOT b.'+k for k in cols)
    counts=[db.execute(f'SELECT COUNT(*) FROM {s}.{table}').fetchone()[0] for s in ('orig','main')]
    misses=db.execute(f'SELECT COUNT(*) FROM orig.{table} a LEFT JOIN main.{table} b ON {cond} WHERE b.{pk[0]} IS NULL OR {comp}').fetchone()[0]
    assert counts[0]==counts[1] and misses==0, (table,counts,misses)
    return dict(rows=counts[1],differences=misses)
def decision_parity(db):
    # The migration intentionally repairs only Fold-vs-CBet marks, not the
    # position, action, street, ordering, other marks, or original action keys.
    def normalized(raw):
        ds=json.loads(raw)
        for d in ds:
            for field in ('Fold vs flop cbet','Fold vs Turn cbet','Fold vs River cbet'):
                d['marks'].pop(field,None)
        return ds
    n=0
    for a,b in db.execute('SELECT a.decisions,b.decisions FROM orig.final_context a JOIN main.final_context b USING(hand_id) WHERE a.decisions IS NOT b.decisions'):
        n+=1
        assert normalized(a)==normalized(b), 'unrelated changes to stored Final decisions'
    return n

def audit(source,target,verify_existing=False):
    from store import connect
    t=time.monotonic()
    report={}
    source=source.resolve()
    target=target.resolve()
    target.parent.mkdir(parents=True,exist_ok=True)
    if target==source: raise ValueError('Never migrate the source')
    uri=source.as_uri()+'?mode=ro'
    if not verify_existing:
        target.open('xb').close()
        with closing(sqlite3.connect(uri,uri=True)) as src, closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
    elif not target.is_file(): raise ValueError('No existing QA copy')
    with closing(connect(target.as_uri()+'?mode=rw')) as db:
        report['first_connect_changes']=db.total_changes
        report['already_migrated_copy']=verify_existing
        report['version_after']=db.execute('PRAGMA user_version').fetchone()[0]
        db.execute('ATTACH DATABASE ? AS orig',(uri,))
        report['version_before']=db.execute('PRAGMA orig.user_version').fetchone()[0]
        report['parity']={table:parity(db,table) for table in ('hands','players','tournament_finance','pokercraft_finishes','final_context')}
        report['changed_final_decisions_only_cbet_marks']=decision_parity(db)
        report['net_chip_sum']=db.execute('SELECT SUM(net) FROM hands').fetchone()[0]
        report['stage_changed']=db.execute('SELECT COUNT(*) FROM hands h JOIN orig.hands o ON h.id=o.id WHERE h.stage IS NOT o.stage').fetchone()[0]
        report['ev_input_changed']=db.execute('SELECT COUNT(*) FROM hands h JOIN orig.hands o ON h.id=o.id WHERE h.ev IS NOT o.ev OR h.ev_status IS NOT o.ev_status').fetchone()[0]
        report['integrity']=[r[0] for r in db.execute('PRAGMA integrity_check')]
        report['foreign_key_violations']=sum(1 for _ in db.execute('PRAGMA foreign_key_check'))
        assert report['integrity']==['ok'] and report['foreign_key_violations']==0
    with closing(connect(target.as_uri()+'?mode=rw')) as db:
        report['repeat_changes']=db.total_changes
        # A no-op migration must perform no row updates/inserts/deletes on reopening.
        assert db.total_changes==0, ('idempotency',db.total_changes)
    report['elapsed_s']=round(time.monotonic()-t,2)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('target',type=Path)
    p.add_argument('--verify-existing',action='store_true',help='Only for an already created migration-test COPY, never for a live DB')
    a=p.parse_args();print(json.dumps(audit(a.source,a.target,a.verify_existing),indent=2))

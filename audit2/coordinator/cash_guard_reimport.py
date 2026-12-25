"""Rehydrate guard evidence from provided original summary-only ZIP on PRIVATE migrated copy.
No raw data or tournament IDs emitted. Compare with clean import of the same original.
"""
from pathlib import Path
from contextlib import closing
import argparse,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import store
p=argparse.ArgumentParser(description=__doc__);p.add_argument('migrated',type=Path);p.add_argument('fresh',type=Path);p.add_argument('summaries',type=Path);a=p.parse_args()
with closing(store.connect(a.migrated.resolve().as_uri()+"?mode=rw")) as c:
    n=lambda q:c.execute(q).fetchone()[0]
    before=n('select count(*) from tournament_cash_guard');nhand=n('select count(*) from hands')
    _,errors,meta=store.import_paths(c,[a.summaries],batch_size=512,detailed=True)
    c.execute('ATTACH DATABASE ? AS fresh',(a.fresh.resolve().as_uri()+'?mode=ro',))
    results={table:[n(f'select count(*) from (select * from main.{table} except select * from fresh.{table})'),n(f'select count(*) from (select * from fresh.{table} except select * from main.{table})')] for table in ('tournament_cash_guard','tournament_finance')}
    out=dict(guard_rows_before=before,guard_rows_after=n('select count(*) from tournament_cash_guard'),same_hand_count=nhand==n('select count(*) from hands'),summary_count=meta['tournament_summaries'],errors=len(errors),exact_symmetric_difference=results)
    print(json.dumps(out,indent=2)); assert out['same_hand_count'] and not errors and meta['imported']==0 and all(v==[0,0] for v in results.values())

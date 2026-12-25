"""Product-side recording ONLY. Never import this to compute expected values."""
import argparse
import csv
import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from auditio import digest, freeze, gzwrite, jsonl, writej


def capture(db, run, out):
    q=db.execute
    keys=Path(__file__).with_name('stat-names.tsv').read_text().splitlines()[1:]
    names=[s.split('\t')[0] for s in keys]
    with gzwrite(out/'stat_rows.csv.gz') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(('hand_id','player','metric','hits','opportunities'))
        w.writerows(q('select hand_id,name,stat,hits,opps from stats where opps!=0 or hits!=0 order by hand_id,name,stat'))
    jsonl(out/'hands.jsonl.gz',(dict(r) for r in q('select id,tournament,stage,played,buyin,bb,level,net,ev,ev_status,board,actions,digest from hands order by id')))
    jsonl(out/'players.jsonl.gz',(dict(r) for r in q('select * from players order by hand_id,seat')))
    jsonl(out/'decision_contexts.jsonl.gz',(dict(r) for r in q('select * from final_context order by hand_id')))
    jsonl(out/'tournaments.jsonl.gz',(dict(r) for r in q('select s.tournament,s.evidence,f.cost,f.payout,f.conflict from pokercraft_finishes s left join tournament_finance f using(tournament) order by s.tournament')))
    jsonl(out/'ev_diagnostics.jsonl.gz',(dict(r) for r in q('select * from ev_diagnostics order by hand_id')))
    ui={}
    for phase in ('rush','final'):
        print('CAPTURE bridge stage',phase,flush=True)
        ui[phase]=run('explore',{'stage':phase,'chips':True,'breakdown':True,'compare_lines':True})
        ui[phase+'-bbgraph']=run('explore',{'stage':phase,'chips':False,'graph_only':True})
        ui[phase+'-profile']=run('explore',{'stage':phase,'profile_only':True})
        ui[phase+'-activity']=run('night_activity',{'stage':phase})
        ui[phase+'-matrix']={k:run('night_stat_detail',{'stage':phase,'stat':k}) for k in ['@sample',*names]}
    ui['finance']=run('explore',dict(financial=True))
    ui['sessions']=run('explore',dict(sessions=True,session_gap=30))
    ui['session_rows']=[run('explore',dict(session_detail=True,session_id=s['id'],session_gap=30)) for s in ui['sessions']['sessions']]
    ui['transitions']=run('explore',dict(transitions=True))
    from decision_state import pots
    def layers():
        rows=q('select hand_id,name,stack,paid,folded from players order by hand_id,name')
        from itertools import groupby
        for h,prs in groupby(rows,lambda r:r['hand_id']):
            ps={r['name']:dict(stack=r['stack']-r['paid'],paid=r['paid'],folded=r['folded']) for r in prs}
            yield dict(id=h,**pots(ps))
    jsonl(out/'settled_layers.jsonl.gz',layers())
    jsonl(out/'ui_bridge.jsonl.gz',({'surface':k,'payload':v} for k,v in ui.items()))
    return dict(hand_count=q('select count(*) from hands').fetchone()[0],stat_rows=q('select count(*) from stats').fetchone()[0],integrity=q('pragma integrity_check').fetchone()[0],foreign_key_errors=len(q('pragma foreign_key_check').fetchall()))


def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--root',required=True,type=Path);a.add_argument('--gate',required=True,type=Path);a.add_argument('--out',required=True,type=Path);a.add_argument('--product',type=Path,default=Path(__file__).resolve().parents[2]);args=a.parse_args()
    gate=freeze(args.gate,args.root);out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ['LOCALAPPDATA']=str(out/'isolated');sys.path.insert(0,str(args.product.resolve()));import desktop
    sources=[str((args.root/p).resolve()) for p in gate['native_inputs']]
    last=[-1]
    def progress(v):
        if isinstance(v,dict) and 'processed' in v and (v['processed']//500!=last[0] or v.get('import_phase')=='done'):
            print('NATIVE IMPORT',v,flush=True);last[0]=v['processed']//500
    audit=desktop.run('import',sources,report=progress,audit_import=True,import_context={});writej(out/'import.json',audit)
    status=desktop.run('status',{});p=status.pop('path');writej(out/'status.json',{k:v for k,v in status.items() if k!='database_id'})
    with closing(sqlite3.connect(Path(p).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row;record=capture(db,desktop.run,out)
    record.update(gate_sha256=digest(args.gate),files={f.name:digest(f) for f in out.iterdir() if f.is_file()});writej(out/'capture.json',record)
    print(json.dumps({k:v for k,v in record.items() if k!='files'}))
    return int(record['hand_count']!=10000 or audit[2]['stopped'] or audit[2]['hand_errors'] or audit[2]['source_errors'] or record['integrity']!='ok' or bool(record['foreign_key_errors']))

if __name__=='__main__':raise SystemExit(main())

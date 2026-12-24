"""Read-only cross-surface transport check, not an independent poker-stat oracle.

Expected opportunities/hits are sourced from baseline stored ledger; dealt card
classification is parsed independently from original text. This catches mismatched
matrix, selection, pagination, sorting and transport, not a bug shared with the ledger.
No ID, raw hand or player data written to output. Use a private local archive copy.
"""
import argparse
import csv
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
from collections import defaultdict
from contextlib import closing

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from explorer import explore
from night_stats import detail
from line_filters import register
from stack_analytics import register as stack_register

RANK='23456789TJQKA'
DEAL=re.compile(r'^Dealt to Hero \[\s*([2-9TJQKA][cdhs])\s+([2-9TJQKA][cdhs])\s*\]\s*$',re.M)

def holding(raw):
    m=DEAL.search(raw)
    if not m or m[1]==m[2]:return None
    a,b=sorted(m.groups(),key=lambda x:RANK.index(x[0]),reverse=True)
    return a[0]+b[0]+('' if a[0]==b[0] else 's' if a[1]==b[1] else 'o')

def check(args):
    t=time.monotonic(); failures=[]; records=[]; assertions=0
    stat_register=Path(__file__).resolve().parents[1]/'STAT_REGISTER.tsv'
    with stat_register.open(encoding='utf-8',newline='') as f:keys=[r['key'] for r in csv.DictReader(f,delimiter='\t')]
    with closing(sqlite3.connect(args.db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.row_factory=sqlite3.Row;register(c);stack_register(c)
        for stage in ['rush','final']:
            deals={r[0]:(r[1],holding(r[2])) for r in c.execute("SELECT id,played,raw FROM hands WHERE stage=?",(stage,))}
            stored=defaultdict(list)
            for i,key,h,o in c.execute("SELECT s.hand_id,s.stat,s.hits,s.opps FROM stats s JOIN hands h ON h.id=s.hand_id WHERE h.stage=? AND s.name='Hero' AND s.opps>0",(stage,)):
                stored[key].append((i,h,o))
            for key in keys:
                data=stored[key];classes=defaultdict(lambda:{'hits':0,'opportunities':0,'hands':0})
                for i,h,o in data:
                    hand=deals[i][1]
                    if hand:
                        cls=classes[hand];cls['hits']+=h;cls['opportunities']+=o;cls['hands']+=1
                expected={'seen':len(data),'hits':sum(r[1] for r in data),'opportunities':sum(r[2] for r in data),'known_hands':sum(k['hands'] for k in classes.values()),'known_hits':sum(k['hits'] for k in classes.values()),'known_opps':sum(k['opportunities'] for k in classes.values()),'classes':dict(classes)}
                d=detail(c,{'stage':stage,'stat':key}); assertions+=1
                if args.mutate=='matrix' and stage=='rush' and key=='RFI': d['hits']+=1
                ok=all(d[k]==v for k,v in expected.items())
                if not ok:failures.append({'stage':stage,'stat':key,'check':'matrix_totals_and_class_buckets'})
                rec={'stage':stage,'stat':key,'matrix':ok,'ledger_rows':len(data),'class_buckets':len(classes),'pages_checked':0,'id_sets_ok':True}
                # Include highest-opportunity, least common, and explicit empty class
                # to cover three class states without pretending exhaustive combinations.
                selected=[]
                if classes:
                    ranked=sorted(classes,key=lambda k:(classes[k]['opportunities'],k));selected.extend([ranked[0],ranked[-1]])
                selected.extend([k for k in ['AA','72o','AKs','32o'] if k not in classes][:1])
                for cls in [None]+list(dict.fromkeys(selected)):
                    for mode in ('hits','opportunities','missed'):
                        elig=[i for i,h,o in data if (cls is None or deals[i][1]==cls) and (mode=='opportunities' or mode=='hits' and h>0 or mode=='missed' and o>h)]
                        # canonical played descending, ID ascending tie; no use of tracker ordering code
                        elig.sort();elig.sort(key=lambda i:deals[i][0] or '',reverse=True)
                        query={'stage':stage,'stat':key,'stat_outcome':mode,'page':True,'sort':'played','descending':True,'chips':True,'compact_history':False}
                        if cls:query['popup_scope']={'holding':cls}
                        seen=[];total=None
                        for off in range(0,max(1,len(elig)),100):
                            page=explore(c,dict(query,offset=off));rec['pages_checked']+=1;total=page['count'];seen.extend(r['id'] for r in page['rows'])
                        if args.mutate=='page' and stage=='rush' and key=='RFI' and mode=='opportunities' and cls is None and seen:seen[0]='synthetic mutation sentinel'
                        assertions+=1
                        if seen!=elig or total!=len(elig):
                            failures.append({'stage':stage,'stat':key,'class':cls,'mode':mode,'expected_count':len(elig),'actual_count':total,'matched_order':seen==elig});rec['id_sets_ok']=False
                records.append(rec)
                if args.progress and len(records)%20==0:print('stat scopes complete',len(records),'failures',len(failures),flush=True)
    return {'scope':'stored-ledger transport, independent raw holding parsing; not mathematical validation of the ledger','seconds':round(time.monotonic()-t,3),'mutant':args.mutate,'stat_keys':len(keys),'stat_stage_scopes':len(records),'assertions':assertions,'pages':sum(r['pages_checked'] for r in records),'failures':failures,'records':records}

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--mutate',choices=['matrix','page']);p.add_argument('--progress',action='store_true');args=p.parse_args();r=check(args);args.out.write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='records'},ensure_ascii=False));sys.exit(bool(r['failures']))

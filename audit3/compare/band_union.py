"""Supplemental exact ID sets using real per-BB native UI requests and an explicit union.
The composed query is not represented as a single clickable UI filter. Delta sign is reversed
only here (oracle EV - net, native net - EV), leaving the baseline comparator untouched.
"""
import argparse,json,sys
from contextlib import closing
from fractions import Fraction
from pathlib import Path
from auditio import digest,freeze,readj,gzwrite,writej
from diff import Ledger,exact_ids
from selection_diff import Wide
def main():
 a=argparse.ArgumentParser(description=__doc__)
 for name in ('root','gate','product','actual','out'):a.add_argument('--'+name,required=True,type=Path)
 x=a.parse_args();freeze(x.gate,x.root);assert json.loads((x.actual/'capture.json').read_text())['gate_sha256']==digest(x.gate)
 sys.path.insert(0,str(x.product.resolve()));from explorer import explore;import store
 db=x.actual/'isolated/MBRTracker/tracker.sqlite3';H={v['id']:v for v in readj(x.actual/'hands.jsonl.gz')};bb=sorted({v['bb'] for v in H.values()})
 oprev={'le':'ge','ge':'le','eq':'eq'};Q=(q for fold in ('frozen-v2','frozen-ev-v2') for q in readj(x.root/'audit3/sets'/fold/'selections.jsonl.gz'));x.out.mkdir(parents=True,exist_ok=False);nn=0;bad=[]
 with closing(store.connect(db,migrate=False)) as c,gzwrite(x.out/'differences.jsonl.gz') as f,gzwrite(x.out/'actual-ids.jsonl.gz') as rec:
  c.execute('pragma query_only=ON');l=Ledger(f)
  for q in Q:
   where=q['where'];key=q['key']
   if not isinstance(where,list):continue
   name,op,v=where
   if name not in ('net_bb','ev_bb','delta_bb','delta') or op not in ('le','ge','eq'):continue
   nn+=1;ids=[];terms=bb if name.endswith('_bb') else [None];field=name.removesuffix('_bb');cmp=oprev[op] if field=='delta' else op
   for phase in ('rush','final'):
    for blind in terms:
     z={'stage':phase,'page':True,'sort':'played','descending':False}
     if blind is not None:z.update(bb_from=blind,bb_to=blind)
     bound=Fraction(v)*(blind or 1)*(-1 if field=='delta' else 1);assert bound.denominator==1
     if cmp in ('le','eq'):z[field+'_max']=int(bound)
     if cmp in ('ge','eq'):z[field+'_min']=int(bound)
     d=explore(Wide(c),z);assert len(d['rows'])==d['count'];ids.extend(r['id'] for r in d['rows'])
   # Sorting the disjoint unions by time + ID is part of the composed observer, not native global UI.
   ids.sort(key=lambda i:(H[i]['played'],i));exact_ids(l,'frozen:'+key,q['ids'],ids)
   def val(h):
    if field!='net' and h['ev_status'] not in ('actual','river','adjusted'):return None
    n=h['net'] if field=='net' else h['ev'] if field=='ev' else h['ev']-h['net']
    return n/(h['bb'] if name.endswith('_bb') else 1)
   matched=[]
   for i,h in H.items():
    n=val(h)
    if n is not None and (n==v if op=='eq' else n>=v if op=='ge' else n<=v):matched.append(i)
   matched.sort(key=lambda i:(H[i]['played'],i));exact_ids(l,'native-ledger:'+key,matched,ids)
   if ids!=q['ids']:bad.append({'key':key,'missing':len(set(q['ids'])-set(ids)),'extra':len(set(ids)-set(q['ids']))})
   rec.write(json.dumps({'key':key,'ids':ids},separators=(',',':'))+'\n')
 writej(x.out/'summary.json',dict(queries=nn,checked=l.checked,mismatches=l.counts,nonidentical_to_primary=bad,total=sum(l.counts.values())))
 print(nn,'composed checks;',len(bad),'different frozen sets');return int(bool(l.counts))
if __name__=='__main__':raise SystemExit(main())

"""Two orthogonal native semantics: the research All-in predicate and actual EV sort keys."""
import argparse,collections,contextlib,json,sys
from pathlib import Path
from auditio import digest,freeze,gzwrite,readj,writej
from diff import exact_ids,Ledger
from selection_diff import Wide
def main():
 a=argparse.ArgumentParser(description=__doc__)
 for name in ('root','gate','product','actual','out'):a.add_argument('--'+name,required=True,type=Path)
 x=a.parse_args();freeze(x.gate,x.root);assert json.loads((x.actual/'capture.json').read_text())['gate_sha256']==digest(x.gate);sys.path.insert(0,str(x.product.resolve()));from explorer import explore;import store
 h={v['id']:v for v in readj(x.actual/'hands.jsonl.gz')};z={q['key']:q for f in ('frozen-v2','frozen-ev-v2') for q in readj(x.root/'audit3/sets'/f/'selections.jsonl.gz') if q['key'].startswith(('allin:','sort:ev'))}
 x.out.mkdir(parents=True,exist_ok=False);details=[]
 with contextlib.closing(store.connect(x.actual/'isolated/MBRTracker/tracker.sqlite3',migrate=False)) as c,gzwrite(x.out/'differences.jsonl.gz') as fc,gzwrite(x.out/'actual-ids.jsonl.gz') as fd:
  l=Ledger(fc);c.execute('pragma query_only=ON')
  for key,q in z.items():
   for s in ('rush','final'):
    payload={'stage':s,'page':True,'descending':False,'sort':'played'};ns=key.split(':');gold=[i for i in q['ids'] if h[i]['stage']==s]
    if ns[0]=='allin':
     tree={'kind':'allin'};tree=tree if ns[1]=='True' else dict(kind='not',items=[tree]);payload['research']={'tree':{'v':1,**tree}}
    else:payload.update(descending=ns[2]=='desc',chips=ns[1]=='ev',sort='ev')
    got=explore(Wide(c),payload);ids=[r['id'] for r in got['rows']];assert len(ids)==got['count'];exact_ids(l,'frozen:'+key+':'+s,gold,ids)
    inv=0;bad_tie=0
    if ns[0]=='sort':
     def score(i):return h[i]['ev']/(1 if ns[1]=='ev' else h[i]['bb'])
     native=sorted(sorted(i for i,v in h.items() if v['stage']==s),key=score,reverse=(ns[2]=='desc'));exact_ids(l,'native-rank:'+key+':'+s,native,ids)
     inv=sum((score(j)>score(i) if ns[2]=='desc' else score(j)<score(i)) for i,j in zip(ids,ids[1:]));bad_tie=sum((i>j and score(j)==score(i)) for i,j in zip(ids,ids[1:]))
    details.append(dict(key=key,stage=s,n=len(ids),missing=sorted(set(gold)-set(ids)),extra=sorted(set(ids)-set(gold)),same_order=ids==gold,inversions=inv,misordered_native_ties=bad_tie))
    fd.write(json.dumps(dict(key=key,stage=s,ids=ids),separators=(',',':'))+'\n')
 writej(x.out/'summary.json',dict(details=details,checked=l.checked,mismatches=l.counts));print([(r['key'],r['stage'],r['n'],len(r['missing']),len(r['extra']),r['inversions'],r['misordered_native_ties']) for r in details])
if __name__=='__main__':main()

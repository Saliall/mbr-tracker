"""Compare exact independent memberships against native product filters and order.
Fast unpaginated path changes ONLY the UI's fixed LIMIT for full ID recording; control
sentinels separately walk unmodified native pages including over the 100-row boundary.
"""
import argparse
import collections
from contextlib import closing
import json
from pathlib import Path
import sys
from auditio import digest,freeze,gzwrite,readj,writej
from diff import Ledger,exact_ids
from filter_adapter import req,NotExposed


class Wide:
    def __init__(self,c):self.c=c
    def __getattr__(self,n):return getattr(self.c,n)
    def execute(self,sql,params=()):return self.c.execute(sql.replace('LIMIT 100 OFFSET ?', 'LIMIT -1 OFFSET ?'),params)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',required=True,type=Path);p.add_argument('--gate',required=True,type=Path);p.add_argument('--actual',required=True,type=Path);p.add_argument('--product',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--selections',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--shards',type=int,default=1);p.add_argument('--shard',type=int,default=0);args=p.parse_args()
    if not 0<=args.shard<args.shards:raise ValueError('invalid shard')
    freeze(args.gate,args.root);assert json.loads((args.actual/'capture.json').read_text())['gate_sha256']==digest(args.gate)
    sys.path.insert(0,str(args.product.resolve()));from explorer import explore;import store
    args.out.mkdir(parents=True,exist_ok=False);database=args.actual/'isolated/MBRTracker/tracker.sqlite3'
    unavailable={};cases=0
    phases={r['id']:r['stage'] for r in readj(args.actual/'hands.jsonl.gz')}
    with closing(store.connect(database,migrate=False)) as c,gzwrite(args.out/'differences.jsonl.gz') as out,gzwrite(args.out/'actual_ids.jsonl.gz') as rec:
        l=Ledger(out);mem=collections.OrderedDict();c.execute('pragma query_only=ON')
        for i,query in enumerate(readj(args.selections)):
            if i%args.shards!=args.shard:continue
            key=query['key'];where=query['where'];order=query['order'];cases+=1
            try:
                calls={s:req(where,s,order) for s in ('rush','final')}
                actual={}
                for s,payload in calls.items():
                    if payload is None:actual[s]=[];continue
                    h=json.dumps(payload,sort_keys=True)
                    if h not in mem:
                        got=explore(Wide(c),payload);ids=[r['id'] for r in got['rows']]
                        assert len(ids)==got['count'],(key,'unpaginated count',len(ids),got['count'])
                        # Tournament history is one mixed-stage source. Partition by recorded stage exactly once.
                        mem[h]=[r['id'] for r in got['rows'] if r['stage']==s] if payload.get('tournament') else ids
                        if len(mem)>250:mem.popitem(last=False)
                    actual[s]=mem[h]
                    if key in ('all','stage:Rush','stage:Final','pre:open','sort:net:desc','holding:AA'):
                        real=[];offset=0
                        while True:
                            page=explore(c,dict(payload,offset=offset));real.extend(r['id'] for r in page['rows']);offset+=100
                            if offset>=page['count']:break
                        exact_ids(l,key+'/native-pages/'+s,mem[h],real)
                merged=actual['rush']+actual['final'];exact_ids(l,key,query['ids'],merged,False)
                for s,ids in actual.items():
                    expected=[x for x in query['ids'] if phases.get(x)==s];l.eq('stage-order',key+'/'+s,expected,ids)
                rec.write(json.dumps(dict(key=key,ids=actual),separators=(',',':'))+'\n')
            except NotExposed as e:unavailable[key]=str(e)
    summary=dict(inputs=cases,not_exposed=unavailable,checked=dict(l.checked),differences=dict(l.counts),total=sum(l.counts.values()));writej(args.out/'summary.json',summary);print(cases,'queries;',len(unavailable),'not exposed;',summary['total'],'differences');return int(bool(l.counts))

if __name__=='__main__':raise SystemExit(main())

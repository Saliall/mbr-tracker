"""POST-FREEZE: native summary/finance bridge comparison. Input read only."""
import gzip,json,sys
from fractions import Fraction as F
from collections import defaultdict
from pathlib import Path
def j(p):return list(map(json.loads,gzip.open(p,'rt')))
def approximately(a,b):
    if a is None or b is None:return a==b
    return abs(float(a)-float(b))<=1e-10+abs(float(b))*1e-12
def record(target,actual,errors,key):
    if not approximately(target,actual):errors.append(dict(key=key,want=str(target),got=actual))
def main(expected,observed,out):
    expected_rows=j(expected/'finance.jsonl.gz');e={t['tournament']:t for t in expected_rows};a={r['tournament']:r for r in j(observed/'tournaments.jsonl.gz')}
    errors=[];n=0;by_limit=defaultdict(list)
    if set(e)!=set(a):errors.append(dict(missing=sorted(set(e)-set(a)),extra=sorted(set(a)-set(e))))
    for k in sorted(set(e)&set(a)):
        for f,cf in [('cost_cents','cost'),('payout_cents','payout')]:
            record(e[k][f],a[k][cf],errors,[k,cf]);n+=1
        raw=json.loads(a[k]['evidence'])
        record(e[k]['place'],raw[3],errors,[k,'place']);record(e[k]['players'],raw[2],errors,[k,'players']);n+=2
        by_limit[e[k]['limit_cents']].append(e[k])
    f=next(r for r in j(observed/'ui_bridge.jsonl.gz') if r['surface']=='finance')['payload']
    def summary(rows):
        c=sum(r['cost_cents'] for r in rows);p=sum(r['payout_cents'] for r in rows);m=len(rows)
        return {'cost':c,'payout':p,'profit':p-c,'count':m,'roi':F(100*(p-c),c),'average':F(p-c,m)}
    record(len(e),f['known'],errors,'known')
    for v in f['rows']:
        b=v['buyin']
        for k,r in summary(by_limit[b]).items():record(r,v[k],errors,[b,k])
    for k,r in summary(expected_rows).items():record(r,f['total'][k],errors,['total',k])
    g=[[0,0]];total=0
    for i,r in enumerate(sorted(expected_rows,key=lambda r:(r['start'],r['tournament'])),1):
        total+=r['net_cents'];g.append([i,total])
    for i,(l,r) in enumerate(zip(g,f['graph'])):
        if l!=r:errors.append(dict(key=['graph',i],want=l,got=r))
    if len(g)!=len(f['graph']):errors.append(dict(key='graph-count',want=len(g),got=len(f['graph'])))
    report=dict(summary_count=len(e),native_count=len(a),native_individual_checks=n,bridge_limit_groups=len(f['rows']),bridge_total_groups=1,
        bridge_graph_points=len(g),bridge_scalar_comparisons=1+6*(len(f['rows'])+1),errors=errors,observed_finance_total=f['total'])
    out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

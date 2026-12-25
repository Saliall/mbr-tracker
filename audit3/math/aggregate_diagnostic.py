"""POST-FREEZE alternate estimand including declared actual fallback. Independent of native aggregation.
The supplied retrospective diagnostic file includes only prior primary disagreements;
its separately reconstructed alternative is used, not its tracker value or match field.
"""
import json,gzip,sys
from fractions import Fraction as F
from pathlib import Path
def j(p):return list(map(json.loads,gzip.open(p,'rt')))
def work(frozen,retrofile,actual,out):
 golden=j(frozen/'hands.jsonl.gz');retro={x['id']:x for x in j(retrofile)};observed={x['surface']:x['payload'] for x in j(actual/'ui_bridge.jsonl.gz')};errors=[];count=0
 def check(k,w,g):
    nonlocal count
    count+=1
    if w is None or g is None:ok=w==g
    else:ok=abs(float(w)-float(g))<=1e-8+1e-12*abs(float(w))
    if not ok:errors.append(dict(key=k,wanted=str(w),observed=g))
 groups={}
 for stage in ('Rush','Final'):
    points=[[F(),F(),F(),F()]];unresolved=0;prefix=[F()]*4
    rr=sorted([r for r in golden if r['stage']==stage],key=lambda r:(r['dt'],r['id']))
    for r in rr:
        e=r['alternative_ev_net']['fractional']
        if e is None and r['id'] in retro:
            d=retro[r['id']];e=d['alternate'] if d['alternate'] is not None else d['value']
        if e is None:unresolved+=1;e=F(r['net'])
        else:e=F(e)
        x=F(r['net']);prefix=[prefix[0]+x,prefix[1]+e,prefix[2]+x/r['bb'],prefix[3]+e/r['bb']];points.append(prefix)
    key=stage.lower();n=len(rr)
    for surf,i,jj in ((key,0,1),(key+'-bbgraph',2,3)):
        for t,x,y in observed[surf]['graph']:
            check([surf,t,'net'],points[t][i],x);check([surf,t,'EV fallback'],points[t][jj],y)
    agg={'n':n,'chips':prefix[0],'ev':prefix[1],'unresolved':unresolved,'bb100':100*prefix[2]/n,'evbb100':100*prefix[3]/n}
    groups[stage]={k:str(v)for k,v in agg.items()}
    for surf in (key,key+'-profile',key+'-bbgraph'):
        aa=observed[surf]['summary']
        for k,v in agg.items():check([surf,k],v,aa[k])
 res=dict(checks=count,errors=errors,independent_alternative_postfreeze=True,groups=groups)
 out.write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print({k:v if k!='errors' else len(v)for k,v in res.items()})
if __name__=='__main__':work(*map(Path,sys.argv[1:]))

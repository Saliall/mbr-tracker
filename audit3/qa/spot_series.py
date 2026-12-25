"""Orthogonal checkpoints for all player rows, cumulative graphs and both session boundaries."""
import argparse,gzip,json,re
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
from validate import parse,blobs

def rows(p):return map(json.loads,gzip.open(p,'rt'))
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--hands',required=True);a.add_argument('--sets',type=Path,required=True);a.add_argument('--out',type=Path,required=True);arg=a.parse_args();facts={};hands=[];count=Counter();errors=Counter();examples=[]
 def eq(k,key,x,y):
    count[k]+=1
    if x!=y:
        errors[k]+=1
        if len(examples)<30:examples.append([k,key,str(x),str(y)])
 for f,b in blobs([arg.hands]):
    for c in re.split(r'(?m)(?=^Poker Hand #)',b):
        if not c.strip():continue
        r=parse(c);stage={5:'Rush',9:'Final'}[r['cap']];sid=sorted(r['seats']);seq=sid[sid.index(r['btn']):]+sid[:sid.index(r['btn'])];fset={p for s,p in r['allin_decisions']}
        stake=F(re.search(r"Mystery Battle Royale \$([^ ]+)",c)[1]);active=set(r['initial'])-set(r['folded']);sd=len(active)>1 and 'Hero' in active
        labels=['SB','BB'] if len(seq)==2 else ['BTN','SB','BB']+{3:[],4:['CO'],5:['HJ','CO'],6:['UTG','HJ','CO'],7:['UTG','LJ','HJ','CO'],8:['UTG','UTG+1','LJ','HJ','CO'],9:['UTG','UTG+1','MP','LJ','HJ','CO']}[len(seq)]
        for j,s in enumerate(seq):
            n,v=r['seats'][s];facts[r['hid'],n]=(v,r['put'].get(n,0),r['winners'].get(n,0),r['nets'][n],n in fset,s,j)
            if n=='Hero':pos=labels[j]
        hands.append((r['dt'],r['hid'],r['nets']['Hero'],F(r['nets']['Hero'],r['bb']),sd,stage,str(stake),pos,r['tid']))
 for p in rows(arg.sets/'profiles-by-hand.jsonl.gz'):
    k=p['id'],p['player'];v=facts[k]
    for i,field in enumerate(('start','paid','collected','net','own_allin','seat','button_offset')):eq('profile:'+field,k,v[i],p[field])
 by=defaultdict(list);episodes=defaultdict(list);hands.sort()
 for row in hands:
    for key in ('all','stage:'+row[5],'buyin:'+row[6],'position:'+row[7]):by[key].append(row)
 for mode in ('gt','ge'):
    for idx,row in enumerate(hands):
        gap=(row[0]-hands[idx-1][0]).total_seconds() if idx else None
        if idx==0 or (gap>1800 if mode=='gt' else gap>=1800):episodes[mode].append([])
        episodes[mode][-1].append(row)
 for s in rows(arg.sets/'sessions.jsonl.gz'):
    k=s['rule'];i=s['i']-1;rows0=episodes[k][i];ids=[v[1] for v in rows0];eq('session:IDs/order',(k,i),ids,s['ids']);eq('session:net',(k,i),sum(v[2] for v in rows0),s['aggregate']['net']);eq('session:duration',(k,i),(rows0[-1][0]-rows0[0][0]).total_seconds(),s['duration_s'])
 sums=defaultdict(lambda:[0,F(),0,0]);ns=Counter()
 for g in rows(arg.sets/'graphs.jsonl.gz'):
    name=g['scope'];j=g['i'];ns[name]+=1;row=by[name][j-1];acc=sums[name];acc[0]+=row[2];acc[1]+=row[3];acc[2 if row[4] else 3]+=row[2]
    eq('graph:ID',(name,j),row[1],g['id'])
    for n,field in enumerate(('chips','bb','showdown','nonshowdown')):eq('graph:'+field,(name,j),acc[n],F(g[field]))
 for name,table in by.items():eq('graph:scope cardinality',name,len(table),ns[name])
 report=dict(checks=count,discrepancies=errors,examples=examples,total=sum(count.values()));arg.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(count,errors,examples[:3])
if __name__=='__main__':main()

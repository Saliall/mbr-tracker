#!/usr/bin/env python3
"""python verify_stats.py hands.txt output_dir [--expect-hands 10000]"""
from pathlib import Path
from collections import Counter, defaultdict
from contextlib import contextmanager, ExitStack
from fractions import Fraction
import argparse, csv, gzip, hashlib, io, json
from pokerstats import BASE,calc
from rawhh import read,STREETS
@contextmanager
def tab(path,columns):
    with open(path,'wb') as f, gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0,compresslevel=6) as z, io.TextIOWrapper(z,encoding='utf-8',newline='') as t:
        writer=csv.writer(t,lineterminator='\n');writer.writerow(columns); yield writer.writerow

def holding(cards):
    if not cards or len(cards)!=2:return None
    r='23456789TJQKA';a,b=cards
    if r.index(a[0])<r.index(b[0]):a,b=b,a
    return a[0]+b[0]+('' if a[0]==b[0] else ('s' if a[1]==b[1] else 'o'))
def depth(chips,bb):
    return next((str(i) for i in [3,5,8,10,12,15,20,25,30,40,60,100] if chips<i*bb),'inf')
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(path,out,count=None):
    out.mkdir(parents=True,exist_ok=True); seen=set(); named=set(BASE)
    if len(BASE)!=57 or len(named)!=57:raise ValueError('metric registry')
    ump=defaultdict(lambda:[0,0]);actual_names=set();height=0;pooled=0;rows=0;decisions=0;strata=Counter()
    def agg(scope,axis,value,metric,z):
        rr=ump[scope,axis,value,metric];rr[0]+=z[0];rr[1]+=z[1]
    with ExitStack() as stack:
        hp=stack.enter_context(tab(out/'hand_player.csv.gz',['hand_id','player','metric','hits','opportunities']))
        dim=stack.enter_context(tab(out/'dimensions.csv.gz',['hand_id','player','tournament','stage','date','position','players','bb','buyin','stack','effective','effective_bb','holding_known_at_end']))
        acts=stack.enter_context(tab(out/'decisions.csv.gz',['hand_id','player','street','index','action','chips_before','live_to_price','amount_to_call','amount_put','price_before','to','all_in','raise_legal','pot_before','live_n','active_n','actor_position','relative_among_active','prior_aggressor','current_aggressor']))
        for h in read(path):
            if h.id in seen: raise ValueError(f'duplicate {h.id}')
            seen.add(h.id);height+=1;pooled+=len(h.start); data=calc(h); axes={}
            for p in h.start:
                eff=min(h.start[p],max(v for x,v in h.start.items() if x!=p)); effbb=Fraction(eff,h.bb);d=depth(eff,h.bb);hand=holding(h.hole.get(p))
                dim([h.id,p,h.tid,h.stage,h.date,h.pos[p],len(h.start),h.bb,h.limit,h.start[p],eff,str(effbb),hand or 'unknown'])
                axes[p]=[('all','*'),('stage',h.stage),('position',h.pos[p]),('effective_bound_excl',d),('buyin',h.limit),('bb',str(h.bb)),('players',str(len(h.start))),
                        ('stage.position',h.stage+':'+h.pos[p]),('stage.depth.position',h.stage+':'+d+':'+h.pos[p]),('holding_at_end',hand or 'unknown')]
            for (p,metric),z in sorted(data.items()):
                if not (0<=z[0]<=z[1] and z[1]>0): raise AssertionError((h.id,p,metric,z))
                actual_names.add(metric);hp([h.id,p,metric,*z]);rows+=1
                agg('actor','name',p,metric,z)
                for axis,value in axes[p]:agg('Hero' if p=='Hero' else 'others',axis,value,metric,z)
            strata[h.stage]+=1
            prev=''
            # Relative position here means last/first/middle of all active players' natural seat order (not a promise of future action).
            sby={p:s for s,p in h.seat.items()}
            for st in STREETS:
                cur=''
                for i,x in enumerate(h.actions[st]):
                    order=sorted(x.awake,key=lambda p:(sby[p]-h.button-1)%h.nmax)
                    rel='only' if len(order)==1 else 'first' if x.who==order[0] else 'last' if x.who==order[-1] else 'middle'
                    acts([h.id,x.who,st,i,x.verb,x.chips[x.who],x.paid[x.who],x.due,x.cost,x.price,x.to,int(x.allin),int(x.raisable),x.pot,len(x.live),len(x.awake),h.pos[x.who],rel if st!='Preflop' else 'N/A',prev,cur]);decisions+=1
                    if x.verb in ('bets','raises'):cur=x.who
                prev=cur
    if count is not None and height!=count:raise ValueError(f'{height} hands, expected {count}')
    # Explicit Hero/all 0/0 records for registered stats absent across the entire corpus.
    for k in BASE:ump['Hero','all','*',k]
    with tab(out/'totals.csv.gz',['scope','axis','bucket','metric','hits','opportunities','rate_fraction']) as write:
        for (*keys,),z in sorted(ump.items()):
            write([*keys,*z,str(Fraction(*z)) if z[1] else 'NA'])
    fn=['hand_player.csv.gz','dimensions.csv.gz','decisions.csv.gz','totals.csv.gz']
    manifest={'input_sha256':sha(path),'unique_hands':height,'player_hands':pooled,'decisions':decisions,'nonzero_opportunity_rows':rows,'stages':dict(strata),'named_metrics':BASE,'unobserved_named_metrics':sorted(named-actual_names),'extra_observed_metrics':sorted(actual_names-named),'files':{f:{'bytes':(out/f).stat().st_size,'sha256':sha(out/f)} for f in fn}}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return manifest
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('hands',type=Path);a.add_argument('out',type=Path);a.add_argument('--expect-hands',type=int)
    o=a.parse_args();print(json.dumps(run(o.hands,o.out,o.expect_hands),indent=2,ensure_ascii=False))

"""Third calculation of hero net and same-street locked pots (fractions, public cards only)."""
import argparse,json,re
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from rules import RANK,SUITS,score
from validate import blobs,parse

def layers(r):
    pools=[];level=0
    for b in sorted(set(r['put'].values())-{0}):
        contributors={k for k,v in r['put'].items() if v>=b}
        eligible=contributors-set(r['folded']);amount=(b-level)*len(contributors);level=b
        if pools and pools[-1][1]==eligible:pools[-1]=(pools[-1][0]+amount,eligible)
        else:pools.append((amount,eligible))
    return pools

def quote(r):
    streets={s for s,n in r['allin_decisions']}
    if len(streets)!=1 or not streets<={2,3} or 'Hero' in r['folded']:return
    s=next(iter(streets));pools=layers(r);live=set(r['initial'])-set(r['folded'])
    if len(live)<2 or not live<=r['holes'].keys():return
    if any(t>s and k!='check' for t,n,k,a in r['actions']):return
    prefix=r['board'][:{2:3,3:4}[s]];dead=set(prefix)
    for h in r['holes'].values():dead.update(h)
    deck=sorted({v+c for v in RANK for c in SUITS}-dead); seatmax=max(r['seats'])
    btn=r['btn'];clock=[n for sid,(n,v) in sorted(r['seats'].items(),key=lambda kv:(kv[0]-btn-1)%seatmax)]
    fair=Fraction();integer=0;runouts=0
    for draw in combinations(deck,5-len(prefix)):
        runouts+=1;res={p:score(tuple(sorted(prefix+list(draw)+r['holes'][p]))) for p in live}
        for size,eligible in pools:
            best=max(res[n] for n in eligible);w=[n for n in clock if n in eligible and res[n]==best]
            if 'Hero' in w:
                fair+=Fraction(size,len(w));integer+=size//len(w)+(w.index('Hero')<size%len(w))
    fair=fair/runouts-r['put']['Hero'];chip=Fraction(integer,runouts)-r['put']['Hero']
    return dict(hand=r['hid'],stage=r['cap'],live=len(live),lock_street=s,board=prefix,
                holdings={p:r['holes'][p] for p in sorted(live)},hero_contribution=r['put']['Hero'],
                layers=[(a,sorted(k)) for a,k in pools],possible_runouts=runouts,
                expected_hero_net_fair=str(fair),expected_hero_net_integer_awards=str(chip),actual_net=r['nets']['Hero'])
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--hands',nargs='+',required=True);a.add_argument('--out',required=True)
    a.add_argument('--per-case',type=int,default=3);args=a.parse_args();sel=[];seen=Counter();nets=Counter();bbnet=Fraction()
    for f,b in blobs(args.hands):
        for chunk in re.split(r'(?m)(?=^Poker Hand #)',b):
            if not chunk.strip():continue
            r=parse(chunk);n=r['nets']['Hero'];bbnet+=Fraction(n,r['bb']);nets['all']+=n;nets[str(r['cap'])]+=n
            lock={s for s,n in r['allin_decisions']};st=next(iter(lock)) if len(lock)==1 else None
            if st not in (2,3):continue
            live=set(r['initial'])-set(r['folded']);key=(st,min(len(live),3),len(layers(r))>1)
            if seen[key]>=args.per_case:continue
            v=quote(r)
            if v:sel.append(v);seen[key]+=1
    data=dict(spots=sel,tally={str(k):v for k,v in seen.items()},net_chips=dict(nets),sum_net_bb=str(bbnet))
    Path(args.out).write_text(json.dumps(data,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in data.items() if k!='spots'},indent=2))
if __name__=='__main__':main()

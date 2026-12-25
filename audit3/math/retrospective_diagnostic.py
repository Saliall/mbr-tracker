"""POST-FREEZE sensitivity diagnostic. Never changes the primary frozen expectations.
Derive a rival ex-post conditional, fractional-pot estimand from raw, not tracker code.
Disclosure: added after product comparison specifically to explain model divergence.
"""
import json,gzip,sys
from fractions import Fraction as F
from collections import defaultdict, Counter
from pathlib import Path
from ledgers import parse_hand, Engine, canon
from build import blocks
def fraction_award(hist,ix,amount):
    return sum((F(v*amount,k.bit_count()) for k,v in hist.items() if k>>ix&1),F())/sum(hist.values())
def diagnostic(g,e,hero='Hero'):
    live=set(g['stacks'])-set(g['folds']);paid=g['paid'];holes={k:v for k,v in g['holes'].items() if k in live}
    A=set(q for q in live if g['stacks'][q]==paid[q]);retrospective=[];net=g['wins'].get(hero,0)-paid[hero]
    if hero not in live or len(live)<2 or not A:return F(net),[],None
    if len(holes)!=len(live):return None,[],None
    # All individual contributed chip intervals are distinct subtranches; fold caps are
    # informational subdivisions, not extra physical pots for odd-chip attribution.
    caps=sorted({v for v in paid.values() if v});low=0
    for high in caps:
        prev=low;el=tuple(sorted(q for q in live if paid[q]>=high));amt=sum(max(0,min(high,v)-prev) for v in paid.values());low=high
        if hero not in el:continue
        if len(el)==1:retrospective.append(dict(eligible=el,amount=amt,street=3,status='guaranteed',expected=str(amt),observed=str(amt)));continue
        if not A.intersection(el):
            street=3
        else:
            # At any prefix all eventually funded chips in this interval are already
            # committed, final opponents present, a participating stack exhausted,
            # and any later folder that could contest this interval has folded.
            C=defaultdict(int);fold=set();street=None
            for st,q,act,committed in g['events']:
                C[q]=committed
                if act=='fold':fold.add(q)
                if not any(C[v]>=g['stacks'][v] for v in A.intersection(el)):continue
                if any(C[w]<min(high,v) for w,v in paid.items() if v>prev):continue
                if any(C[w]>=high and w not in el and w not in fold for w in C):continue
                street=st;break
            if street is None:return None,retrospective,None
        idx=el.index(hero);obs=fraction_award(e.hist(*canon(el,holes,g['board'])),idx,amt)
        ex=fraction_award(e.hist(*canon(el,holes,g['board'][:(0,3,4,5)[street]])),idx,amt)
        retrospective.append(dict(eligible=el,amount=amt,street=street,status='retained' if street==3 else 'adjusted',expected=str(ex),observed=str(obs)))
    if not retrospective:return F(net),retrospective,None
    adjusted=[r for r in retrospective if r['status']=='adjusted']
    retained=[r for r in retrospective if r['status']=='retained']
    guaranteed=sum(r['amount'] for r in retrospective if r['status']=='guaranteed')
    if not adjusted:return F(net),retrospective,None
    ex=sum((F(r['expected']) for r in adjusted),F());ob=sum((F(r['observed']) for r in adjusted),F())
    if not retained:return ex+guaranteed-paid[hero],retrospective,None
    delta=F(net)+ex-ob
    # If retained integer awards uniquely determined by known ranks, add them
    # as a separate rival, not fitted to the app. Need merge physical pots by eligibility.
    corrected_amt=defaultdict(int);retained_amt=defaultdict(int)
    for r in adjusted:corrected_amt[r['eligible']]+=r['amount']
    for r in retained:retained_amt[r['eligible']]+=r['amount']
    ranges=[]
    for group in (corrected_amt,retained_amt):
        lo=hi=0
        for el,pot in group.items():
            raw=e.hist(*canon(el,holes,g['board']));mask=next(iter(raw));rank=mask.bit_count()
            if mask>>el.index(hero)&1:
                q,r=divmod(pot,rank);lo+=q;hi+=q+(r>0)
        ranges.append((lo,hi))
    target=g['wins'].get(hero,0)-guaranteed
    (cl,ch),(rl,rh)=ranges
    l,h=max(rl,target-ch),min(rh,target-cl)
    alt=ex+guaranteed+l-paid[hero] if l==h else None
    return delta,retrospective,alt
def near(x,y):
    if x is None or y is None:return x is y
    return abs(float(x)-float(y))<=1e-8+1e-12*abs(float(y))
if __name__=='__main__':
    raw,diff,exe,out=map(Path,sys.argv[1:]);e=Engine(exe);d={r['id']:r for r in map(json.loads,gzip.open(diff,'rt')) if r['expected_status']=='later_fold'}
    rows=[]
    for b in blocks(raw):
        g=parse_hand(b);identifier=g['id']
        if identifier in d:
            value,t,alt=diagnostic(g,e);r=d[identifier];other={'retro_fractional_delta':value,'retro_unique_retained':alt};status=[k for k,v in other.items() if near(v,r['tracker_value'])]
            rows.append(dict(id=identifier,value=str(value) if value is not None else None,alternate=str(alt) if alt is not None else None,match=status,tracker=r['tracker_value'],layers=t,in_initial_models=r['matches']))
    e.close();out.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));print(Counter(tuple(r['match'])for r in rows))

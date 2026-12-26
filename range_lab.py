"""Offline generalized weighted NLHE range analysis. Reuses night_ranges card IDs and native evaluator."""
from bisect import bisect_right
from collections import Counter, defaultdict
from ctypes import POINTER, c_int
from functools import lru_cache
from itertools import accumulate, combinations, product
from math import comb, isfinite, prod, sqrt, log
from random import Random
import re

from night_ranges import BY_CLASS, DEALS, DECK, IDS, RANKS, label, evaluator
from ev import library
from preflop_table import lookup, BOARDS, table

def combo_name(pair):
    return ''.join(DECK[i] for i in pair)

def normalize_class(s):
    if len(s)==2 and s[0].upper()==s[1].upper() and s[0].upper() in RANKS:
        return s.upper()
    if len(s)==3 and s[:2].upper()[0] in RANKS and s[:2].upper()[1] in RANKS and s[-1].lower() in 'so':
        a,b=sorted(s[:2].upper(),key=RANKS.index,reverse=True)
        return a+b+s[-1].lower()
    return s

def expand(k):
    if k.endswith('+'):
        c=normalize_class(k[:-1])
        if c not in BY_CLASS: raise ValueError('Invalid + range')
        a,b=map(RANKS.index,c[:2])
        return [r+r for r in RANKS[a:]] if a==b else [c[0]+r+c[2] for r in RANKS[b:a]]
    if '-' in k:
        x,y=map(normalize_class,k.split('-',1))
        if x not in BY_CLASS or y not in BY_CLASS or len(x)!=len(y) or x[2:]!=y[2:]:
            raise ValueError('Invalid range interval')
        a,b=map(RANKS.index,x[:2]); c,d=map(RANKS.index,y[:2])
        n=max(abs(a-c),abs(b-d))
        if n==0: return [x]
        if (c-a not in (0,n,-n) or d-b not in (0,n,-n) or (a==b)!=(c==d)):
            raise ValueError('Unsupported range interval')
        result=[RANKS[a+(c-a)*i//n]+RANKS[b+(d-b)*i//n]+x[2:] for i in range(n+1)]
        if any(z not in BY_CLASS for z in result): raise ValueError('Invalid range interval')
        return result
    c=normalize_class(k)
    if c in BY_CLASS: return [c]
    # AK denotes suited and offsuit.
    if len(c)==2 and all(r in RANKS for r in c.upper()) and c[0].upper()!=c[1].upper():
        return [normalize_class(c+'s'),normalize_class(c+'o')]
    raise ValueError('Invalid range item: '+k[:30])

def parse(text):
    if not isinstance(text,str) or len(text)>40000: raise ValueError('Invalid range text')
    classes={}; specific={}
    for token in re.split(r'[,;\s]+',text.strip()):
        if not token: continue
        key,sep,raw=token.partition(':')
        try: w=float(raw.rstrip('%'))/100 if sep else 1.
        except ValueError: raise ValueError('Invalid range weight') from None
        if not isfinite(w) or not 0<=w<=1: raise ValueError('Range weights must be in [0,100]')
        if len(key)==4:
            cards=[key[i].upper()+key[i+1].lower() for i in (0,2)]
            if all(c in IDS for c in cards):
                if cards[0]==cards[1]: raise ValueError('Duplicate card')
                specific[tuple(sorted(map(IDS.__getitem__,cards)))]=w
                continue
        if key.lower()=='random':
            classes.update(dict.fromkeys(BY_CLASS,w))
        else:
            for c in expand(key): classes[c]=w
    return {p:specific.get(p,classes.get(label(p),0.)) for p in DEALS}

def export(weights):
    parts=[]
    def item(key,w):
        return key if w==1 else f'{key}:{w*100:.12g}'
    for cls,pairs in BY_CLASS.items():
        vals=[weights[p] for p in pairs]
        # Uniform classes compact; nonuniform classes explicit, no zero overrides necessary.
        if len(set(vals))==1:
            if vals[0]: parts.append(item(cls,vals[0]))
        else:
            parts.extend(item(combo_name(p),weights[p]) for p in pairs if weights[p])
    return ','.join(parts)

def top(percent):
    """Deterministic Chen-style heuristic, not equity or a strategy chart; ties rank by class."""
    if not isfinite(percent) or not 0<=percent<=100: raise ValueError('Percent must be in [0,100]')
    def score(c):
        a,b=map(RANKS.index,c[:2]); high=[1,1.5,2,2.5,3,3.5,4,4.5,5,6,7,8,10][a]
        if a==b:return max(5,2*high)
        gap=a-b-1
        return high+(2 if c.endswith('s') else 0)-[0,1,2,4,5][min(gap,4)]+(1 if gap<=1 and a<10 else 0)
    remaining=1326*percent/100; result=dict.fromkeys(DEALS,0.)
    for c in sorted(BY_CLASS,key=lambda c:(score(c),RANKS.index(c[0]),RANKS.index(c[1]),c),reverse=True):
        pairs=BY_CLASS[c]; w=min(1.,remaining/len(pairs))
        for p in pairs: result[p]=w
        remaining=max(0.,remaining-len(pairs)*w)
    return result

def known(board,dead):
    if len(board) not in (0,3,4,5): raise ValueError('Board must have 0, 3, 4 or 5 cards')
    items=list(board)+list(dead)
    if any(c not in IDS for c in items) or len(set(items))!=len(items): raise ValueError('Missing or repeated known cards')
    return tuple(map(IDS.__getitem__,board)),set(map(IDS.__getitem__,items))

@lru_cache(maxsize=1)
def partial_rank():
    f=library().evaluate_n; f.argtypes=[c_int,POINTER(c_int)]; f.restype=c_int
    return f

MADE=('high_card','pair','two_pair','trips','straight','flush','full_house','quads','straight_flush')
RUNS=[set(range(i,i+5)) for i in range(9)]+[{12,0,1,2,3}]
def classify(pair,board,blocked=()):
    cards=(*pair,*board); score=partial_rank()(len(cards),(c_int*len(cards))(*cards))
    made=MADE[score>>20]; h=[c//4 for c in pair]; b=[c//4 for c in board]
    counts=Counter(c//4 for c in cards); bc=Counter(b)
    structure=made; tags=[]; kicker=None; kicker_type=None
    if made=='pair':
        p=max(r for r,n in counts.items() if n==2)
        if h[0]==h[1]:
            structure='overpair' if p>max(b) else 'underpair' if p<min(b) else 'pocket_pair'
        elif p in h and p in b:
            structure='top_pair' if p==max(b) else 'bottom_pair' if p==min(b) else 'middle_pair'
            kr=next(r for r in h if r!=p);kicker=RANKS[kr]
            played=kr in sorted((r for r in counts if r!=p),reverse=True)[:3]
            top_rank=max(r for r in range(13) if r not in b and r!=p)
            kicker_type='top_kicker' if kr==top_rank and played else 'other_kicker' if played else 'unused_kicker'
        else: structure='board_pair'
    elif made=='trips':
        p=max(r for r,n in counts.items() if n==3)
        structure='set' if h[0]==h[1]==p else 'trips' if p in h else 'board_trips'
    elif made=='two_pair':
        ps=sorted((r for r,n in counts.items() if n>=2),reverse=True)[:2]
        contribution=sum(r in h and bc[r]<2 for r in ps)
        structure=('board_two_pair','pocket_plus_board' if h[0]==h[1] else 'board_pair_plus_hole','two_hole_two_pair')[contribution]
    if len(board)<5:
        unseen=set(range(52))-set(cards)-set(blocked)
        live_ranks={c//4 for c in unseen}
        suits=Counter(c%4 for c in cards)
        for u,n in suits.items():
            if any(c%4==u for c in pair):
                if n==4 and any(c%4==u for c in unseen): tags.append('flush_draw')
                elif len(board)==3 and n==3 and sum(c%4==u for c in unseen)>=2: tags.append('backdoor_flush')
        ranks=set(h+b); hole=set(h)-set(b)
        missing=set()
        backdoor=False
        if not any(run<=ranks for run in RUNS):
            for run in RUNS:
                if not hole.intersection(run): continue
                miss=run-ranks
                if len(miss)==1 and miss<=live_ranks: missing.update(miss)
                elif len(board)==3 and len(miss)==2 and miss<=live_ranks: backdoor=True
            if len(missing)==1: tags.append('gutshot')
            elif len(missing)>=2:
                # Eight-out property; distinguish contiguous open-end from double gutters.
                open_end=any(set(range(i,i+4))<=ranks and {i-1,i+4}<=missing for i in range(1,9)) or ({0,1,2,3}<=ranks and {12,4}<=missing)
                tags.append('multi_rank_draw' if len(missing)>2 else 'open_ended' if open_end else 'double_gutshot')
            elif backdoor: tags.append('backdoor_straight')
        if 'flush_draw' in tags and any(t in tags for t in ('gutshot','open_ended','double_gutshot','multi_rank_draw')):tags.append('combo_draw')
    return made,structure,tags,kicker,kicker_type

def distribution(text,board=(),dead=()):
    board,blocked=known(board,dead); weights=parse(text)
    classes={}; rows=[]; made=defaultdict(float); draws=defaultdict(float); structures=defaultdict(float); kickers=defaultdict(float)
    for cls,pairs in BY_CLASS.items():
        entries=[]
        for pair in pairs:
            w=weights[pair]; live=not blocked.intersection(pair); m=st=None; tags=[]; kicker=None; kicker_type=None
            if live and w and board:
                m,st,tags,kicker,kicker_type=classify(pair,board,blocked)
                if kicker_type:kickers[kicker_type]+=w
                made[m]+=w;structures[st]+=w
                for tag in tags:draws[tag]+=w
            row=dict(combo=combo_name(pair),cls=cls,weight=w,available=live,made=m,structure=st,tags=tags,kicker=kicker,kicker_type=kicker_type)
            entries.append(row);rows.append(row)
        classes[cls]=dict(original=sum(x['weight'] for x in entries),available=sum(x['weight'] for x in entries if x['available']),legal=sum(x['available'] for x in entries))
    original=sum(weights.values()); available=sum(r['weight'] for r in rows if r['available'])
    def stats(x):return [dict(name=k,weight=v,percent=v/available*100 if available else None) for k,v in x.items()]
    return dict(classes=classes,combos=rows,original_weight=original,available_weight=available,
                original_count=sum(v>0 for v in weights.values()),available_count=sum(r['weight']>0 and r['available'] for r in rows),
                legal=comb(52-len(blocked),2) if len(blocked)<=50 else 0,made=stats(made),draws=stats(draws),structures=stats(structures),kickers=stats(kickers))

def calculate(ranges,board=(),dead=(),samples=20000,seed=1,cancelled=lambda:False):
    if not 2<=len(ranges)<=9:raise ValueError('Need 2–9 ranges')
    if type(samples) is not int or not 1000<=samples<=200000:raise ValueError('Samples 1000–200000')
    board,blocked=known(board,dead); future=5-len(board)
    groups=[[(p,w) for p,w in parse(text).items() if w and not blocked.intersection(p)] for text in ranges]
    if not all(groups):raise ValueError('At least one range is empty after blockers')
    # A singleton range supplies certain cards, so remove them from every
    # other range before computing measures. Repeat if pruning leaves another singleton.
    while True:
        singles={i:g[0][0] for i,g in enumerate(groups) if len(g)==1}
        if len(set(c for p in singles.values() for c in p))!=2*len(singles):
            raise ValueError('No disjoint deals support these ranges')
        filtered=[]
        for i,g in enumerate(groups):
            other={c for j,p in singles.items() if i!=j for c in p}
            filtered.append([(p,w) for p,w in g if not other.intersection(p)])
        if not all(filtered):raise ValueError('No disjoint deals support these ranges')
        if all(len(x)==len(y) for x,y in zip(filtered,groups)):break
        groups=filtered
    remaining=52-len(blocked)-2*len(groups)
    if remaining<future:raise ValueError('Not enough cards for a board')
    upper=prod(map(len,groups))*comb(remaining,future)
    table_mode=len(groups)==2 and not board and not dead and prod(map(len,groups))<=10000 and table() is not None
    exact=table_mode or upper<=150000
    n=len(groups); rng=Random(seed); rank=evaluator(); arr=c_int*7; deck=[i for i in range(52) if i not in blocked]
    mass=0.; outcomes=0; acc=[[0.,0.,0.,0.] for _ in groups]; per=[defaultdict(lambda:[0.,0.,0.,0]) for _ in groups]
    def disjoint(pairs):
        used=set(c for p in pairs for c in p)
        return used if len(used)==2*n else None
    def add(pairs,shares,w,winners):
        nonlocal mass,outcomes
        mass+=w;outcomes+=1
        for i,share in enumerate(shares):
            a=acc[i];a[0]+=w*share;a[1]+=w*(winners==1 and share>0);a[2]+=w*(winners>1 and share>0);a[3]+=w*share*share
            b=per[i][pairs[i]];b[0]+=w*share;b[1]+=w;b[2]+=w*share*share;b[3]+=1
    def visit(pairs,reveal,w):
        scores=[rank(arr(*p,*board,*reveal)) for p in pairs]; best=max(scores); k=scores.count(best)
        add(pairs,[1/k if s==best else 0. for s in scores],w,k)
    if exact:
        for i,entries in enumerate(product(*groups)):
            if i%64==0 and cancelled():raise ValueError('Cancelled')
            pairs,weights=zip(*entries);used=disjoint(pairs)
            if used is None:continue
            w=prod(weights)
            if table_mode:
                counts=lookup((*pairs[0],*pairs[1]))
                if counts is None:raise ValueError('Exact preflop table unavailable')
                wins,ties=counts
                for num,shares,k in ((wins,[1.,0.],1),(ties,[.5,.5],2),(BOARDS-wins-ties,[0.,1.],1)):
                    if num:add(pairs,shares,w*num,k)
                continue
            for reveal in combinations((c for c in deck if c not in used),future):
                if outcomes%128==0 and cancelled():raise ValueError('Cancelled')
                visit(pairs,reveal,w)
    else:
        cumulative=[tuple(accumulate(w for _,w in g)) for g in groups]
        for i in range(max(50000,samples*50)):
            if i%128==0 and cancelled():raise ValueError('Cancelled')
            pairs=tuple(g[bisect_right(cs,rng.random()*cs[-1])][0] for g,cs in zip(groups,cumulative))
            used=disjoint(pairs)
            if used is None:continue
            visit(pairs,rng.sample([c for c in deck if c not in used],future),1.)
            if outcomes==samples:break
        if outcomes<samples:raise ValueError('Too few compatible deals')
    if not mass:raise ValueError('No disjoint deals support these ranges')
    def se(a,m,k): return None if exact or k<2 else sqrt(max(0,(a[2]/m-(a[0]/m)**2)/(k-1)))
    players=[]
    for a,by,group in zip(acc,per,groups):
        eq=a[0]/mass
        players.append(dict(equity=eq,win=a[1]/mass,tie=a[2]/mass,loss=max(0.,1-(a[1]+a[2])/mass),
                            stderr=None if exact else sqrt(max(0,(a[3]/mass-eq**2)/(outcomes-1))),
                            combos=[dict(combo=combo_name(p),equity=by[p][0]/by[p][1],samples=by[p][3],stderr=se(by[p],by[p][1],by[p][3])) if p in by else dict(combo=combo_name(p),equity=None,samples=0,stderr=None) for p,_ in group]))
    return dict(method='exact' if exact else 'Monte Carlo',iterations=outcomes,seed=None if exact else seed,players=players,table=table_mode,bound95=None if exact else sqrt(log(40)/(2*outcomes)))

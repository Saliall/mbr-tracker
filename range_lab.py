"""Offline generalized weighted NLHE range analysis. Reuses night_ranges card IDs and native evaluator."""
from bisect import bisect_right
from collections import Counter, defaultdict
from ctypes import POINTER, c_int, c_uint32, c_double
from functools import lru_cache
from itertools import accumulate, combinations, product
from math import comb, isfinite, prod, sqrt, log, exp
from random import Random
import re
import struct

from night_ranges import BY_CLASS, DEALS, DECK, IDS, RANKS, label, evaluator
from ev import library
from preflop_table import lookup, BOARDS, table, HEADER, TABLE_SIZE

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
        if w==1:return key
        # The strategy exchange format has six decimals in *percent*. Recover
        # such decimals only if parsing them gives the identical binary weight.
        units=round(w*100_000_000)
        if (units/1_000_000)/100==w:
            whole,frac=divmod(units,1_000_000)
            pct=(f'{whole}.{frac:06d}'.rstrip('0').rstrip('.'))
        else:
            pct=f'{w*100:.17g}'
        return f'{key}:{pct}'
    for cls,pairs in BY_CLASS.items():
        vals=[weights[p] for p in pairs]
        # Uniform classes compact; nonuniform classes explicit, no zero overrides necessary.
        if len(set(vals))==1:
            if vals[0]: parts.append(item(cls,vals[0]))
        else:
            parts.extend(item(combo_name(p),weights[p]) for p in pairs if weights[p])
    return ','.join(parts)

@lru_cache(maxsize=12)
def _equity_scores(weights):
    raw=table()
    if raw is None:raise ValueError('Exact preflop table unavailable')
    entries=(c_uint32*(TABLE_SIZE*3))(*struct.unpack_from('<'+'I'*(TABLE_SIZE*3),raw,HEADER.size))
    arr=c_double*len(DEALS);mass=arr();value=arr()
    rank=library().preflop_range_rank
    rank.argtypes=[POINTER(c_uint32),c_int,POINTER(c_double),POINTER(c_double),POINTER(c_double)]
    rank.restype=c_int
    if rank(entries,TABLE_SIZE,arr(*weights),mass,value)!=0:raise ValueError('Invalid preflop ranking table')
    totals=defaultdict(lambda:[0.,0.])
    for i,pair in enumerate(DEALS):
        a=totals[label(pair)];a[0]+=value[i];a[1]+=mass[i]
    return {c:a[0]/a[1] if a[1] else None for c,a in totals.items()}

def equity_class_scores(opponent):
    w=parse(opponent)
    if not any(w.values()):raise ValueError('Opponent ranking range is empty')
    return _equity_scores(tuple(w[p] for p in DEALS)).copy()

def top(percent,criterion="chen",opponent="random"):
    """Deterministic Chen-style heuristic, not equity or a strategy chart; ties rank by class."""
    if not isfinite(percent) or not 0<=percent<=100: raise ValueError('Percent must be in [0,100]')
    def score(c):
        a,b=map(RANKS.index,c[:2]); high=[1,1.5,2,2.5,3,3.5,4,4.5,5,6,7,8,10][a]
        if a==b:return max(5,2*high)
        gap=a-b-1
        return high+(2 if c.endswith('s') else 0)-[0,1,2,4,5][min(gap,4)]+(1 if gap<=1 and a<10 else 0)
    if criterion not in ('chen','random','opponent'):raise ValueError('Invalid ranking criterion')
    values=None if criterion=='chen' else equity_class_scores('random' if criterion=='random' else opponent)
    remaining=1326*percent/100; result=dict.fromkeys(DEALS,0.)
    for c in sorted(BY_CLASS,key=lambda c:(score(c) if values is None else values[c] if values[c] is not None else -1,RANKS.index(c[0]),RANKS.index(c[1]),c),reverse=True):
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
    structure=made; tags=[]; kicker=None; kicker_type=None; straight_outs=[]; flush_outs=[]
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
                if n==4 and any(c%4==u for c in unseen):
                    tags.append('flush_draw');flush_outs.extend(DECK[c] for c in sorted(unseen) if c%4==u)
                elif len(board)==3 and n==3 and sum(c%4==u for c in unseen)>=2: tags.append('backdoor_flush')
        ranks=set(h+b); hole=set(h)-set(b)
        missing=set(); structural=set()
        backdoor=False
        if not any(run<=ranks for run in RUNS):
            for run in RUNS:
                if not hole.intersection(run): continue
                miss=run-ranks
                if len(miss)==1:
                    structural.update(miss)
                    if miss<=live_ranks:missing.update(miss)
                elif len(board)==3 and len(miss)==2 and miss<=live_ranks: backdoor=True
            if missing:
                straight_outs=[DECK[c] for c in sorted(unseen) if c//4 in missing]
                if len(structural)==1: tags.append('gutshot')
                else:
                    # Structural type stays stable when an entire completion rank is dead.
                    open_end=any(set(range(i,i+4))<=ranks and {i-1,i+4}<=structural for i in range(1,9)) or ({0,1,2,3}<=ranks and {12,4}<=structural)
                    tags.append('multi_rank_draw' if len(structural)>2 else 'open_ended' if open_end else 'double_gutshot')
            elif backdoor: tags.append('backdoor_straight')
        if 'flush_draw' in tags and any(t in tags for t in ('gutshot','open_ended','double_gutshot','multi_rank_draw')):tags.append('combo_draw')
    return made,structure,tags,kicker,kicker_type,straight_outs,flush_outs

def distribution(text,board=(),dead=()):
    board,blocked=known(board,dead); weights=parse(text)
    classes={}; rows=[]; made=defaultdict(float); draws=defaultdict(float); structures=defaultdict(float); kickers=defaultdict(float); contributions=defaultdict(float)
    for cls,pairs in BY_CLASS.items():
        entries=[]
        for pair in pairs:
            w=weights[pair]; live=not blocked.intersection(pair); m=st=None; tags=[]; kicker=None; kicker_type=None; straight_outs=[]; flush_outs=[]; contribution=None
            if live and w and board:
                m,st,tags,kicker,kicker_type,straight_outs,flush_outs=classify(pair,board,blocked)
                # Minimum number of hole cards needed to achieve best-five
                # score: board plays / one hole card / two hole cards.
                contribution='two_holes_used'
                if len(board)>=4:
                    rank=partial_rank();score=rank(len(board)+2,(c_int*(len(board)+2))(*board,*pair))
                    if len(board)==5 and rank(5,(c_int*5)(*board))==score:
                        contribution='board_plays'
                    elif any(rank(len(board)+1,(c_int*(len(board)+1))(*board,p))==score for p in pair):
                        contribution='one_hole_used'
                contributions[contribution]+=w
                if kicker_type:kickers[kicker_type]+=w
                made[m]+=w;structures[st]+=w
                for tag in tags:draws[tag]+=w
            row=dict(combo=combo_name(pair),cls=cls,weight=w,available=live,made=m,structure=st,tags=tags,kicker=kicker,kicker_type=kicker_type,straight_outs=straight_outs,flush_outs=flush_outs,contribution=contribution)
            entries.append(row);rows.append(row)
        classes[cls]=dict(original=sum(x['weight'] for x in entries),available=sum(x['weight'] for x in entries if x['available']),legal=sum(x['available'] for x in entries))
    original=sum(weights.values()); available=sum(r['weight'] for r in rows if r['available'])
    def stats(x):return [dict(name=k,weight=v,percent=v/available*100 if available else None) for k,v in x.items()]
    return dict(classes=classes,combos=rows,original_weight=original,available_weight=available,
                original_count=sum(v>0 for v in weights.values()),available_count=sum(r['weight']>0 and r['available'] for r in rows),
                legal=comb(52-len(blocked),2) if len(blocked)<=50 else 0,made=stats(made),draws=stats(draws),structures=stats(structures),kickers=stats(kickers),contributions=stats(contributions))

def certain_blockers(ranges,active,board,dead):
    """Known physical cards from other singleton ranges, including singleton
    after blockers. Blank/invalid unfinished opponent drafts contribute no cards."""
    _,blocked=known(board,dead)
    groups={}
    for i,text in enumerate(ranges):
        try:groups[i]=[p for p,w in parse(text).items() if w and not blocked.intersection(p)]
        except ValueError:
            if i==active:raise
    singles={}
    while True:
        new={i:g[0] for i,g in groups.items() if len(g)==1 and i not in singles}
        if not new:break
        singles.update(new)
        used={c for p in singles.values() for c in p}
        groups={i:g if i in singles else [p for p in g if not used.intersection(p)] for i,g in groups.items()}
    return [*dead,*[DECK[c] for c in sorted({c for i,p in singles.items() if i!=active for c in p}-blocked)]]


def calculate(ranges,board=(),dead=(),samples=20000,seed=1,cancelled=lambda:False,*,force_mc=False):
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
    exact=not force_mc and (table_mode or upper<=150000)
    if force_mc:table_mode=False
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
    # Small joint spaces are enumerated independent of board cost. Log scale
    # preserves feasible deals whose raw products would underflow.
    def assignments():
        found=[]
        for i,entries in enumerate(product(*groups)):
            if i%128==0 and cancelled():raise ValueError('Cancelled')
            pairs,weights=zip(*entries);used=disjoint(pairs)
            if used is not None:found.append((pairs,used,sum(log(w) for w in weights)))
        if not found:raise ValueError('No disjoint deals support these ranges')
        maximum=max(x[2] for x in found)
        return [(p,u,exp(w-maximum)) for p,u,w in found]
    def pick(values,cdf):
        return values[min(len(values)-1,bisect_right(cdf,rng.random()*cdf[-1]))]
    if exact:
        feasible=assignments()
        for pairs,used,w in feasible:
            if not w:continue
            if cancelled():raise ValueError('Cancelled')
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
        def sample_joint(pairs,used):visit(pairs,rng.sample([c for c in deck if c not in used],future),1.)
        # For sparse ranges sample the exact conditioned joint distribution,
        # not a sequential renormalization (which is biased).
        if prod(map(len,groups))<=50000:
            feasible=assignments(); cdf=tuple(accumulate(w for _,_,w in feasible))
            for i in range(samples):
                if i%128==0 and cancelled():raise ValueError('Cancelled')
                pairs,used,_=pick(feasible,cdf);sample_joint(pairs,used)
        else:
            scales=[max(w for _,w in g) for g in groups]
            cumulative=[tuple(accumulate(w/scale for _,w in g)) for g,scale in zip(groups,scales)]
            for i in range(max(50000,samples*50)):
                if i%128==0 and cancelled():raise ValueError('Cancelled')
                pairs=tuple(pick(g,cs)[0] for g,cs in zip(groups,cumulative))
                used=disjoint(pairs)
                if used is not None:sample_joint(pairs,used)
                if outcomes==samples:break
                # Large HU with very rare compatibility: direct conditioned draw.
                if i==2047 and outcomes<16 and n==2:
                    left=[]; right_by={}
                    for j,(p,w) in enumerate(groups[0]):
                        if j%16==0 and cancelled():raise ValueError('Cancelled')
                        compatible=[(q,v) for q,v in groups[1] if not set(p).intersection(q)]
                        if compatible:
                            scale=max(v for _,v in compatible); cdf=tuple(accumulate(v/scale for _,v in compatible))
                            right_by[p]=(compatible,cdf)
                            left.append((p,log(w)+log(scale)+log(cdf[-1])))
                    if not left:raise ValueError('No disjoint deals support these ranges')
                    peak=max(w for _,w in left);lcdf=tuple(accumulate(exp(w-peak) for _,w in left))
                    while outcomes<samples:
                        if outcomes%128==0 and cancelled():raise ValueError('Cancelled')
                        p,_=pick(left,lcdf); g,cdf=right_by[p]; q,_=pick(g,cdf)
                        sample_joint((p,q),set(p+q))
                    break
            if outcomes<samples:raise ValueError('Too few compatible deals')
    if not mass:raise ValueError('No disjoint deals support these ranges')
    def se(a,m,k): return None if exact or k<2 else sqrt(max(0,(a[2]/m-(a[0]/m)**2)/(k-1)))
    players=[]
    for a,by,group in zip(acc,per,groups):
        eq=a[0]/mass
        def row(b):
            if not b or not b[1]:return dict(equity=None,probability=0.,samples=0,stderr=None,bound95=None)
            return dict(equity=b[0]/b[1],probability=b[1]/mass,samples=b[3],stderr=se(b,b[1],b[3]),
                        bound95=None if exact else sqrt(log(40)/(2*b[3])))
        classes=defaultdict(lambda:[0.,0.,0.,0])
        for p,b in by.items():
            target=classes[label(p)]
            for j,v in enumerate(b):target[j]+=v
        players.append(dict(equity=eq,win=a[1]/mass,tie=a[2]/mass,loss=max(0.,1-(a[1]+a[2])/mass),
                            stderr=None if exact else sqrt(max(0,(a[3]/mass-eq**2)/(outcomes-1))),
                            classes={c:row(classes.get(c)) for c in {label(p) for p,_ in group}},
                            combos=[dict(combo=combo_name(p),**row(by.get(p))) for p,_ in group]))
    return dict(method='exact' if exact else 'Monte Carlo',iterations=outcomes,seed=None if exact else seed,players=players,table=table_mode,bound95=None if exact else sqrt(log(40)/(2*outcomes)))

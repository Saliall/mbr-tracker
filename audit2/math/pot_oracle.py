"""Independent raw, closed multiway lock check. No tracker or audit-I imports."""
from collections import Counter
from itertools import combinations
from functools import lru_cache
from fractions import Fraction
import io
import re
import zipfile

DECK = tuple(r+s for r in '23456789TJQKA' for s in 'cdhs')


def members(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for i in z.infolist():
            if i.filename.lower().endswith('.txt'):
                yield z.read(i).decode('utf-8-sig')
            elif i.filename.lower().endswith('.zip'):
                yield from members(z.read(i))


@lru_cache(maxsize=30000)
def rank(cards):
    """Five-card combinations ranked as (category, tie-break tuple)."""
    def five(hand):
        r=[2+'23456789TJQKA'.index(x[0]) for x in hand]
        order=sorted(((v,k) for k,v in Counter(r).items()),reverse=True)
        rs=sorted(set(r),reverse=True)
        straight=(rs[0] if len(rs)==5 and rs[0]-rs[-1]==4 else 5 if rs==[14,5,4,3,2] else 0)
        flush=len(set(c[1] for c in hand))==1
        groups=tuple(n for n,v in order)
        cat=(8 if flush and straight else 7 if groups==(4,1) else 6 if groups==(3,2)
             else 5 if flush else 4 if straight else 3 if groups==(3,1,1) else
             2 if groups==(2,2,1) else 1 if groups==(2,1,1,1) else 0)
        return (cat,(straight,) if cat in (4,8) else tuple(r for n,r in order))
    return max(map(five,combinations(cards,5)))


def claims(paid, live):
    """Aggregate chip depths with the same eligible claimants, including dead money."""
    pooled=Counter()
    for chip in range(1,max(paid.values())+1):
        pool=[n for n in paid if paid[n]>=chip]
        winners=tuple(n for n in live if n in pool)
        if winners:
            pooled[winners]+=len(pool)
    return pooled


def value(cards,board,pools,hero='Hero'):
    free=[c for c in DECK if c not in board and all(c not in p for p in cards.values())]
    paid=Fraction(); samples=0
    for extra in combinations(free,5-len(board)):
        ranks={n:rank((*p,*board,*extra)) for n,p in cards.items()}
        for eligible,amount in pools.items():
            if hero not in eligible: continue
            best=max(ranks[n] for n in eligible)
            if ranks[hero]==best: paid+=Fraction(amount,sum(ranks[n]==best for n in eligible))
        samples+=1
    return paid/samples,samples


def read(raw, *, all_layers=False):
    before=raw.split('*** SUMMARY ***')[0]
    lines=before.splitlines()
    stacks={};paid=Counter();street=Counter();cards={};fold=set();board=();snap=[];refund=0;won=Counter()
    for line in lines[2:]:
        def num(s):return int(s.replace(',',''))
        if m:=re.fullmatch(r'Seat \d+: (.*) \(([\d,]+) in chips\)',line):
            stacks[m[1]]=num(m[2])
        elif line.startswith(('*** FLOP','*** TURN','*** RIVER')):
            snap.append((board,dict(paid),set(fold)))
            board=tuple(re.findall(r'[2-9TJQKA][cdhs]',line));street.clear()
        elif m:=re.fullmatch(r'Dealt to (.+) \[([^\]]+)\]',line):
            cards[m[1]]=tuple(m[2].split())
        elif m:=re.match(r'(.+): shows \[([^\]]+)\]',line):
            cards[m[1]]=tuple(m[2].split())
        elif m:=re.fullmatch(r'Uncalled bet \(([\d,]+)\) returned to (.*)',line):
            refund+=num(m[1]);paid[m[2]]-=num(m[1]);street[m[2]]-=num(m[1])
        elif m:=re.fullmatch(r'(.+) collected ([\d,]+) from pot',line):
            won[m[1]]+=num(m[2])
        elif ': ' in line:
            n,act=line.split(': ',1); t=act.replace(',','').split()
            if n not in stacks: continue
            if t[0]=='folds':fold.add(n)
            elif t[0] in ('calls','bets','raises','posts'):
                amt=(int(t[-1]) if t[0]=='posts' else int(t[3])-street[n] if t[0]=='raises' else int(t[1]))
                paid[n]+=amt
                if 'ante' not in t:street[n]+=amt
    live=tuple(n for n in stacks if n not in fold)
    if 'Hero' not in live or len(live)<3 or len(board)!=5 or not any(stacks[n]==paid[n] for n in live):return
    if any(len(cards.get(n,()))!=2 for n in live):return
    hand_cards={n:cards[n] for n in live}
    if all_layers:
        return board,hand_cards,paid,refund,won,stacks,fold,[*snap,(board,dict(paid),set(fold))]
    prior_allin=False
    for b,p,f in snap:
        # Everything actually bet and every fold settled; at most one live player has chips left.
        if set(f)==fold and all(p.get(n,0)==paid[n] for n in stacks) and sum(stacks[n]>paid[n] for n in live)<=1:
            if not prior_allin: return b,board,hand_cards,paid,refund,won
            break
        prior_allin |= any(p.get(n,0)==stacks[n] for n in live)

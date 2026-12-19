"""Weighted Hold'em combinations, offline only. Card indexing matches ev.card_id."""
from bisect import bisect_right
from ctypes import POINTER, c_int
from functools import lru_cache
from itertools import accumulate, combinations, product
from math import comb, isfinite, prod, sqrt
from random import Random
import re

from ev import library

RANKS = "23456789TJQKA"
SUITS = "cdhs"
DECK = tuple(r+s for r in RANKS for s in SUITS)
IDS = {c:i for i,c in enumerate(DECK)}
DEALS = tuple(combinations(range(52), 2))


def label(pair):
    (r,a),(s,b) = (divmod(i,4) for i in sorted(pair,reverse=True))
    return RANKS[r]+RANKS[s]+("" if r==s else "s" if a==b else "o")


BY_CLASS = {}
for pair in DEALS:
    BY_CLASS.setdefault(label(pair), []).append(pair)


def parse_range(text):
    if not isinstance(text,str) or len(text)>40000:
        raise ValueError("Invalid range text")
    classes, combos = {}, {}
    for part in re.split(r"[,;\s]+",text.strip()):
        if not part:
            continue
        key,sep,pct = part.partition(":")
        try:
            weight = float(pct) if sep else 100.0
        except ValueError:
            raise ValueError("Invalid range weight") from None
        if not isfinite(weight) or not 0 <= weight <= 100:
            raise ValueError("Range weights must be in [0,100]")
        if key in BY_CLASS:
            classes[key] = weight/100
        elif len(key)==4 and key[:2] in IDS and key[2:] in IDS and key[:2]!=key[2:]:
            combos[tuple(sorted((IDS[key[:2]],IDS[key[2:]])))] = weight/100
        else:
            raise ValueError(f"Unknown range item: {key[:30]}")
    return {pair:combos.get(pair,classes.get(label(pair),0)) for pair in DEALS}


def known(hero,board):
    if len(hero) not in (0,1,2) or not 0<=len(board)<=5:
        raise ValueError("Invalid known-card count")
    items = tuple(hero)+tuple(board)
    if any(c not in IDS for c in items) or len(set(items))!=len(items):
        raise ValueError("Missing or repeated known cards")
    return tuple(map(IDS.__getitem__,items))


def status(text,hero=(),board=()):
    dead = set(known(hero,board))
    weights = parse_range(text)
    rows = {}
    for cls, pairs in BY_CLASS.items():
        live = [p for p in pairs if not dead.intersection(p)]
        positive = sum(weights[p]>0 for p in live)
        rows[cls] = dict(legal=len(live), blocked=len(pairs)-len(live), selected=positive,
                         weighted=sum(weights[p] for p in live))
    total = sum(v["weighted"] for v in rows.values())
    live_n = comb(52-len(dead),2)
    return dict(classes=rows, combinations=sum(v["selected"] for v in rows.values()),
                weighted=total, legal=live_n, fraction=total/live_n)


@lru_cache(maxsize=1)
def evaluator():
    rank = library().evaluate7
    rank.argtypes = [POINTER(c_int)]
    rank.restype = c_int
    return rank


def equity(hero,board,ranges,*,samples=6000,seed=1,cancelled=lambda:False):
    if len(hero)!=2 or len(board) not in (0,3,4,5) or not isinstance(ranges,list) or not 1<=len(ranges)<=8:
        raise ValueError("Need both Hero cards and 1–8 opponent ranges")
    if type(samples) is not int or not 1000<=samples<=50000 or type(seed) is not int or not 0<=seed<=2**32-1:
        raise ValueError("Samples 1000–50000; seed unsigned 32-bit")
    cards = known(hero,board)
    dead = set(cards)
    future = 5-len(board)
    hero, board = cards[:2], cards[2:]
    groups = [[(p,w) for p,w in parse_range(r).items() if w and not dead.intersection(p)] for r in ranges]
    if not all(groups):
        raise ValueError("At least one opponent range is empty after blockers")
    remaining = 52-len(dead)-2*len(groups)
    possible = prod(map(len,groups))*comb(remaining,future)
    exact = possible<=30000
    deck = tuple(i for i in range(52) if i not in dead)
    rank = evaluator()
    arr = c_int*7

    def tally(assignment,reveal):
        common = (*board,*reveal)
        sr = rank(arr(*hero,*common))
        scores = [rank(arr(*p,*common)) for p in assignment]
        if sr>max(scores):
            return 1,1.0
        if sr<max(scores):
            return -1,0.0
        return 0,1/(1+scores.count(sr))

    def feasible(pairs):
        used = set()
        for pair in pairs:
            if used.intersection(pair):
                return None
            used.update(pair)
        return used

    def enumerate_rows():
        for i,entries in enumerate(product(*groups)):
            if i%128==0 and cancelled():
                raise ValueError("Cancelled")
            pairs, weights = zip(*entries)
            used = feasible(pairs)
            if used is not None:
                for reveal in combinations((c for c in deck if c not in used),future):
                    yield pairs,reveal,prod(weights)

    def sample_rows():
        rng = Random(seed)
        cumulative = [tuple(accumulate(w for _,w in g)) for g in groups]
        accepted = 0
        # Reject the entire jointly drawn assignment if any cards collide.
        # This samples the product weights conditioned on a disjoint deal.
        for i in range(max(50000,samples*40)):
            if i%128==0 and cancelled():
                raise ValueError("Cancelled")
            pairs = tuple(g[bisect_right(cs,rng.random()*cs[-1])][0] for g,cs in zip(groups,cumulative))
            used = feasible(pairs)
            if used is None:
                continue
            yield pairs,rng.sample([c for c in deck if c not in used],future),1.
            accepted += 1
            if accepted==samples:
                return
        raise ValueError("Too few disjoint deals; check opponent range overlap")

    mass = [0.,0.,0.]
    sum_share = sum_sq = 0.
    n = 0
    for pairs,reveal,w in (enumerate_rows() if exact else sample_rows()):
        if n%128==0 and cancelled():
            raise ValueError("Cancelled")
        outcome,share = tally(pairs,reveal)
        mass[outcome+1]+=w
        sum_share+=w*share
        sum_sq+=w*share*share
        n+=1
    total=sum(mass)
    if not total:
        raise ValueError("No disjoint deals support these ranges")
    eq=sum_share/total
    se=None if exact else sqrt(max(0,(sum_sq/total-eq**2)/(n-1)))
    return dict(method="exact" if exact else "Monte Carlo",iterations=n,seed=None if exact else seed,
                equity=eq,stderr=se,win=mass[2]/total,ties=mass[1]/total,loss=mass[0]/total)

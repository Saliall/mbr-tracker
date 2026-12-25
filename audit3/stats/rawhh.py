"""Standalone GG synthetic NLHE reader; no generator or application imports."""
from __future__ import annotations
from dataclasses import dataclass
import re
from collections import defaultdict

STREETS=['Preflop','Flop','Turn','River']
@dataclass
class Snap:
    who:str; verb:str; to:int; cost:int; allin:bool; due:int; raisable:bool
    live:frozenset; awake:frozenset; paid:dict; price:int; chips:dict; pot:int

@dataclass
class Hand:
    id:str; tid:str; limit:str; date:str; nmax:int; bb:int; stage:str
    seat:dict; button:int; pos:dict; start:dict; hole:dict
    actions:dict; opened:dict; live:frozenset; awards:dict

HEADER=re.compile(r"Poker Hand #(\w+): Tournament #(\d+),.*?\$([\d.]+).*?Level\s*\w+\(([\d,]+)/([\d,]+)(?:\(([\d,]+)\))?\)\s*-\s*(.+)")
def N(s): return int(s.replace(',',''))
def parse(txt):
    lines=txt.strip().splitlines(); m=HEADER.fullmatch(lines[0].strip())
    if not m: raise ValueError(f'Unsupported header {lines[0]!r}')
    hid,tid,limit,_,bb,_,date=m.groups(); bb=N(bb)
    tb=re.search(r"(\d+)-max Seat #(\d+) is the button",lines[1]); nmax,btn=map(int,tb.groups())
    i=2; start={}; seat={}
    while i<len(lines) and (sm:=re.fullmatch(r"Seat (\d+): (.+?) \(([\d,]+) in chips\)",lines[i].strip())):
        s,p,stack=sm.groups(); seat[int(s)]=p;start[p]=N(stack);i+=1
    if len(seat)!=len(start) or not 2<=len(seat)<=nmax: raise ValueError(f'{hid}: malformed seats')
    order=[seat[s] for s in sorted(seat,key=lambda s:((s-btn)%nmax))]
    roles={2:['SB','BB'],3:['BTN','SB','BB'],4:['BTN','SB','BB','CO'],
        5:['BTN','SB','BB','HJ','CO'],6:['BTN','SB','BB','LJ','HJ','CO'],
        7:['BTN','SB','BB','UTG','LJ','HJ','CO'],8:['BTN','SB','BB','UTG','UTG+1','LJ','HJ','CO'],
        9:['BTN','SB','BB','UTG','UTG+1','MP','LJ','HJ','CO']}[len(seat)]
    pos=dict(zip(order,roles)); chips=start.copy(); live=set(start); paid={p:0 for p in start}; actions={s:[] for s in STREETS};opened={'Preflop':frozenset(live)}
    hole={}; awards=defaultdict(int); street='Preflop';price=bb;mininc=bb;last={};pot=0
    for line in lines[i:]:
        line=line.strip()
        if not line: continue
        if line.startswith('*** SUMMARY ***'): break
        if line.startswith('***'):
            nxt=next((s for s in STREETS[1:] if line.startswith('*** '+s.upper()+' ***')),None)
            if nxt:
                street=nxt; opened[street]=frozenset(live);paid={p:0 for p in start};price=0;mininc=bb;last={}
            elif line.startswith(('*** HOLE CARDS ***','*** SHOW DOWN ***','*** SHOWDOWN ***')): pass
            else: raise ValueError(f'{hid}: unsupported street {line}')
            continue
        if m:=re.fullmatch(r'Dealt to (.+?)(?: \[([^\]]+)\])?',line):
            if m[2]:hole[m[1]]=m[2].split()
            continue
        if m:=re.fullmatch(r'Uncalled bet \(([\d,]+)\) returned to (.+)',line):
            x,p=N(m[1]),m[2]; chips[p]+=x;paid[p]-=x;pot-=x;continue
        if m:=re.fullmatch(r'(.+?) collected ([\d,]+) from (?:main |side )?pot(?:.*)',line):
            awards[m[1]]+=N(m[2]);continue
        if ': ' not in line: raise ValueError(f'{hid}: unsupported text {line}')
        p,v=line.split(': ',1)
        if p not in start: raise ValueError(f'{hid}: unexpected player {p}')
        if v.startswith(('shows ','mucks','doesn\'t show','does not show')):
            if (m:=re.search(r'\[([^\]]+)\]',v)):hole[p]=m[1].split()
            continue
        if (m:=re.match(r'posts (the ante|small blind|big blind) ([\d,]+)',v)):
            kind,x=m[1],N(m[2]);chips[p]-=x;pot+=x
            if kind!='the ante':paid[p]+=x
            continue
        m=re.fullmatch(r'(folds|checks|calls|bets|raises)(?: ([\d,]+))?(?: to ([\d,]+))?(?: and is all-in)?',v)
        if not m: raise ValueError(f'{hid}: unsupported action {v}')
        verb,q,t=m.groups()
        # A short posted BB still establishes the nominal bring-in in multiway play.
        # If no other live contender can cover that nominal price, only the largest
        # reachable live stake can be relevant to the effective amount to call.
        counterparty=max((paid[o]+chips[o] for o in live if o!=p),default=0)
        due=max(0,min(price,counterparty)-paid[p]);to=paid[p]+(N(q) if q else 0) if t is None else N(t);cost=to-paid[p]
        if cost<0 or cost>chips[p] or p not in live: raise ValueError(f'{hid}: invalid commitment {line}')
        awake=frozenset(x for x in live if chips[x]>0)
        # Reopening is personal since latest action. A prior check may raise a legal full opening wager.
        responsive=any(x!=p and chips[x]+paid[x]>price for x in awake)
        can=(chips[p]>due and responsive and (p not in last or price-last[p]>=mininc))
        actions[street].append(Snap(p,verb,to,cost,cost>0 and cost==chips[p],due,can,frozenset(live),awake,paid.copy(),price,chips.copy(),pot))
        chips[p]-=cost;pot+=cost;paid[p]=to
        if verb=='folds':live.remove(p)
        if to>price:
            inc=to-price
            if inc>=mininc:mininc=inc
            price=to
        last[p]=price
    if len(opened)>1 and not live:raise ValueError(f'{hid}: no live hands')
    if sum(awards.values())!=pot:raise ValueError(f'{hid}: awards {dict(awards)} != pot {pot}')
    return Hand(hid,tid,limit,date,nmax,bb,'Rush' if nmax==5 else 'Final' if nmax==9 else 'Unknown',seat,btn,pos,start,hole,actions,opened,frozenset(live),dict(awards))

def read(path):
    chunk=[]
    with open(path,encoding='utf-8-sig') as f:
        for line in f:
            if line.startswith('Poker Hand #') and chunk:
                yield parse(''.join(chunk));chunk=[]
            if line.strip() or chunk:chunk.append(line)
    if chunk:yield parse(''.join(chunk))

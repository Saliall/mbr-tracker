"""Independent raw-text ledger and conditioned layer payouts. No product or generator imports."""
from __future__ import annotations
import re, subprocess, math
from collections import defaultdict
from functools import lru_cache
from fractions import Fraction as F
from decimal import Decimal
from itertools import product

N=r'[\d,]+'
def num(s):return int(s.replace(',',''))
def chars(text): return re.findall(r'(?<![A-Za-z0-9])([2-9TJQKA][cdhs])(?![A-Za-z0-9])',text)
def cardno(c):return 'cdhs'.index(c[1])*13+'23456789TJQKA'.index(c[0])
def money(s):
    v=Decimal(s.replace(',','').replace('$',''))*100
    if v!=int(v):raise ValueError(f'fractional cent {s}')
    return int(v)
def parse_hand(raw):
    lines=raw.strip().splitlines(); hd=lines[0]
    m=re.match(r"Poker Hand #([^:]+):\s*Tournament #(\d+),.*?Mystery Battle Royale \$([\d.,]+).*?Level\s*\d+\s*\(("+N+r")/("+N+r")(?:\(("+N+r")\))?\).*?([\d/]{10} \d\d:\d\d:\d\d)",hd)
    if not m:raise ValueError(hd)
    hand,tour,lim,sb,bb,ante,dt=m.groups()
    tb=re.search(r"(\d+)-max Seat #(\d+) is the button",lines[1]);cap,btn=map(int,tb.groups())
    stacks={};seats={};holes={};gross=defaultdict(int);ref=defaultdict(int);won=defaultdict(int);live=defaultdict(int)
    st=0;board=[];events=[];fold={};summary=False;pot=None;rake=None;showdown=False
    def add(n,x,action,livepay=False):
        if x<0:raise ValueError((hand,n,x,action))
        gross[n]+=x
        if livepay:live[n]+=x
        events.append((st,n,action,gross[n]-ref[n]))
    def addcards(n,cs):
        if cs and n in holes and sorted(holes[n])!=sorted(cs):raise ValueError((hand,n,cs,holes[n]))
        if len(cs)==2:holes[n]=cs
    for line in lines[2:]:
        line=line.strip()
        if not line:continue
        if line.startswith('*** SUMMARY'):summary=True;continue
        if summary:
            if line.startswith('Total pot'):
                p=re.match(fr'Total pot ({N})(?:\s*\|\s*Rake ({N}))?',line);pot=num(p[1]);rake=num(p[2] or '0')
            if line.startswith('Seat '):
                n=re.search(r'^Seat (\d+):',line)
                if n and ('showed [' in line or 'mucked [' in line):
                    name=next((x for x,v in seats.items() if v==int(n[1])),None)
                    if name:addcards(name,chars(line.split(']')[0]))
            continue
        if line.startswith('Seat '):
            z=re.match(fr'Seat (\d+): (.+?) \(({N}) in chips\)',line)
            seats[z[2]]=int(z[1]);stacks[z[2]]=num(z[3]);continue
        if line.startswith('***'):
            for tag,idx in [('FLOP',1),('TURN',2),('RIVER',3)]:
                if line.startswith('*** '+tag):
                    st=idx;live.clear();cs=chars(line);board=cs if len(cs)>1 else board+cs
                    assert len(board)==(0,3,4,5)[st],(hand,line)
            if 'SHOWDOWN' in line or 'SHOW DOWN' in line:showdown=True
            continue
        if line.startswith('Dealt to '):
            if ' [' in line: n,cs=line[9:].split(' [',1);addcards(n,chars('['+cs))
            continue
        z=re.match(fr'Uncalled bet \(({N})\) returned to (.+)$',line)
        if z:
            n=z[2];x=num(z[1]);ref[n]+=x;live[n]-=x;events.append((st,n,'refund',gross[n]-ref[n]));continue
        z=re.match(fr'(.+?) collected ({N}) from ',line)
        if z:won[z[1]]+=num(z[2]);continue
        if ': ' not in line:raise ValueError((hand,line))
        n,a=line.split(': ',1);assert n in stacks,(hand,n)
        if a.startswith('shows ') or a.startswith('mucks '):
            addcards(n,chars(a.split(']')[0]));continue
        if a.startswith(('doesn\'t show','mucks','sits out','is sitting out')):continue
        if a.startswith('posts '):
            x=re.search('('+N+')',a).group(1);add(n,num(x),'post',('blind' in a and 'ante' not in a));continue
        if a.startswith('folds'):fold[n]=st;events.append((st,n,'fold',gross[n]-ref[n]));continue
        if a.startswith('checks'):events.append((st,n,'check',gross[n]-ref[n]));continue
        z=re.match(fr'(calls|bets) ({N})',a)
        if z:add(n,num(z[2]),z[1],True);continue
        z=re.match(fr'raises (?:{N} )?to ({N})',a)
        if z:add(n,num(z[1])-live[n],'raises',True);continue
        raise ValueError((hand,line))
    paid={p:gross[p]-ref[p] for p in stacks}
    assert pot is not None and rake==0 and pot==sum(paid.values())==sum(won.values()),(hand,pot,paid,dict(won),rake)
    assert all(0<=paid[p]<=stacks[p] for p in stacks),(hand,stacks,paid)
    assert all(p in seats for p in won),(hand,won)
    allcs=board+sum(holes.values(),[]);assert len(set(allcs))==len(allcs),(hand,allcs)
    return dict(id=hand,tournament=tour,limit_cents=money(lim),dt=dt,sb=num(sb),bb=num(bb),ante=num(ante or '0'),cap=cap,button=btn,
        stage='Rush' if cap==5 else 'Final' if cap==9 else 'unclassified',seats=seats,stacks=stacks,holes=holes,board=board,
        gross=dict(gross),refunds=dict(ref),wins=dict(won),paid=paid,events=events,folds=fold,pot=pot,showdown=(len(stacks)-len(fold)>1),showdown_marker=showdown)
def summary(raw):
    hd=re.search(r'^Tournament #(\d+),.*?Mystery Battle Royale \$([\d.,]+)',raw,re.M)
    if not hd:raise ValueError(raw[:150])
    def get(rx):m=re.search(rx,raw,re.I|re.M);return m[1] if m else None
    buy=get(r'^Buy-in:\s*(.+)$')
    components=[F(Decimal(s.replace(',',''))*100) for s in re.findall(r'\$?([\d,.]+)',buy)] if buy is not None else None
    prize=get(r'^You received a total of \$([\d,]+(?:\.\d+)?)')
    place=get(r'You finished the tournament in (\d+)')
    lineprize=get(r'^\s*\d+(?:st|nd|rd|th)?\s*:\s*Hero,\s*\$([\d,]+(?:\.\d+)?)')
    # Placement line does not identify total bounty-inclusive receipts. Missing remains unknown.
    cost=sum(components) if components is not None else None
    if cost is not None:
        assert cost.denominator==1,('non-payable fractional-cent outlay',cost)
        cost=int(cost)
    payout=None if prize is None else money(prize)
    net=(payout-cost) if payout is not None and cost is not None else None
    return dict(tournament=hd[1],currency='USD',limit_cents=money(hd[2]),cost_components_cents=[str(v) for v in components] if components is not None else None,cost_cents=cost,
        main_entry_cents=str(components[0]) if components and len(components)==3 else None,
        fee_cents=str(components[1]) if components and len(components)==3 else None,
        bounty_entry_cents=str(components[2]) if components and len(components)==3 else None,
        bounty_payout_cents=payout-money(lineprize) if lineprize is not None and payout is not None else None,
        payout_cents=payout,rank_line_cents=None if lineprize is None else money(lineprize),net_cents=net,roi_pct=str(F(100*net,cost)) if cost and net is not None else None,
        place=int(place) if place else None,players=int(v) if (v:=get(r'^([\d,]+) Players')) and ',' not in v else (num(v) if v else None),
        prize_pool_cents=money(v) if (v:=get(r'^Total Prize Pool:\s*\$([\d.,]+)')) else None,
        start=get(r'^Tournament started\s+(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d)'))

class Engine:
    def __init__(self, path):self.proc=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1);self.enumerated=0
    @lru_cache(maxsize=100000)
    def hist(self,hands,board,dead):
        # No random input, no float comparisons. Cards mapped to distinct indices 0..51.
        v=[len(hands),len(board),len(dead)]+[cardno(c) for pair in hands for c in pair]+[cardno(c) for c in board+dead]
        self.proc.stdin.write(' '.join(map(str,v))+'\n');self.proc.stdin.flush();s=self.proc.stdout.readline().strip()
        if not s or s.startswith('ERROR'):raise RuntimeError((s,v))
        h={int(a):int(b) for a,b in (x.split(':') for x in s.split())}
        assert sum(h.values())==math.comb(52-2*len(hands)-len(board)-len(dead),5-len(board))
        self.enumerated+=sum(h.values());return h
    def close(self):self.proc.stdin.close();self.proc.wait(timeout=10)
def pays(mask,n,amt):
    idx=[i for i in range(n) if mask>>i&1];q,r=divmod(amt,len(idx))
    v=[0]*n
    for j,i in enumerate(idx):v[i]=q+(j<r)
    return tuple(v)
def canon(eligible,holes,board):
    """Suit-isomorphic cache key, still preserving participant/tie-priority order. Dead cards exactly as known."""
    h=[sorted(holes[p]) for p in eligible];dead=sorted(c for p,pair in holes.items() if p not in eligible for c in pair)
    suit={};ren=lambda c: c[0]+suit.setdefault(c[1],'cdhs'[min(len(suit),3)])
    # Cache only identical cards up to a global suit permutation (not a rank/category approximation).
    return tuple(tuple(sorted(ren(c) for c in pair)) for pair in h),tuple(sorted(ren(c) for c in board)),tuple(sorted(ren(c) for c in dead))
def layer_specs(g):
    paid=g['paid'];f=g['folds'];alive={p for p in paid if p not in f};btn=g['button'];cap=g['cap']
    levels=sorted({paid[p] for p in alive if paid[p]});L=[];low=0
    for high in levels:
        e=sorted((p for p in alive if paid[p]>=high),key=lambda p:(g['seats'][p]-btn-1)%cap)
        amt=sum(max(0,min(high,v)-low) for v in paid.values())
        if amt:L.append(dict(low=low,high=high,amount=amt,eligible=e));low=high
    if sum(x['amount'] for x in L)!=g['pot']:raise ValueError(('unmatched live cap',g['id']))
    return L

def score(g,engine,hero='Hero'):
    p=g['paid'];L=layer_specs(g);holes=g['holes'];f=g['folds'];events=g['events'];actual_options=[]
    for l in L:
        el=l['eligible'];high=l['high'];amt=l['amount'];n=len(el)
        # When each final contribution to this bounded band has arrived (including dead money).
        need={q:min(v,high) for q,v in p.items() if v>l['low']};reached={}
        for st,q,a,t in events:
            if q in need and q not in reached and t>=need[q]:reached[q]=st
        assert set(need)==set(reached)
        lock=max(reached.values(),default=0);l['street']=lock
        l['capped_allin']=any(p[q]==high and g['stacks'][q]==p[q] for q in el)
        # For exact checks and partial attribution use all physically possible winner sets, constrained by known board and holes.
        if n==1: masks=[1]
        elif all(q in holes for q in el) and len(g['board'])==5:
            masks=list(engine.hist(*canon(el,holes,g['board'])))
        else:
            masks=range(1,1<<n)
            if len(g['board'])==5:
                known=[q for q in el if q in holes]
                if known:
                    best=next(iter(engine.hist(*canon(known,holes,g['board']))))
                    knownmask=sum(1<<el.index(q) for q in known)
                    bestmask=sum(1<<el.index(q) for i,q in enumerate(known) if best>>i&1)
                    masks=[m for m in masks if (m&knownmask) in (0,bestmask)]
        opts={pays(m,n,amt) for m in masks}
        actual_options.append(tuple(x for x in opts if all(v<=g['wins'].get(q,0) for q,v in zip(el,x))))
        l['conditional_folds']=sorted(q for q,s in f.items() if s>lock and p[q]>=high)
    candidates=[]
    for choice in product(*actual_options):
        totals=defaultdict(int)
        for l,shares in zip(L,choice):
            for q,v in zip(l['eligible'],shares):totals[q]+=v
        if all(totals[q]==g['wins'].get(q,0) for q in p):candidates.append(choice)
    if not candidates:raise ValueError(('reported payout incompatible with integer-pot ranking or unresolved cards',g['id'],L,g['board'],g['holes'],g['wins']))
    ev_total=F(0);unknown=[];adj=False;earliest=4
    for j,l in enumerate(L):
        el=l['eligible'];n=len(el);amt=l['amount'];lock=l['street']
        opts={x[j] for x in candidates}
        l['actual_shares']=list(next(iter(opts))) if len(opts)==1 else None
        keep={x[el.index(hero)] if hero in el else 0 for x in opts};actual=next(iter(keep)) if len(keep)==1 else None
        l['actual_hero']=actual;l['outcomes']=None;l['winner_masks']=None
        if hero not in el:exp=F(0);s='ineligible'
        elif len(el)==1 or not l['capped_allin'] or lock==3:exp=F(actual) if actual is not None else None;s='actual' if exp is not None else 'unidentified_layer'
        elif l['conditional_folds']:exp=None;s='later_fold'
        elif any(q not in holes for q in el):exp=None;s='unknown_cards'
        else:
            hist=engine.hist(*canon(el,holes,g['board'][:(0,3,4,5)[lock]]));den=sum(hist.values());idx=el.index(hero)
            exp=F(sum(pays(mask,n,amt)[idx]*cnt for mask,cnt in hist.items()),den)
            s='exact_runout';l['winner_masks']=hist;l['outcomes']=den;adj=True
        if hero in el and l['capped_allin'] and len(el)>1:earliest=min(earliest,lock)
        if exp is None:unknown.append(s)
        else:ev_total+=exp
        l['status']=s;l['expected_hero']=str(exp) if exp is not None else None
    # Rival estimands, pre-comparison, not fallbacks for missing primary expectations.
    last=max((st for st,q,a,t in events if a in ('post','check','bets','raises','calls','fold')),default=0)
    alt={name:[] for name in ('fractional','eligible_only','terminal_lock')}
    for l in L:
        el=l['eligible'];n=len(el);amt=l['amount'];k=l['street'];s=l['status'];exp=l['expected_hero']
        b=F(exp) if exp is not None else None
        altd={name:b for name in alt}
        if s=='exact_runout':
            hist=l['winner_masks'];idx=el.index(hero);den=sum(hist.values())
            altd['fractional']=sum((F(amt*cnt,mask.bit_count()) for mask,cnt in hist.items() if mask&(1<<idx)),F())/den
            no_dead={q:holes[q] for q in el}
            h2=engine.hist(*canon(el,no_dead,g['board'][:(0,3,4,5)[k]]))
            altd['eligible_only']=F(sum(pays(mask,n,amt)[idx]*cnt for mask,cnt in h2.items()),sum(h2.values()))
        if hero in el and l['capped_allin'] and n>1 and last>k:
            if last==3:
                altd['terminal_lock']=None if l['actual_hero'] is None else F(l['actual_hero'])
            elif all(q in holes for q in el):
                h3=engine.hist(*canon(el,holes,g['board'][:(0,3,4,5)[last]]));idx=el.index(hero)
                altd['terminal_lock']=F(sum(pays(mask,n,amt)[idx]*cnt for mask,cnt in h3.items()),sum(h3.values()))
        for name,val in altd.items():alt[name].append(val)
    alternatives={name:(None if any(v is None for v in vv) else str(sum(vv,F())-p[hero])) for name,vv in alt.items()}
    net=g['wins'].get(hero,0)-p[hero];ev=None if unknown else ev_total-p[hero];bb=g['bb']
    strict_missing=any(st>earliest and a in ('fold','check','bets','calls','raises') for st,q,a,t in events)
    # Check-only lines also encode choices; this conservative policy excludes them.
    status='+'.join(sorted(set(unknown))) if unknown else ('adjusted_exact' if adj else 'actual')
    return dict(id=g['id'],tournament=g['tournament'],hero=hero,dt=g['dt'],stage=g['stage'],limit_cents=g['limit_cents'],bb=bb,pot=g['pot'],
        paid=p[hero],gross=g['gross'].get(hero,0),refund=g['refunds'].get(hero,0),collected=g['wins'].get(hero,0),net=net,
        net_bb=str(F(net,bb)),ev_net=str(ev) if ev is not None else None,ev_bb=str(ev/bb) if ev is not None else None,ev_status=status,
        strict_ev_net=str(ev) if ev is not None and not strict_missing else None,strict_later_action=strict_missing,
        alternative_ev_net=alternatives,layers=L,players={q:[g['stacks'][q],g['gross'].get(q,0),g['refunds'].get(q,0),p[q],g['wins'].get(q,0)] for q in g['seats']},showdown=g['showdown'])

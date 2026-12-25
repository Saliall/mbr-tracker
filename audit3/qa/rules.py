"""Third-party-dependency-free no-limit hold'em referee; all amounts are integral tournament chips."""
from collections import Counter
from itertools import combinations
from functools import lru_cache
from random import Random

class Invalid(ValueError): pass

def need(test, message):
    if not test: raise Invalid(message)

RANK="23456789TJQKA"
SUITS="cdhs"

def valid_card(c):
    return len(c)==2 and c[0] in RANK and c[1] in SUITS

def five(cards):
    freq=Counter(RANK.index(c[0])+2 for c in cards)
    groups=sorted(((v,k) for k,v in freq.items()),reverse=True)
    ranks=sorted(freq, reverse=True)
    straight=(ranks[0] if len(ranks)==5 and ranks[0]-ranks[-1]==4 else 5 if ranks==[14,5,4,3,2] else 0)
    flush=len({c[1] for c in cards})==1
    if straight and flush: return (8,straight)
    if groups[0][0]==4: return (7,groups[0][1],groups[1][1])
    if [g[0] for g in groups]==[3,2]: return (6,groups[0][1],groups[1][1])
    if flush: return (5,*ranks)
    if straight: return (4,straight)
    kind={3:3,2:2 if groups[1][0]==2 else 1,1:0}[groups[0][0]]
    return (kind,*(k for n,k in groups))

@lru_cache(maxsize=16384)
def score(cards): return max(five(f) for f in combinations(cards,5))

class Dealer:
    def __init__(self, seats, button, sb, bb, *, enforce_turn=True):
        self.seats=sorted(seats)
        self.names={sid:n for sid,(n,v) in seats.items()}
        self.initial={n:v for n,v in seats.values()}
        self.stack=self.initial.copy(); self.out=set(); self.button=button
        self.sb=sb; self.bb=bb; self.street=0; self.fee=Counter(); self.live=Counter()
        self.put=Counter(); self.wait=set(); self.acted={}; self.bet=0; self.step=bb
        self.small=self.big=None; self.pos=None; self.enforce_turn=enforce_turn
        self.cards={}; self.board=[]; self.flags=set(); self.fifth=False
        need(len(self.seats)>=2 and len(self.initial)==len(seats),"seats/names not unique")
        need(button in seats and all(v>0 for v in self.initial.values()),"button/initial stack")
        need(0<sb<=bb,"invalid blind sizes")
    def ring(self,n):
        return sorted(self.initial,key=lambda x:(self.seats.index(self.seat(x))-self.seats.index(self.seat(n))-1)%len(self.seats))
    def seat(self,n): return next(s for s in self.seats if self.names[s]==n)
    def debit(self,n,v,live=True):
        need(n in self.initial and 0<v<=self.stack[n],f"invalid debit {n}:{v}")
        self.stack[n]-=v; self.put[n]+=v
        if live: self.live[n]+=v
        else: self.fee[n]+=v
    def forced(self,n,kind,v):
        need(self.street==0,"forced post after hand began")
        if kind=="ante":
            need(n not in self.fee and self.small is None and self.big is None,"duplicate/late ante")
            self.debit(n,v,False); return
        need(kind in ("small blind","big blind"),"unexpected forced kind")
        need(v==min(self.stack[n],self.sb if kind=="small blind" else self.bb),"incorrect blind amount")
        if kind=="small blind": need(self.small is None,"multiple small blinds"); self.small=n
        else: need(self.big is None,"multiple big blinds"); self.big=n
        self.debit(n,v)
    def open(self):
        need(self.street==0,"duplicate start")
        btn=self.names[self.button]; seq=self.ring(btn)
        expected_sb=btn if len(self.seats)==2 else seq[0]
        expected_bb=seq[0] if len(self.seats)==2 else seq[1]
        need(self.small==expected_sb or (not self.stack[expected_sb] and self.small is None),"incorrect SB seat")
        need(self.big==expected_bb or (not self.stack[expected_bb] and self.big is None),"incorrect BB seat")
        self.big=expected_bb
        self.street=1; self.bet=self.bb; self.pos=self.big; self.wait=self.awake()
        self.settle()
    def awake(self): return {n for n in self.initial if n not in self.out and self.stack[n]>0}
    def settle(self):
        awake=self.awake(); self.wait.intersection_update(awake)
        if len(awake)<=1:
            for n in awake:
                rivals=[self.live[k] for k in self.initial if k!=n and k not in self.out]
                if not rivals or max(rivals)<=self.live[n]: self.wait.discard(n)
    def action(self,n,kind,v=0,allin=False,delta=None):
        need(self.street in (1,2,3,4) and n in self.wait,f"{n} action without opportunity ({kind}, {sorted(self.wait)})")
        want=next(k for k in self.ring(self.pos) if k in self.wait)
        need(not self.enforce_turn or n==want,f"actor {n}, expected {want}")
        self.pos=n; self.wait.discard(n); owes=max(0,self.bet-self.live[n])
        if len(self.awake())==1:owes=max(0,max((self.live[k] for k in self.initial if k!=n and k not in self.out),default=0)-self.live[n])
        if kind=="fold": self.out.add(n)
        elif kind=="check": need(not owes,"check facing a live wager")
        elif kind=="call":
            need(owes>0 and v==min(owes,self.stack[n]),f"incorrect call {v}; owes {owes} stack {self.stack[n]}")
            self.debit(n,v)
        else:
            need(kind in ("bet","raise"),"unknown action")
            need((kind=="bet")==(self.bet==0),f"{kind} vs {self.bet}")
            target=v; inc=target-self.bet; cost=target-self.live[n]
            need(inc>0 and (delta is None or delta==inc),"invalid raise increment/target")
            need(any(k!=n and self.live[k]+self.stack[k]>self.bet for k in self.awake()),"increase cannot be contested above current price")
            need(inc>=self.step or cost==self.stack[n],"subminimum non-all-in")
            if n in self.acted:
                prev,step,had_live_bet=self.acted[n]
                need(not had_live_bet or self.bet-prev>=step,"betting not reopened to this actor")
            self.debit(n,cost)
            if inc>=self.step: self.step=inc
            else: self.flags.add("short_raise")
            self.bet=target; self.wait=self.awake()-{n}
        if kind not in ("check","fold"):
            need(not allin or self.stack[n]==0,"false all-in marker")
            if self.stack[n]==0: self.flags.add("allin")
        self.acted[n]=(self.bet,self.step, self.bet>0); self.settle()
    def returned(self,n,v):
        need(not self.wait,"refund before betting closed")
        need(n not in self.out and n in self.initial and 0<v<=self.put[n],"invalid refund owner/size")
        extra=self.live[n]-max(self.live[k] for k in self.initial if k!=n)
        if v==extra:self.live[n]-=v
        else:
            dead=self.fee[n]-max(self.fee[k] for k in self.initial if k!=n)
            need(extra==0 and v==dead==self.put[n]-max(self.put[k] for k in self.initial if k!=n),"incorrect refund")
            self.fee[n]-=v;self.flags.add("dead_ante_return")
        self.stack[n]+=v;self.put[n]-=v
        self.flags.add("refund")
    def closed_money(self):
        live=sorted((self.live[n] for n in self.initial),reverse=True)
        need(live[0]==live[1],f"uncalled wager still inside pot: excess {live[0]-live[1]}")
    def next(self,board):
        self.closed_money()
        need(not self.wait and len(self.out)<len(self.initial)-1,"board after incomplete/terminal hand")
        need(len(board)=={1:3,2:4,3:5}.get(self.street) and board[:len(self.board)]==self.board,"wrong board length/prefix")
        self.street+=1;self.board=board;self.pos=self.names[self.button];self.wait=self.awake()
        self.bet=0;self.step=self.bb;self.live.clear();self.acted.clear();self.settle()
        self.unique()
    def unique(self):
        visible=self.board+[c for hole in self.cards.values() for c in hole]
        need(all(valid_card(c) for c in visible) and len(visible)==len(set(visible)),"card invalid or duplicated")
    def show(self,n,c):
        need(n in self.initial and len(c)==2 and (n not in self.cards or set(self.cards[n])==set(c)),f"hole cards contradicted: {n}")
        self.cards[n]=c;self.unique()
    def finish(self,total,collect):
        need(not self.wait,"premature end; still awaiting "+str(self.wait))
        self.closed_money(); self.unique();need(all(n in self.initial and n not in self.out and v>=0 for n,v in collect.items()),"ineligible or negative award")
        need(total==sum(self.put.values())==sum(collect.values()),f"pot conservation {total}/{sum(self.put.values())}/{sum(collect.values())}")
        players=set(self.initial)-self.out
        need(len(players)==1 or len(self.board)==5,"showdown before fifth board card")
        gross=Counter();low=0; partial=False; maxima=Counter(); pools=[]
        for level in sorted(set(self.put.values())-{0}):
            paid={n for n,p in self.put.items() if p>=level}
            eligible=paid-self.out;need(eligible,"layer without eligible player")
            chips=(level-low)*len(paid);low=level
            if pools and pools[-1][0]==eligible: pools[-1]=(eligible,chips+pools[-1][1])
            else: pools.append((eligible,chips))
        if len(pools)>1 and any(len(p)>1 for p,_ in pools): self.flags.add("side_pot")
        for eligible,chips in pools:
            if len(eligible)>1:
                if not eligible<=self.cards.keys():
                    partial=True; known=eligible & self.cards.keys()
                    if known:
                        r={n:score(tuple(sorted(self.board+self.cards[n]))) for n in known}
                        eligible={n for n in eligible if n not in known or r[n]==max(r.values())}
                    for n in eligible: maxima[n]+=chips
                    continue
                r={n:score(tuple(sorted(self.board+self.cards[n]))) for n in eligible}
                eligible={n for n in eligible if r[n]==max(r.values())}
            if len(eligible)>1: self.flags.add("tie")
            winners=[n for n in self.ring(self.names[self.button]) if n in eligible]
            base,odd=divmod(chips,len(winners))
            if odd:self.flags.add("odd_chip")
            for i,n in enumerate(winners):gross[n]+=base+(i<odd)
        if not partial: need(all(gross[n]==collect.get(n,0) for n in self.initial), f"wrong award: {dict(gross)} vs {dict(collect)}")
        else:
            need(all(gross[n]<=collect.get(n,0)<=gross[n]+maxima[n] for n in self.initial),"impossible gross award even with hidden cards")
            self.flags.add("hidden_showdown")
            # Establish existence, never identity. Do not retain hypothetical cards
            # or use these witnesses as revealed information for EV.
            missing=sorted(players-self.cards.keys())
            visible=set(self.board).union(*(set(c) for c in self.cards.values()))
            stock=sorted({v+c for v in RANK for c in SUITS}-visible)
            known={n:score(tuple(sorted(self.board+self.cards[n]))) for n in players & self.cards.keys()}
            order=self.ring(self.names[self.button]);rng=Random(170903)
            def feasible(hyp):
                ranks=dict(known)
                for n,h in zip(missing,hyp):ranks[n]=score(tuple(sorted(self.board+list(h))))
                check=Counter()
                for elig,chips in pools:
                    maximum=max(ranks[k] for k in elig)
                    w=[k for k in order if k in elig and ranks[k]==maximum]
                    base,odd=divmod(chips,len(w))
                    for i,k in enumerate(w):check[k]+=base+(i<odd)
                return all(check[k]==collect.get(k,0) for k in self.initial)
            if len(missing)==1:
                found=any(feasible([c]) for c in combinations(stock,2))
                need(found,"no physical completion of one hidden holding yields awards")
            else:
                found=False
                for _ in range(600):
                    trial=rng.sample(stock,2*len(missing))
                    if feasible([trial[i:i+2] for i in range(0,len(trial),2)]):found=True;break
            self.flags.add("hidden_feasible_witness" if found else "hidden_feasibility_unresolved")
        return {n:self.stack[n]+collect.get(n,0) for n in self.initial}

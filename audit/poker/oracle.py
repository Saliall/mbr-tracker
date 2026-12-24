"""Audit-only, independent PokerCraft behavioural oracle. No tracker imports.
Reconstruct prefixes from text, not the database event/stat ledger. Not a game
validator or equity calculator. Unknown/malformed examples are reported, not
coerced into evidence. Names/hand IDs never printed by the audit CLI.
"""
from collections import defaultdict, Counter
import re
import json
import argparse
import sqlite3
from pathlib import Path

STREETS = ("Preflop", "Flop", "Turn", "River")
RAISE, CALL, FOLD, CHECK, BET = "raises", "calls", "folds", "checks", "bets"
ACT = {RAISE,CALL,FOLD,CHECK,BET}


def pos(seats, small, big, button, size):
    ring = sorted(seats, key=seats.get)
    bb = ring.index(big)
    clockwise = ring[bb+1:] + ring[:bb+1]
    field = [n for n in clockwise if n not in (small, big)]
    out = {big: "BB"}
    if small:
        out[small] = "BTN/SB" if size==9 and len(ring)==2 else "SB"
    if size != 9 or field and seats[field[-1]] == button:
        if field: out[field.pop()] = "BTN"
    if field: out[field.pop()] = "CO"
    if field:
        # Distinguish the published 5-handed Rush UTG alias from Final HJ.
        out[field.pop()] = "UTG" if size !=9 and len(field)==1 else "HJ"
    for n, label in zip(field, ("UTG", "UTG+1", "MP", "MP+1")):
        out[n] = label
    return out


def evaluate(raw, who="Hero"):
    initial = {}; seats = {}; paid = Counter(); street_paid = Counter()
    won = Counter(); ante = Counter(); folded = set()
    body = raw.split("*** SUMMARY ***",1)[0].splitlines()
    size, button = map(int,re.search(r"(\d+)-max Seat #(\d+)",body[1]).groups())
    bb = int(re.search(r"/([\d,]+)\([\d,]+\)\)",body[0]).group(1).replace(",",""))
    small = big = None
    earned = Counter(); eligible = Counter()
    st = -1; price = 0; step = bb; acted_at = {}
    log = [[] for _ in range(4)]
    floppers = set(); post_decided = set(); seen_show = False
    initiative = None; cbetter = None; checked_flop = False
    def mark(k, hit, *, hand=False):
        if hand:
            eligible[k] = 1
            if hit: earned[k] = 1
        else:
            eligible[k] += 1
            earned[k] += int(hit)
    for line in body[2:]:
        if line.startswith("Seat "):
            seat,n,x = re.fullmatch(r"Seat (\d+): (.+) \(([\d,]+) in chips\)",line).groups()
            seats[n] = int(seat); initial[n] = int(x.replace(",","")); continue
        if line.startswith("*** HOLE"):
            roles = pos(seats, small, big, button, size)
            st,price = 0,bb
            continue
        if line.startswith(("*** FLOP","*** TURN","*** RIVER")):
            if st == 0:
                pf = [n for n,k,_,_ in log[0] if k==RAISE]
                initiative = pf[-1] if pf else None
                floppers = set(seats)-folded
            else:
                street_agg = [n for n,k,_,_ in log[st] if k in (RAISE,BET)]
                if st==1:
                    actors = {n for n in initial if n not in folded and paid[n]<initial[n]}
                    checked_flop = (len(actors)==2 and initiative in actors
                                    and not street_agg
                                    and actors<={n for n,k,_,_ in log[1] if k==CHECK})
                if not street_agg or cbetter!=street_agg[0] or cbetter!=street_agg[-1]: cbetter=None
            st += 1; street_paid.clear(); acted_at.clear()
            price,step = 0,bb
            if st==1: cbetter = initiative
            continue
        if line.startswith(("*** SHOW DOWN","*** SHOWDOWN")) or ": shows [" in line:
            seen_show=True; continue
        if " collected " in line and line.endswith(" from pot"):
            n,amount = line.rsplit(" collected ",1)
            won[n] += int(amount.split()[0].replace(",",""));continue
        if line.startswith("Uncalled bet "):
            x,n = re.fullmatch(r"Uncalled bet \(([\d,]+)\) returned to (.+)",line).groups()
            amount = int(x.replace(",","")); other = set(initial)-{n}
            # Legacy format can refund the compulsory ante separately from
            # the full live blind in HU with all opposing chips in the ante.
            ar = st==0 and not log[0] and len(other)==1 and not folded
            if ar:
                o=next(iter(other))
                ar = (paid[o]==initial[o]==ante[o] and amount==ante[n]-ante[o]
                      and amount!=street_paid[n] and 0<street_paid[n]<paid[n]<initial[n])
            paid[n]-=amount
            if ar: ante[n]-=amount
            else: street_paid[n]-=amount
            continue
        if ": " not in line: continue
        n, tail = line.split(": ",1)
        if tail.startswith("posts "):
            kind,x=tail[6:].rsplit(" ",1)
            amount=int(x.replace(",",""));paid[n]+=amount
            if kind=="the ante": ante[n]+=amount
            else:
                street_paid[n]+=amount
                if kind=="small blind": small=n
                elif kind=="big blind": big=n
            continue
        words=tail.replace(",","").split()
        k=words[0]
        if k not in ACT: raise ValueError("unrecognised action")
        live=set(initial)-folded
        responsive={o for o in live if o!=n and paid[o]<initial[o]}
        if responsive: due=max(0,price-street_paid[n])
        else: due=max([0]+[street_paid[o]-street_paid[n] for o in live if o!=n])
        can = (bool(responsive) and initial[n]-paid[n]>due and
               (n not in acted_at or price-acted_at[n]>=step))
        legal = n in live and paid[n]<initial[n] and bool(due or can)
        agg = [(o,t) for o,t,_,_ in log[st] if t in (RAISE,BET)]
        amount = (int(words[3])-street_paid[n] if k==RAISE else
                  int(words[1]) if k in (BET,CALL) else 0)
        jam = k==RAISE and paid[n]+amount==initial[n]
        if st and legal: post_decided.add(n)
        if n==who and legal:
            if not st:
                nr=len(agg)
                raisers = [o for o,_ in agg]
                first_raise=next((i for i,(_,a,_,_) in enumerate(log[0]) if a==RAISE),None)
                callers=[o for o,a,_,_ in log[0] if a==CALL]
                limped=any(a==CALL for _,a,_,_ in log[0][:first_raise])
                since_last=[] if not nr else [o for o,a,_,_ in reversed(log[0][max(i for i,(_,a,_,_) in enumerate(log[0]) if a==RAISE)+1:]) if a==CALL]
                first = not any(o==n for o,_,_,_ in log[0])
                mark("VPIP",k in (CALL,RAISE),hand=True);mark("PFR",k==RAISE,hand=True)
                if can:
                    mark("Push",jam)
                    if size==9: mark("Raise",k==RAISE);mark("PFR legal",k==RAISE,hand=True)
                    if nr in (1,2): mark(("3bet","4bet")[nr-1],k==RAISE)
                    if nr==0 and callers:mark("Iso",k==RAISE)
                    if nr==1 and since_last:mark("Squeeze",k==RAISE)
                    if first and nr==0 and not callers and (due or size!=9):mark("RFI",k==RAISE)
                    if first and nr==0 and not callers and due:
                        mark("Open push",jam)
                        if roles[n] in ("CO","BTN","BTN/SB","SB"):mark("Steal",k==RAISE)
                if first and due and nr==0:mark("Limp",k==CALL)
                if due and nr==1:
                    mark("Call vs open",k==CALL);mark("Fold vs open",k==FOLD)
                    o=raisers[0]
                    if can and not limped and not since_last and paid[o]<initial[o]:
                        mark("Rejam",jam)
                    if (not limped and not since_last and roles[o] in ("CO","BTN","SB","BTN/SB")
                            and roles[n] in ("BB","SB") and o!=n):
                        mark("Call vs Steal",k==CALL);mark("Fold vs Steal",k==FOLD)
                        if can: mark("3Bet vs Steal",k==RAISE)
                    has_voluntary=any(p==n and a in (CALL,RAISE) for p,a,_,_ in log[0])
                    rem={q for q in live if initial[q]-paid[q]>max(0,price-street_paid[q])}
                    def offset(q): return (seats[q]-seats[n])%size
                    if not has_voluntary and len(rem)>1 and any(
                        0<offset(q)<offset(o) and (q not in acted_at or price-acted_at[q]>=step)
                        for q in rem-{n,o}):
                        mark("Cold call",k==CALL)
                if due and nr in (2,3) and raisers[-2]==n:
                    tag="3bet" if nr==2 else "4bet"
                    mark("Fold vs "+tag,k==FOLD);mark("Call vs "+tag,k==CALL)
                if due and raisers and paid[raisers[-1]]==initial[raisers[-1]]:
                    mark("Call push",k==CALL)
                    if len(live)==2:
                        mark("Call direct push",k==CALL);mark("Fold direct push",k==FOLD)
                        o=raisers[-1]; rel="Cover" if initial[n]>initial[o] else "Covered" if initial[n]<initial[o] else "Equal"
                        mark("Call direct push · "+rel,k==CALL)
            else:
                label=STREETS[st]; first=not any(o==n for o,_,_,_ in log[st])
                if size==9:
                    if not agg and can:mark(label+" bet",k==BET)
                    if due:
                        mark(label+" fold facing wager",k==FOLD)
                        if can:mark(label+" raise",k==RAISE)
                if not agg and can and first and n==cbetter:
                    mark(label+" cbet",k==BET)
                    if st==1:mark("Missed Flop cbet",k==CHECK)
                if due and len(agg)==1 and agg[0]==(cbetter,BET) and cbetter!=n:
                    mark("Fold vs "+("flop" if st==1 else label)+" cbet",k==FOLD)
                previous=[a for o,a,_,_ in log[st] if o==n]
                if due and can and previous and previous[-1]==CHECK:
                    mark("Check raise",k==RAISE);mark(label+" check-raise",k==RAISE)
                if not agg and can and st==1 and initiative in responsive and not any(o==initiative for o,_,_,_ in log[1]):
                    mark("Flop donk",k==BET)
                if st==2 and checked_flop and not agg and can and first:
                    if n==initiative:mark("Delayed Turn cbet",k==BET)
                    elif not any(o==initiative for o,_,_,_ in log[2]):mark("Turn probe",k==BET)
        log[st].append((n,k,amount,legal))
        if k==FOLD:folded.add(n)
        if k in (RAISE,BET):
            target=street_paid[n]+amount
            step=max(step,target-price);price=target
        paid[n]+=amount;street_paid[n]+=amount;acted_at[n]=price
    if who in floppers:
        live=set(initial)-folded
        reached=(False if who in folded or len(live)==1 else True if seen_show else
                 True if st==3 and all(paid[o]==initial[o] or
                        (street_paid[o]>=price and (o in acted_at or len([p for p in live if paid[p]<initial[p]])<=1)) for o in live) else None)
        mark("WWSF",won[who]>0)
        if reached is not None:
            mark("WTSD",reached)
            if who in post_decided:mark("WTSD postflop",reached)
            if reached:mark("W$SD",won[who]>0)
    return {k:(earned[k],v) for k,v in eligible.items()}


def scan(path):
    counts=Counter(); opp=Counter(); hits=Counter(); keys=Counter(); diffs=defaultdict(Counter)
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True) as db:
        for ident,stage,raw in db.execute('SELECT id,stage,raw FROM hands'):
            counts['hands']+=1
            try: expect={} if stage=='unknown' else evaluate(raw)
            except (TypeError,IndexError,ValueError,KeyError,AttributeError):counts['unsupported']+=1;continue
            got={k:(h,o) for k,h,o in db.execute("SELECT stat,hits,opps FROM stats WHERE hand_id=? AND name='Hero'",(ident,))}
            for k in expect.keys()|got.keys():
                e,g=expect.get(k,(0,0)),got.get(k,(0,0))
                opp[k]+=e[1];hits[k]+=e[0];keys[k]+=1
                if e!=g: diffs[k][(e,g)] +=1
            if got!=expect:counts['differing_hands:'+stage]+=1
    return dict(counts=dict(counts),observed={k:[hits[k],opp[k],keys[k]] for k in sorted(keys)},
                differences={k:[dict(expected=e,actual=g,hands=n) for (e,g),n in v.items()] for k,v in sorted(diffs.items())})


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("database")
    print(json.dumps(scan(a.parse_args().database),indent=2))

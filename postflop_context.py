"""Decision-prefix context, distinct from the number of eligible pot claimants."""
from collections import defaultdict
import json
from core import forced_ante_refund

ORDER = ("SB", "BB", "UTG", "UTG+1", "MP", "MP+1", "HJ", "CO", "BTN", "BTN/SB")
DECISIONS = ("bets", "checks", "calls", "raises", "folds")


def contexts(raw, roster):
    antes = defaultdict(int)
    paid = defaultdict(int)
    committed = defaultdict(int)
    folded = set()
    street = -1
    last = None
    price = 0
    wager_context = None
    acted=set()
    refunded_ante=False
    result = [[] for _ in range(4)]
    for st, name, kind, amount in json.loads(raw):
        if kind == "collect":
            continue
        st = max(0, st)
        if st != street:
            street = st
            committed.clear()
            last = None
            price = 0
            wager_context = None
            acted.clear()
        if kind in DECISIONS:
            active = {n for n, row in roster.items() if n not in folded and row[1] > paid[n]}
            # A shove still awaiting responses belongs to that wager context.
            # Once matched, its actor is no longer involved in active trading.
            pending = last not in active and last is not None and any(committed[n] < price for n in active)
            participants = active | ({last} if pending else set())
            if st and committed[name]<price and wager_context is not None:
                participants=wager_context
            relative = "unknown"
            if "Hero" in participants and len(participants) >= 2:
                ranks = {n: ("BTN/SB" if len(roster)==2 and roster[n][0]=="SB" else roster[n][0]) for n in participants}
                if all(p in ORDER for p in ranks.values()) and len(set(ranks.values()))==len(ranks):
                    ordered = sorted(participants,key=lambda n: ORDER.index(ranks[n]))
                    relative = "oop" if ordered[0]=="Hero" else "ip" if ordered[-1]=="Hero" else "middle"
            legal_price = price
            if refunded_ante and st==0 and len(active)==1:
                legal_price=max((committed[n] for n in roster if n!=name and n not in folded),default=0)
            legal = name in active and (committed[name]<legal_price or len(active)>1 and name not in acted)
            result[st].append(dict(actor=name,kind=kind,relative=relative,
                                   players="hu" if len(participants)==2 else "multi" if len(participants)>2 else "unknown",
                                   opponents=participants-{"Hero"},legal=legal))
            acted.add(name)
            if st and kind in ("bets","raises"):
                wager_context=active
        if kind == "folds":
            folded.add(name)
        ante_refund = kind == "return" and forced_ante_refund(st,name,amount,antes,paid,
                         {n:r[1] for n,r in roster.items()},acted,folded)
        if ante_refund:
            refunded_ante=True
        if kind == "return":
            amount = -amount
        paid[name] += amount
        if kind == "the ante" or ante_refund:
            antes[name] += amount
        if kind != "the ante" and not ante_refund:
            committed[name] += amount
        if kind in ("bets","raises","small blind","big blind"):
            price=max(price,committed[name])
            last=name
    return result


def direct_shove(raw, roster):
    """The unique direct preflop shove faced by Hero, if present."""
    paid = defaultdict(int)
    committed = defaultdict(int)
    folded = set()
    last = None
    for st,n,k,a in json.loads(raw):
        if st>0:
            break
        if n=="Hero" and k in DECISIONS and last and last != n and last not in folded:
            if (paid[last]==roster[last][1] and committed[last]>committed[n]
                    and len(set(roster)-folded)==2 and paid[n]<roster[n][1]):
                return last
        if k=="folds": folded.add(n)
        if k=="return": a=-a
        if k=="collect": continue
        paid[n]+=a
        if k!="the ante": committed[n]+=a
        if k=="raises": last=n
    return None

"""Read-only tactical event projection over the same archived action facts.

No new persistent ledger, schema migration, raw parsing, or legacy statistic
redefinition. Current wager attribution and original pre-bet pot are retained.
"""
from ev_coverage import uncovered, missing_status
from collections import defaultdict
from functools import lru_cache
import json

from line_filters import decode, DECISIONS

BANDS = ("quarter", "third", "half", "threequarter", "pot", "overbet", "unknown")
MODES = ("hero", "vs", "missed")
REACTIONS = {"folds": "fold", "calls": "call", "raises": "raise"}
ROSTER = "(SELECT json_group_array(json_array(x.name,x.position,x.stack,x.paid,x.won,x.folded)) FROM players x WHERE x.hand_id=h.id)"
FACTS = "h.actions,h.board,h.bb," + ROSTER


def sizing(amount, pot):
    if not pot or amount <= 0 or pot < 0:
        return "unknown"
    for key, n, d in zip(BANDS, (1, 1, 1, 3, 1), (4, 3, 2, 4, 1)):
        if amount*d <= pot*n:
            return key
    return "overbet"


def options(value, drill=False):
    if not isinstance(value, dict) or set(value)-{"mode","street","relative","players","band","reaction"}:
        raise ValueError("Invalid continuation analysis")
    v=dict(value)
    if (v.get("mode") not in MODES or type(v.get("street")) is not int or v["street"] not in (1,2,3)
            or v.get("relative","") not in ("","ip","oop","middle","unknown")
            or v.get("players","") not in ("","hu","multi")
            or v.get("band","total") not in ("total",*BANDS)
            or v.get("reaction","sample") not in ("sample","bet","response","fold","call","raise")
            or not drill and (v.get("band","total")!="total" or v.get("reaction","sample")!="sample")):
        raise ValueError("Invalid continuation analysis")
    return v


def facts(actions, board, bb, roster_json):
    """Eligible records from action prefix. Position is observed street action
    order, known only if every actionable street-start player acted."""
    roster, lines, _, raises, _, _, _, _ = decode(actions,board,bb,roster_json)
    if not raises:
        return []
    from postflop_context import contexts
    context=contexts(actions,roster)
    paid=defaultdict(int)
    folded=set()
    # Existing shared decode provides amounts, raise-to and pot before action.
    # This second linear prefix only retains remaining stack and fold state.
    by_street=[[] for _ in range(4)]
    for st,n,k,a in json.loads(actions):
        if st==-1 and k in ("the ante","small blind","big blind"):
            st=0
        if k!="collect":
            by_street[st].append((n,k,a))
    contender=None
    records=[]
    for st,events in enumerate(by_street):
        if not events:
            continue
        live=set(roster)-folded
        context_iter=iter(context[st])
        price=0
        last=None
        cbetter=None
        cband="unknown"
        cbet_recorded=False
        missed=False
        missed_bettor=None
        missed_band=None
        responded=set()
        raised=False
        line_iter=iter(lines[st])
        for n,k,a in events:
            if k not in DECISIONS:
                paid[n]+= -a if k=="return" else a
                if k in ("small blind","big blind"):
                    price=max(price,a)
                continue
            actor, kind, _, added, target, pot=next(line_iter)
            meta=next(context_iter)
            meta={k:v for k,v in meta.items() if k in ("relative","players")}
            meta["street"]=st
            relative=meta["relative"]
            if (n,k,a)!=(actor,kind,added):
                raise ValueError("Action facts mismatch")
            remaining=roster[n][1]-paid[n]
            can_bet=remaining>0 and any(q!=n and q not in folded and roster[q][1]>paid[q] for q in live)
            if st and n==contender and not price and can_bet and not cbet_recorded and k in ("checks","bets","folds"):
                cbet_recorded=True
                if n=="Hero":
                    records.append(dict(meta,mode="hero",kind="opportunity",band=sizing(added,pot) if k=="bets" else "total",action="bet" if k=="bets" else "check" if k=="checks" else "fold"))
                    missed=k=="checks" and relative=="oop"
                if k=="bets":
                    cbetter=n
                    cband=sizing(added,pot)
            # Direct responses to the original bet, never to an intervening raise.
            if st and not raised and k in REACTIONS and price>0 and remaining>0 and n not in folded:
                if cbetter and last==cbetter and n!=cbetter and n not in responded:
                    responded.add(n)
                    if cbetter=="Hero" or n=="Hero":
                        records.append(dict(meta,mode="hero" if cbetter=="Hero" else "vs",kind="response",band=cband,action=REACTIONS[k]))
                if missed and n=="Hero" and missed_bettor and last==missed_bettor:
                    records.append(dict(meta,mode="missed",kind="response",band=missed_band,action=REACTIONS[k]))
                    missed=False
            if st and missed and n!="Hero" and k=="bets" and not price:
                missed_bettor=n
                missed_band=sizing(added,pot)
            if k=="raises":
                raised=True
            if k=="folds":
                folded.add(n)
            if k in ("bets","raises"):
                price=target
                last=n
            paid[n]+=added
        contender=last if st==0 else cbetter if cbetter==last else None
    return records


def eligible(record, spec):
    return (record["mode"]==spec["mode"] and record["street"]==spec["street"]
            and all(not spec.get(k) or record[k]==spec[k] for k in ("relative","players"))
            and (spec.get("band","total")=="total" or record["band"]==spec["band"]))


def matches(record,spec):
    if not eligible(record,spec):
        return False
    r=spec.get("reaction","sample")
    if r=="sample":
        return record["kind"]==("opportunity" if spec["mode"]=="hero" else "response")
    if r=="bet":
        return record["kind"]=="opportunity" and record["action"]=="bet"
    return record["kind"]=="response" and (r=="response" or record["action"]==r)


def register(c):
    get=lru_cache(1)(facts)
    parse=lru_cache(16)(json.loads)
    def predicate(rule,*data):
        try:return any(matches(r,parse(rule)) for r in get(*data))
        except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,StopIteration):return None
    c.create_function("mbr_cbet_match",5,predicate,deterministic=True)


def prefilter(q, args, spec):
    # Every projected event is a subset of the established opportunity ledger.
    # This indexed necessary condition avoids decoding unrelated boards. The
    # actual event/size/role is still established from ordered actions.
    street=("","Flop","Turn","River")[spec["street"]]
    mode=spec["mode"]
    stat=(("Fold vs flop cbet" if street=="Flop" else "Fold vs "+street+" cbet")
          if mode=="vs" else "Missed Flop cbet" if mode=="missed" and street=="Flop"
          else street+" cbet")
    extra=(" AND cb.hits>0" if stat=="Missed Flop cbet" else
           " AND cb.opps>cb.hits" if mode=="missed" else "")
    return (q+" AND h.board IS NOT NULL AND h.board!='[]' AND h.actions IS NOT NULL"
            +" AND EXISTS (SELECT 1 FROM stats cb WHERE cb.hand_id=h.id AND cb.name='Hero' AND cb.stat=? AND cb.opps>0"+extra+")",
            [*args,stat])


def filter_scope(q,args,spec):
    if spec is None:return q,args
    rule=options(spec,True)
    q,args=prefilter(q,args,rule)
    return q+" AND mbr_cbet_match(?,"+FACTS+")=1",[*args,json.dumps(rule,sort_keys=True)]


def sample():
    return dict(hands=0,net_bb=0.,ev_bb=0.,missing_net=0,missing_ev=0,missing_numeric=0,missing_status=0)


def blank():
    return dict(sample(),opportunities=0,bets=0,responses=0,fold=0,call=0,raise_count=0,
                outcomes={k:sample() for k in ("bet","response","fold","call","raise")})


def contribute(row,net,ev,blind,status):
    row["hands"]+=1
    if net is None or not blind:row["missing_net"]+=1
    else:row["net_bb"]+=net/blind
    row["missing_numeric"]+=int(ev is None)
    row["missing_status"]+=int(missing_status(status))
    if not blind or uncovered(ev,status):row["missing_ev"]+=1
    else:row["ev_bb"]+=ev/blind


def finish(row):
    n=row["hands"]
    row["bb100"]=100*row["net_bb"]/n if n and not row["missing_net"] else None
    row["evbb100"]=100*row["ev_bb"]/n if n and not row["missing_ev"] else None
    if row["missing_net"] or not n:row["net_bb"]=None
    if row["missing_ev"] or not n:row["ev_bb"]=None


def report(c,q,args,spec):
    spec=options(spec)
    rows={key:blank() for key in ("total",*BANDS)}
    examined=unknown=0
    q,args=prefilter(q,args,spec)
    for *data,net,ev,blind,status in c.execute("SELECT "+FACTS+",h.net,h.ev,h.bb,h.ev_status"+q,args):
        examined+=1
        try:items=[r for r in facts(*data) if eligible(r,spec)]
        except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,StopIteration):
            unknown+=1
            continue
        touched=set()
        outcome_touched=set()
        for r in items:
            bands=("total",) if r["band"]=="total" else ("total",r["band"])
            for key in bands:
                row=rows[key]
                if r["kind"]=="opportunity":
                    row["opportunities"]+=1
                    row["bets"]+=int(r["action"]=="bet")
                    touched.add(key)
                    if r["action"]=="bet":outcome_touched.add((key,"bet"))
                else:
                    row["responses"]+=1
                    outcome_touched.update(((key,"response"),(key,r["action"])))
                    row["raise_count" if r["action"]=="raise" else r["action"]]+=1
                    if spec["mode"]!="hero":
                        touched.add(key)
        for key in touched:
            contribute(rows[key],net,ev,blind,status)
        for key,action in outcome_touched:
            contribute(rows[key]["outcomes"][action],net,ev,blind,status)
    for row in rows.values():
        row["raise"]=row.pop("raise_count")
        if spec["mode"]!="hero":row["opportunities"]=row["responses"]
        finish(row)
        for outcome in row["outcomes"].values():finish(outcome)
    return dict(rows=rows,examined=examined,unknown=unknown)

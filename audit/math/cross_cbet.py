"""Fresh event-order check of all changed Hero direct-CBet rows in an archived migration.
Independent of tracker code and Poker agent oracle. No names/identifiers are emitted.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3

METRICS={"Fold vs flop cbet":1,"Fold vs Turn cbet":2,"Fold vs River cbet":3}


def expected(raw):
    by_street=[[] for _ in range(4)]
    index=-1
    for line in raw.splitlines():
        if line.startswith("*** SUMMARY"):break
        if line.startswith(("*** HOLE","*** FLOP","*** TURN","*** RIVER")):
            index+=1; continue
        if not 0<=index<=3:continue
        a=re.fullmatch(r"(.+): (bets|raises|calls|folds|checks)(?: .*)?",line)
        if a:by_street[index].append((a[1],a[2]))
    previous=next((actor for actor,action in reversed(by_street[0]) if action=="raises"),None)
    result={}
    for stat,j in METRICS.items():
        events=by_street[j]
        first=next((i for i,(_,a) in enumerate(events) if a in ("bets","raises")),None)
        if first is None or events[first]!=(previous,"bets"):
            previous=None;continue
        live=True
        for actor,action in events[first+1:]:
            if actor=="Hero" and previous!="Hero" and live and action in ("raises","calls","folds"):
                result[stat]=(int(action=="folds"),1)
            if action=="raises":live=False
        last=next(actor for actor,a in reversed(events) if a in ("raises","bets"))
        if last!=previous:previous=None
    return result


def compare(old,new):
    c=sqlite3.connect(old.resolve().as_uri()+"?mode=ro",uri=True)
    c.execute("ATTACH ? AS patched",(new.resolve().as_uri()+"?mode=ro",))
    try:
        # Distinct key union covers additions, removals AND changed rows.
        difference="""WITH old AS (SELECT hand_id,stat,hits,opps FROM main.stats WHERE name='Hero' AND stat IN (?,?,?)),
          new AS (SELECT hand_id,stat,hits,opps FROM patched.stats WHERE name='Hero' AND stat IN (?,?,?)),
          low AS (SELECT * FROM old EXCEPT SELECT * FROM new),
          high AS (SELECT * FROM new EXCEPT SELECT * FROM old),
          keys AS (SELECT hand_id,stat FROM low UNION SELECT hand_id,stat FROM high)
          SELECT hands.raw,stage,k.stat,o.hits,o.opps,n.hits,n.opps
          FROM keys k JOIN main.hands hands ON hands.id=k.hand_id
          LEFT JOIN old o ON k.hand_id=o.hand_id AND k.stat=o.stat
          LEFT JOIN new n ON k.hand_id=n.hand_id AND k.stat=n.stat"""
        out=Counter()
        for raw,stage,stat,oh,oo,nh,no in c.execute(difference,tuple(METRICS)*2):
            target=expected(raw).get(stat,(None,None))
            if (nh,no)!=target or (oh,oo)==target:
                raise AssertionError("Raw street sequence did not confirm baseline vs migrated row")
            out[f"{stage}/{stat}/hands"]+=1
            out[f"{stage}/{stat}/extra_hits"]+=(oh or 0)-(nh or 0)
            out[f"{stage}/{stat}/extra_opps"]+=(oo or 0)-(no or 0)
        return out
    finally:c.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("baseline",type=Path);p.add_argument("migrated",type=Path)
    a=p.parse_args();print(json.dumps(compare(a.baseline,a.migrated),indent=2))


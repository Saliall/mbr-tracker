"""Independent, conservative IP/OOP reference on a defensible subset.

Only two still in a hand at the start of the street, no player all-in on any
street. In that case the postflop action order follows the clockwise seat after
the dealer; it cannot switch IP/OOP within the street. No tracker context,
position labels or legal-decision implementation are used for expected IDs.
"""
import argparse
import collections
import itertools
import json
from pathlib import Path
import sqlite3
import sys
from raw_sets import archives, original, VERBS


def run(z, database, focused=False):
    pred=collections.defaultdict(set)
    totals=collections.Counter()
    for hand in map(original,archives(z)):
        totals["source"]+=1
        if hand["allin"]:continue
        for st in (1,2,3):
            eligible=hand["eligible"][st]
            if "Hero" not in eligible or len(eligible)!=2: continue
            totals["eligible_two_live_streets"]+=1
            by_seat=sorted(eligible,key=lambda a:(hand["seats"][a][0]-hand["btn"]-1)%9)
            # Seat identifiers can be sparse (e.g. a dead button); 9 is
            # wider than any explicit seat and preserves clockwise order.
            rel="ip" if by_seat[-1]=="Hero" else "oop"
            for name,v in hand["verbs"][st]:
                if name=="Hero":pred[st,v,rel].add(hand["id"])
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from explorer import scope
    from line_filters import register
    c=sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True)
    register(c)
    disagreements=[]
    for st,v,relative in itertools.product((1,2,3),VERBS,("ip","oop")):
        if focused and (st!=1 or v!="bets"):continue
        f=dict(tree={"v":1,"kind":"and","items":[{"kind":"participants","street":st,"min":2,"max":2},
              {"kind":"not","items":[{"kind":"allin"}]}]},post_action=v,relative=relative,
              post_street=["","flop","turn","river"][st])
        got=set()
        for stage in ("rush","final"):
            q,b=scope({"research":f,"stage":stage})
            got.update(i for i, in c.execute("SELECT h.id"+q,b))
        exp=pred[st,v,relative]
        if got!=exp:disagreements.append((st,v,relative,len(got-exp),len(exp-got)))
        totals["set_cases"]+=1
    print(json.dumps({**totals,"disagreements":disagreements}))
    c.close()
    return not disagreements


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("zip");p.add_argument("db");p.add_argument("--focused",action="store_true")
    a=p.parse_args();sys.exit(0 if run(a.zip,a.db,a.focused) else 1)

"""Private archive prevalence nuance, applying only a transport comparison against original IDs.
The DB supplies its own status, not proof of correct EV. No names or IDs are emitted.
"""
from collections import Counter
import argparse
from pathlib import Path
import re, sqlite3
from audit2.qa.blockers import hands


def run(z,db):
    c=sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro",uri=True)
    try: status=dict(c.execute("SELECT id,ev_status FROM hands"))
    finally: c.close()
    n=Counter();seen=set()
    for raw in hands(z):
        ident=raw.split("#",1)[1].split(":",1)[0]
        if ident in seen:continue
        seen.add(ident)
        lines=raw.partition("*** SUMMARY ***")[0].splitlines()
        folds={v[:-7] for v in lines if v.endswith(": folds")}
        if "Hero" in folds:continue
        at=[i for i,v in enumerate(lines) if any(v.startswith("Dealt to "+who+" [") or v.startswith(who+": shows [") for who in folds)]
        if not at:continue
        cls=status[ident]
        n["folded_known_status_"+str(cls)]+=1
        # An exposure after the river is necessarily after any lock requiring a random runout.
        river=next((i for i,v in enumerate(lines) if v.startswith("*** RIVER ***")),None)
        if cls in ("partial","adjusted") and (river is None or min(at)<river):
            n["potentially_known_before_last_random_board"]+=1
    assert seen==status.keys()
    return dict(unique_ids=len(seen),potentially_known_before_last_random_board=n.pop("potentially_known_before_last_random_board",0),**n)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");p.add_argument("db");a=p.parse_args();print(run(a.archive,a.db))

"""Per-Hero, per-key, per-hand equality, plus exact set membership by observations."""
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import sys
from scan import raws, scan

KEYS=("Push","3bet","4bet","Squeeze","Fold vs 3bet","Call vs 3bet","Fold vs 4bet","Call vs 4bet")


def check(path,dbpath):
    totals=Counter()
    observed=Counter()
    marks=",".join("?" for _ in KEYS)
    with sqlite3.connect(Path(dbpath).resolve().as_uri()+'?mode=ro',uri=True) as db:
        for raw in raws(path):
            ident=re.match(r"Poker Hand #(BR\d+):",raw)[1]
            exp={}
            scan(raw,exp)
            got={k:[a,b] for k,a,b in db.execute(f"SELECT stat,hits,opps FROM stats WHERE hand_id=? AND name='Hero' AND stat IN ({marks})",(ident,*KEYS))}
            stage=db.execute("SELECT stage FROM hands WHERE id=?",(ident,)).fetchone()[0]
            if stage not in ("rush","final"):
                totals["unknown"]+=1
                continue
            totals["hands_"+stage]+=1
            for k in KEYS:
                if got.get(k)!=exp.get(k):totals["mismatch_"+k]+=1
                if k in exp:
                    observed[(stage,k,"hits")]+=exp[k][0]
                    observed[(stage,k,"opps")]+=exp[k][1]
    return {"check":dict(totals),"totals":{"/".join(k):v for k,v in sorted(observed.items())}}


if __name__=="__main__":
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True,indent=2))

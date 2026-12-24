"""Recalculate the three repaired rates for every seat in the migration superset."""
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import sys
from audit.poker.oracle import evaluate

def check(path):
    counts=Counter()
    defs=("Fold vs flop cbet","Fold vs Turn cbet","Fold vs River cbet")
    db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
    for ident,raw in db.execute("SELECT id,raw FROM hands WHERE stage IN ('rush','final') AND instr(raw,'*** FLOP ***')>0 AND substr(raw,instr(raw,'*** FLOP ***')) LIKE '%: raises %: raises %'"):
        counts['candidate_hands']+=1
        names=re.findall(r'(?m)^Seat \d+: (.*) \([\d,]+ in chips\)$', raw.split('*** HOLE CARDS ***')[0])
        for n in names:
            ref=evaluate(raw,n)
            have={k:(h,o) for k,h,o in db.execute("SELECT stat,hits,opps FROM stats WHERE hand_id=? AND name=? AND stat IN (?,?,?)",(ident,n,*defs))}
            counts['seats']+=1
            counts['rates_checked']+=3
            if have!={k:ref[k] for k in defs if k in ref}:counts['seats_with_mismatch']+=1
    db.close();return dict(counts)

if __name__=="__main__":print(json.dumps(check(sys.argv[1]),indent=2))

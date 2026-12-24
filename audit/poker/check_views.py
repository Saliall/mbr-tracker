"""Small-control exhaustive stat report -> 169-cell detail -> exact paginated hand IDs.
Calculations consume original text only. Stored stage is an input to slicing (separately
audited); public output is counts, not private IDs. Not a screenshot/ergonomics test.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from audit.poker.oracle import evaluate
from explorer import explore
from night_stats import detail
from line_filters import register
from stack_analytics import register as stack_register


def holding(raw):
    text=raw.split("*** SUMMARY ***",1)[0]
    m=re.search(r"^Dealt to Hero\s+\[\s*([2-9TJQKA][cdhs])\s+([2-9TJQKA][cdhs])\s*\]",text,re.M)
    if not m:return None
    rank="23456789TJQKA"
    hi,lo=sorted(m.groups(),key=lambda c:rank.index(c[0]),reverse=True)
    return hi[0]+lo[0]+("" if hi[0]==lo[0] else "s" if hi[1]==lo[1] else "o")


def check(path):
    counts=Counter();fail=Counter();hs=defaultdict(list); keys=set()
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row;register(db);stack_register(db)
        for ident,stage,raw in db.execute("SELECT id,stage,raw FROM hands WHERE stage IN ('rush','final')"):
            expected=evaluate(raw);hole=holding(raw);keys.update(expected)
            for k,(h,o) in expected.items(): hs[stage,k].append((ident,h,o,hole))
        for st in ("rush","final"):
            profile=explore(db,dict(stage=st,profile_only=True))["stats"]
            for k in sorted(keys):
                rows=hs[st,k]; H=sum(r[1] for r in rows);O=sum(r[2] for r in rows)
                src=defaultdict(lambda:[0,0,0])
                for i,h,o,v in rows:
                    if v:
                        a=src[v]; a[0]+=h;a[1]+=o;a[2]+=1
                got=detail(db,dict(stage=st,stat=k))
                if list(profile.get(k,[0,0]))!=[H,O] or [got['seen'],got['hits'],got['opportunities']]!=[len(rows),H,O]:
                    fail["profile_or_total"]+=1
                if {v:[p["hits"],p["opportunities"],p["hands"]] for v,p in got['classes'].items()}!=dict(src):
                    fail["matrix_classes"]+=1
                counts["profile_keys"]+=1;counts["matrix_classes_checked"]+=169
                for mode in ('hits','missed','opportunities'):
                    ids={i for i,h,o,_ in rows if (h if mode=='hits' else o-h if mode=='missed' else o)>0}
                    got_ids=[]
                    while True:
                        page=explore(db,dict(stage=st,stat=k,stat_outcome=mode,page=True,offset=len(got_ids)))
                        counts["page_requests"]+=1
                        got_ids.extend(r["id"] for r in page["rows"])
                        if len(got_ids)>=page["count"] or not page["rows"]:break
                    if set(got_ids)!=ids or len(got_ids)!=len(ids) or page['count']!=len(ids):
                        fail["exact_sets"]+=1
                    counts["id_sets"]+=1
    return dict(observed_stat_ids=len(keys),checks=dict(counts),mismatches=dict(fail))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('database');a=p.parse_args()
    r=check(a.database);print(json.dumps(r,indent=2));raise SystemExit(bool(r['mismatches']))

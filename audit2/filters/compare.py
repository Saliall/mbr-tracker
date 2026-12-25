"""Private archive differential. Emits counts only; never prints histories, identifiers or names.
Usage: python -m audit2.filters.compare ARCHIVE.zip BASELINE.sqlite3 [--full]
"""
import argparse
import itertools
import json
import sqlite3
from collections import Counter
from pathlib import Path

from audit2.filters.raw_oracle import EVENTS, hands, parse
from explorer import scope
from line_filters import register as register_lines
from stack_analytics import register as register_stacks


def compare(archive, db, full=False):
    facts={}
    for raw in hands(archive):
        f=parse(raw)
        assert f.key not in facts
        facts[f.key]=f
    c=sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    register_lines(c)
    register_stacks(c)
    # Stage classification itself is separately owned by integrity: use the union
    # of the two product stages, assert that the universe equals the complete raw file.
    results={}
    hinted=Counter(f.stage_hint or "inference_needed" for f in facts.values())
    wrong_stage=0
    def query(req):
        nonlocal wrong_stage
        ids=set()
        for stage in ("rush","final"):
            q,a=scope(dict(req,stage=stage))
            part={row[0] for row in c.execute("SELECT h.id"+q,a)}
            wrong_stage+=sum(facts[k].stage_hint not in ("",stage) for k in part if k in facts)
            ids.update(part)
        return ids
    def record(label,expected,actual):
        results[label]=dict(expected=len(expected),observed=len(actual),extra=len(actual-expected),missing=len(expected-actual))
    record("universe",set(facts),query({}))
    for key in EVENTS:
        true={k for k,f in facts.items() if key in f.event}
        actual=query(dict(research=dict(pre_event=key)))
        record(key,true,actual)
        if full:
            print(key,results[key],flush=True)
    # Dividing the source using facts which were not read from the database, then
    # intersecting with each *independently* derived event. Deliberately include
    # impossible choices and inclusive/exclusive boundaries, not only common spots.
    axes=[("level7",dict(level=7),lambda f:f.level==7),
          ("posted[80,200]",dict(bb_from=80,bb_to=200),lambda f:80<=f.bb<=200),
          ("depth[5,10)",dict(min_bb=5,max_bb=10),lambda f:5<=f.depth<10),
          ("buy1",dict(buyin="1"),lambda f:float(f.buy)==1),
          ("AQo+AA",{"holding":["AQo","AA"]},lambda f:f.holding in ("AQo","AA")),
          ("5seats",{"table_players":"5"},lambda f:f.seats==5),
          ("Fcall",{"post_street":"flop","post_action":"calls"},lambda f:(1,"calls") in f.actions)]
    # For small corpus, every unordered pair of axes crosses each pre-event.
    # Big corpus uses per-event rotated triples; includes both broad and tight selections.
    for i,ev in enumerate(EVENTS):
        groups=(tuple((i+j)%len(axes) for j in (0,1,3)),) if full else itertools.combinations(range(len(axes)),2)
        for group in groups:
            req={"research":{"pre_event":ev}}
            preds=[]
            for j in group:
                name,opts,pred=axes[j]
                if j<4: req.update(opts)
                else: req["research"].update(opts)
                preds.append(pred)
            expected={k for k,f in facts.items() if ev in f.event and all(p(f) for p in preds)}
            record(ev+":"+str(group),expected,query(req))
    print(json.dumps({"hands":len(facts),"checks":len(results),"source_stages":hinted,"wrong_stage":wrong_stage,"basic":{k:results[k] for k in EVENTS},
                      "errors":{k:v for k,v in results.items() if v["extra"] or v["missing"]}},sort_keys=True))
    c.close()
    assert not wrong_stage
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive")
    p.add_argument("db")
    p.add_argument("--full",action="store_true")
    x=p.parse_args()
    res=compare(x.archive,x.db,x.full)
    raise SystemExit(any(v["extra"] or v["missing"] for v in res.values()))

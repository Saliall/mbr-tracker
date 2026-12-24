"""Private archive vs BASELINE REF before/after. Reproduces F-02 case count without printing raw IDs.
Run: python audit/filters/forced_before_after.py path/to/private.sqlite3
Requires git checkout containing the trusted, fixed baseline commit below.
"""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from raw_sets import original

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
import line_filters
from explorer import scope


def run(database):
    baseline="c8a84b72e12cf5b5ae8e3be547e4583052aeff12"
    namespace={"__name__":"audit_baseline_filter"}
    blob=subprocess.check_output(["git","show",baseline+":line_filters.py"],cwd=root)
    exec(compile(blob,"<trusted baseline line filter>","exec"),namespace)
    conns=[sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True) for _ in range(2)]
    for c,fn in zip(conns,(namespace["register"],line_filters.register)):fn(c)
    rules=[{"kind":"limped"},{"kind":"acted","street":0},{"kind":"role","role":"limp"},{"kind":"heroRole","role":"limp"}]
    results={r["kind"]:{"checked":0,"before":0,"after":0,"different":0} for r in rules}
    try:
        for i,stage,raw in conns[0].execute("""SELECT id,stage,raw FROM hands WHERE instr(raw,'Uncalled bet')>0
                AND (SELECT count(*) FROM players WHERE hand_id=hands.id)=2"""):
            if stage not in ("rush","final") or not original(raw)["returned_ante"]: continue
            for r in rules:
                q,b=scope({"stage":stage,"research":{"tree":{"v":1,**r}}})
                a,z=[c.execute("select count(*)"+q+" AND h.id=?",[*b,i]).fetchone()[0] for c in conns]
                item=results[r["kind"]];item["checked"]+=1;item["before"]+=a;item["after"]+=z;item["different"]+=a!=z
    finally:
        for c in conns:c.close()
    print(json.dumps(results,sort_keys=True))


if __name__=="__main__":
    run(sys.argv[1])

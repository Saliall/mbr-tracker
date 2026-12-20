"""Paired alpha.16/17 comparison, same physical database per size."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import time
from store import connect
from explorer import explore
from night_stats import detail
from archive_cache import ArchiveCache

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def run(db,candidate):
    out={"db_bytes":db.stat().st_size,"queries":{}}
    with closing(connect(db,migrate=False)) as c:
        out["hands"]=c.execute("select count(*) from hands").fetchone()[0]
        out["stages"]=dict(c.execute("select stage,count(*) from hands group by stage"))
        queries=[]
        for stage in ("rush","final"):
            f=dict(stage=stage)
            queries.extend([(stage+"_profile",dict(f,profile_only=True)),(stage+"_cbet_popup",dict(f,popup_stats=["Flop cbet","Turn cbet","River cbet","Missed Flop cbet"],popup_group="position")),(stage+"_vs_popup",dict(f,popup_stats=["Fold vs flop cbet","Fold vs Turn cbet","Fold vs River cbet"],popup_group="depth")),(stage+"_filtered_profile",dict(f,profile_only=True,research=dict(holding=["AA","AKs"])))])
            if candidate:
                for mode in ("hero","vs","missed"):
                    queries.append((stage+"_"+mode+"_sizing",dict(f,cbet_analysis=dict(mode=mode,street=1))))
                queries.extend([(stage+"_sizing_filtered",dict(f,cbet_analysis=dict(mode="hero",street=1,players="multi",relative="ip"),popup_scope=dict(pot="single"))),(stage+"_drill",dict(f,cbet_filter=dict(mode="hero",street=1,reaction="bet"),page=True))])
        for name,f in queries:
            cache=ArchiveCache();times=[]
            for _ in range(2):
                start=time.perf_counter();v=cache.get(db,name,f,lambda:explore(c,f),lambda:False);times.append((time.perf_counter()-start)*1000)
            out["queries"][name]=dict(cold_ms=times[0],warm_ms=times[1],sha256=fingerprint(v),n=v.get("n",v.get("count",v.get("rows",{}).get("total",{}).get("hands") if isinstance(v.get("rows"),dict) else None)),bytes=len(json.dumps(v)))
            cache.close()
        for stage in ("rush","final"):
            f=dict(stage=stage,stat="Flop cbet")
            start=time.perf_counter();v=detail(c,f)
            out["queries"][stage+"_matrix"]=dict(cold_ms=(time.perf_counter()-start)*1000,sha256=fingerprint(v))
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--db",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--candidate",action="store_true");a=p.parse_args()
    o=run(a.db,a.candidate);a.out.write_text(json.dumps(o,indent=2));print(o["hands"],[(k,round(v["cold_ms"],1),round(v.get("warm_ms",0),2)) for k,v in o["queries"].items()],flush=True)

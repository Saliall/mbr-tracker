"""Compare exact same-scope alpha.3 and alpha.4 responses and report backend timing."""
import argparse
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import platform
import sqlite3
from statistics import median,quantiles
from time import perf_counter
from explorer import explore
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("baseline_explorer",type=Path)
    parser.add_argument("--expected-count",type=int,required=True)
    args=parser.parse_args()
    p=args.archive
    marker=p.parent/"synthetic-benchmark-profile-v1.txt"
    if not marker.is_file() or marker.read_text().strip()!="mixed":
        parser.error("Use a labeled mixed archive from completion_scale")
    spec=importlib.util.spec_from_file_location('ux_alpha3_explorer',args.baseline_explorer)
    before=importlib.util.module_from_spec(spec); spec.loader.exec_module(before)
    scope={
        "final_graph":{"stage":"final","breakdown":True,"graph_only":True},
        "overview_breakdown":{"stage":"rush","breakdown":True},
        "positions":{"stage":"final"},
    }
    with closing(sqlite3.connect(p.resolve(strict=True).as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row
        c.execute("BEGIN")
        states=dict(c.execute("SELECT stage,count(*) FROM hands GROUP BY stage"))
        if sum(states.values())!=args.expected_count:
            parser.error("The archive is not the expected cut")
        print(json.dumps({"states":states,"bytes":p.stat().st_size,"sqlite":sqlite3.sqlite_version,
                          "platform":platform.platform(),"repetitions":4}),flush=True)
        for label,q in scope.items():
            durations=[[],[]]
            for i in range(4):
                answer={}
                for j in ([0,1] if i%2==0 else [1,0]):
                    method=before.explore if j==0 else explore
                    start=perf_counter(); answer[j]=method(c,q); durations[j].append(1000*(perf_counter()-start))
                assert answer[0]==answer[1],(label,i)
            def values(v):
                return dict(first_ms=round(v[0],3),median_ms=round(median(v[1:]),3),p95_ms=round(quantiles(v[1:],n=20,method="inclusive")[-1],3))
            print(json.dumps({label:dict(before=values(durations[0]),after=values(durations[1]),match=True)},ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()

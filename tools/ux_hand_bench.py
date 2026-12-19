"""Benchmark global hand list ordering on an explicitly synthetic archive."""
from contextlib import closing
import argparse
import importlib.util
import json
from pathlib import Path
import sqlite3

from explorer import explore
from tools.completion_bench import sample


def run(path, baseline, repeats):
    marker=path.parent/"synthetic-benchmark-profile-v1.txt"
    if not marker.is_file():
        raise ValueError("Use a labeled synthetic archive created by completion_scale")
    query={"stage":"final","page":True}
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row
        c.execute("BEGIN")
        print(json.dumps({"hands":c.execute("SELECT COUNT(*) FROM hands").fetchone()[0],
                          "profile":marker.read_text().strip(),"repeats":repeats}),flush=True)
        if baseline:
            loader=importlib.util.spec_from_file_location("explorer_alpha3",baseline)
            old=importlib.util.module_from_spec(loader)
            loader.loader.exec_module(old)
            print(json.dumps({"alpha3_date":sample(lambda:old.explore(c,query),repeats)}),flush=True)
        for field in ('played','net','ev','effective','position'):
            frame=request=dict(query,sort=field,chips=False)
            statements=[]
            c.set_trace_callback(statements.append)
            result=explore(c,frame)
            c.set_trace_callback(None)
            assert result['count']>100 and len({row['id'] for row in result['rows']})==100
            plan=[row[3] for sql in statements if "ORDER BY" in sql.upper()
                  for row in c.execute("EXPLAIN QUERY PLAN "+sql)]
            print(json.dumps({field:dict(sample(lambda:explore(c,request),repeats),plan=plan)},ensure_ascii=False),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--baseline-explorer",type=Path)
    parser.add_argument("--repeats",type=int,default=5)
    options=parser.parse_args()
    if options.repeats<3:
        parser.error("Use at least three repeats")
    run(options.archive,options.baseline_explorer,options.repeats)


if __name__=="__main__":
    main()

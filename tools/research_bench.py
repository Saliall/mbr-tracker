"""Read-only benchmark of alpha.7 table/profile/graph predicates."""
import argparse
import json
from pathlib import Path
import sqlite3
from statistics import median, quantiles
from time import perf_counter

from explorer import explore


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--baseline-only", action="store_true")
    args=parser.parse_args()
    if args.repeats<3:
        parser.error("Use three repeats or more")
    cases={
        "profile": dict(profile_only=True),
        "list": dict(page=True),
        "graph": dict(graph_only=True,breakdown=True),
        "holdings": dict(profile_only=True,research=dict(holding=['AA','AKs','AKo','KK','QQ'])),
        "event": dict(page=True,research=dict(holding=['AA','AKs','AKo','KK','QQ'],pre_event="threebet")),
        "street": dict(graph_only=True,breakdown=True,research=dict(post_street="flop",post_action="bets")),
    }
    tally={}
    with sqlite3.connect(args.database.resolve().as_uri()+"?mode=ro",uri=True) as db:
        db.row_factory=sqlite3.Row
        size=db.execute("SELECT COUNT(*) FROM hands").fetchone()[0]
        for stage in ("rush","final"):
            for name,query in cases.items():
                if args.baseline_only and "research" in query:
                    continue
                q=dict(query,stage=stage)
                cold=None
                warm=[]
                for idx in range(args.repeats+1):
                    start=perf_counter()
                    answer=explore(db,q)
                    seconds=perf_counter()-start
                    if idx:
                        warm.append(seconds)
                    else:
                        cold=seconds
                tally[stage+"_"+name]=dict(amount=answer.get("count",answer.get("n")),
                    first_ms=round(cold*1000,2),median_ms=round(median(warm)*1000,2),
                    p95_ms=round(quantiles(warm,n=20,method="inclusive")[-1]*1000,2))
    print(json.dumps(dict(hands=size,bytes=args.database.stat().st_size,repeats=args.repeats,series=tally),indent=2))


if __name__=="__main__":
    main()

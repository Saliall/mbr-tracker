"""Synthetic reads only. Compare two join plans on exactly the same imported database."""
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import decision_trends
from explorer import explore
import performance_indexes
from store import connect, import_paths
from tests.test_decision_trends import opening
from tools.bench_archive_reads import median_read


def measure(c):
    assert performance_indexes.ensure(c)
    scope = dict(stage="rush")
    def timed(label, request, runs=5):
        result, ms = median_read(lambda: explore(c, request),runs)
        print(label, ms, "ms", flush=True)
        return result

    base = timed("Overview breakdown",dict(scope,breakdown=True),3)
    assert base["n"] == 50000
    req = dict(scope, decision_windows=100)
    restrict = decision_trends.restrict
    def planner(*args):
        q, values = restrict(*args)
        return q.replace(" INDEXED BY hands_by_tournament", ""), values

    with patch.object(decision_trends,"restrict",planner):
        previous = timed("Unhinted 100+100",req,3)
    current = timed("Current 100+100",req)
    assert current == previous
    for size in (25,500):
        timed(f"Current {size}+{size}",dict(scope,decision_windows=size))
    page = dict(scope,stat="RFI",page=True,study_group={"ids":current["groups"][1]["ids"]})
    assert timed("Recent page",page)["count"] == 1000
    timed("Filtered AA 100+100",dict(req,research={"holding":["AA"]}))


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as work, closing(connect(Path(work)/"study.db")) as c:
        print(sys.version.split()[0],sqlite3.sqlite_version,flush=True)
        p = Path(work)/"synthetic.txt"
        with p.open("w",encoding="utf-8") as out:
            for i in range(50000):
                stamp = (datetime(2026,1,1) + timedelta(seconds=i)).strftime("%Y/%m/%d %H:%M:%S")
                print(opening(i+1, 1+i//10, stamp, i%3==0, i%5<2),file=out)
        assert import_paths(c,[p],batch_size=128)[0] == {"rush":50000}
        measure(c)

"""Synthetic worker/SQLite soak (not a full-app memory-leak verdict)."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
from threading import Event
from time import perf_counter

from desktop import cancellable_query
from task_lane import Lane, Rejected


def resources():
    p = Path("/proc/self")
    status = (p / "status").read_text().splitlines() if p.exists() else []
    return {**{k: next((line.split(":", 1)[1].strip() for line in status if line.startswith(k + ":")), None)
               for k in ("VmRSS", "Threads")}, "fd": len(list((p/"fd").iterdir())) if p.exists() else None}


def soak(operations):
    samples, errors, observations = [], [], []
    complete, refused, max_depth = 0, 0, 0
    before = resources()
    with tempfile.TemporaryDirectory(prefix="mbr-worker-soak-") as temp:
        path = Path(temp)/"synthetic.sqlite"
        with closing(sqlite3.connect(path)) as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("CREATE TABLE sample (n INTEGER PRIMARY KEY)")
            with c:
                c.executemany("INSERT INTO sample VALUES (?)", ((i,) for i in range(1000)))
        lane = Lane(12)
        baseline = resources()
        started = perf_counter()
        try:
            for start in range(0, operations, 14):
                gate = Event()
                pending = []

                def query(cancelled):
                    if not gate.wait(5):
                        raise RuntimeError("Harness gate timeout")
                    with closing(sqlite3.connect(path)) as c:
                        cancellable_query(c, cancelled)
                        return c.execute("SELECT sum(n) FROM sample WHERE n < 700").fetchone()[0]

                for serial in range(start, min(start+14, operations)):
                    finished = Event()

                    def done(value, error, queued, elapsed, event=finished):
                        nonlocal complete
                        if error is None and value == 244650:
                            samples.append((queued, elapsed))
                        elif error is None or not error.startswith("Cancelled"):
                            errors.append(error or "wrong query result")
                        complete += 1
                        event.set()

                    try:
                        lane.submit(serial, query, done)
                        pending.append(finished)
                    except Rejected:
                        refused += 1
                m = lane.metrics()
                max_depth = max(max_depth, m["queued"] + m["running"])
                lane.cancel(key=start+1)
                gate.set()
                if not all(event.wait(5) for event in pending):
                    raise RuntimeError("A request never completed")
                if start % 1400 == 0:
                    observations.append(resources())
        finally:
            lane.close()
        if errors or complete+refused != operations:
            raise RuntimeError(f"Unexpected worker outcome: {errors}")
        timings = {}
        for label, series in zip(("queue_ms", "sql_ms"), zip(*samples)):
            data = sorted(t * 1000 for t in series)
            timings[label] = dict(p50=round(data[len(data)//2], 3), p95=round(data[int(.95*(len(data)-1))], 3))
        return dict(operations=operations, completed=complete, success=len(samples), cancelled=complete-len(samples),
                    rejected=refused, max_depth=max_depth, total_seconds=round(perf_counter()-started, 3),
                    **timings, before=before, warm_start=baseline, observations=observations, after=resources())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--operations", type=int, default=1000)
    args = cli.parse_args()
    if not 1 <= args.operations <= 100000:
        cli.error("--operations must be in [1,100000]")
    print(json.dumps(soak(args.operations)))

"""One-time audit: copy a real DB read-only and test repair there. Do not publish the DB."""
import argparse
from contextlib import closing
from pathlib import Path
import json
import sqlite3

from audit_cbet_repair import repair
from audit.poker.oracle import scan


def check(source,private_copy):
    source, dest = Path(source).resolve(), Path(private_copy).resolve()
    # User must supply a new path; no accidental mutation of baseline/user DB.
    with dest.open('xb'):
        pass
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as src, closing(sqlite3.connect(dest.as_uri()+"?mode=rw",uri=True)) as db:
        src.backup(db)
        with db:
            db.execute("BEGIN")
            first=repair(db)
        with db:
            db.execute("BEGIN")
            repeated=repair(db)
        db.execute("ATTACH DATABASE ? AS orig",(source.as_uri()+'?mode=ro',))
        totals={}
        for t in ('hands','players','stats','final_context','pokercraft_finishes'):
            x = db.execute(f"SELECT count(*) FROM (SELECT * FROM orig.{t} EXCEPT SELECT * FROM main.{t})").fetchone()[0]
            y = db.execute(f"SELECT count(*) FROM (SELECT * FROM main.{t} EXCEPT SELECT * FROM orig.{t})").fetchone()[0]
            totals[t]=[x,y]
        integrity=db.execute("PRAGMA integrity_check").fetchone()[0]
    return dict(first=first,repeated=repeated,changed_rows_before_after=totals,integrity=integrity,independent_final=scan(dest))


if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("source");a.add_argument("private_copy")
    v=a.parse_args();print(json.dumps(check(v.source,v.private_copy),indent=2))

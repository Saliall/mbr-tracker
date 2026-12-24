"""Read-only, privacy-safe diagnostic for legacy hand dates and seat capacity.
Does not rely on product parser; a nonzero result needs source review/reimport.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3

if __name__=="__main__":
    cmd=argparse.ArgumentParser(description=__doc__);cmd.add_argument('database',type=Path);a=cmd.parse_args()
    checked=invalid_dates=invalid_seats=0
    with sqlite3.connect(a.database.resolve().as_uri()+'?mode=ro',uri=True) as db:
        for raw, in db.execute('SELECT raw FROM hands'):
            checked+=1
            header,table,rest=raw.split('\n',2)
            try:datetime.strptime(header.strip().rsplit(" - ",1)[1],"%Y/%m/%d %H:%M:%S")
            except (ValueError,IndexError):invalid_dates+=1
            match=re.search(r"(\d+)-max Seat #(\d+) is the button\s*$",table)
            seats=[int(i) for i in re.findall(r"^Seat (\d+): .* in chips\)\s*$",rest.split("*** HOLE CARDS ***",1)[0],re.M)]
            if not match or not seats or not all(1<=n<=int(match[1]) for n in [*seats,int(match[2])]):
                invalid_seats+=1
    print(json.dumps(dict(checked=checked,invalid_dates=invalid_dates,invalid_seat_or_button=invalid_seats)))
    raise SystemExit(bool(invalid_dates or invalid_seats))

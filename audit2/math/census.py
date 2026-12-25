"""One-way copy of only candidate ledger rows for before/after migration; no IDs emitted."""
import sqlite3
import sys
import time
from pathlib import Path
from ev import repair_dead_cap_awards

def check(path):
    c=sqlite3.connect(':memory:',uri=True)
    c.execute("ATTACH ? AS old",(Path(path).resolve().as_uri()+'?mode=ro',))
    c.executescript("""
      CREATE TABLE hands AS SELECT h.id,h.raw,h.net,h.ev,h.ev_status FROM old.hands h WHERE
      h.ev_status IN ('partial','adjusted') AND (SELECT count(*) FROM old.players p WHERE p.hand_id=h.id AND NOT p.folded)>=3 AND
      (SELECT min(paid)<max(paid) FROM old.players p WHERE p.hand_id=h.id AND NOT p.folded);
      CREATE UNIQUE INDEX hi ON hands(id);
      CREATE TABLE players AS SELECT p.hand_id,p.paid,p.folded FROM hands h INNER JOIN old.players p ON p.hand_id=h.id;
      CREATE INDEX ph ON players(hand_id);
      CREATE TABLE ev_diagnostics(hand_id TEXT PRIMARY KEY,reason TEXT);
      INSERT INTO ev_diagnostics SELECT d.* FROM old.ev_diagnostics d INNER JOIN hands ON id=d.hand_id;""")
    n=c.execute('SELECT count(*) FROM hands').fetchone()[0]
    t=time.monotonic()
    with c:first=repair_dead_cap_awards(c)
    with c:second=repair_dead_cap_awards(c)
    assert not second
    print(dict(candidates=n,changed=first,second=second,elapsed=round(time.monotonic()-t,3)))

if __name__=='__main__':check(sys.argv[1])

"""Generate a public synthetic *query/virtualization* stress DB (not an importer benchmark).
All 550,000 fictional hands have the same proven five-seat BB walk; each receives
a unique raw ID and digest. Groups of 30 hands receive distinct tournament IDs.
No personal inputs; never opens an existing database or rewrites user data."""
import argparse
import hashlib
from pathlib import Path
import tempfile
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import store
from tests.fixtures import walk

def build(root,size):
    loc=root/"MBRTracker"
    loc.mkdir(parents=True,exist_ok=False)
    db=loc/"tracker.sqlite3"
    with tempfile.TemporaryDirectory() as t, store.connect(db) as c:
        f=Path(t)/"walk.txt";f.write_text(walk(10000000))
        counts,errors=store.import_paths(c,[f]);assert counts=={"rush":1} and not errors
        c.create_function("fixture_digest",1,lambda text:hashlib.sha256(text.encode()).hexdigest())
        for table in ["hands","players","stats"]:
            c.execute(f"CREATE TEMP TABLE seed_{table} AS SELECT * FROM {table}")
        c.execute("CREATE TEMP TABLE cases(id TEXT PRIMARY KEY,tid TEXT NOT NULL,raw TEXT NOT NULL)")
        for start in range(1,size,1000):
            with c:
                c.execute("DELETE FROM cases")
                c.execute("""WITH RECURSIVE seq(i) AS (SELECT ? UNION ALL SELECT i+1 FROM seq WHERE i+1<?),
                ids(id,tid) AS (SELECT 'BR'||(10000000+i),CAST(1+CAST(i/30 AS INTEGER) AS TEXT) FROM seq)
                INSERT INTO cases SELECT ids.id,tid,replace(replace(h.raw,'#BR10000000:','#'||ids.id||':'),
                'Tournament #1,','Tournament #'||tid||',') FROM ids CROSS JOIN seed_hands h""",(start,min(size,start+1000)))
                for table in ["hands","players","stats"]:
                    cols=[r[1] for r in c.execute("PRAGMA table_info("+table+")")]
                    substitute={"id":"n.id","hand_id":"n.id","tournament":"n.tid","digest":"fixture_digest(n.raw)","raw":"n.raw"}
                    expr=",".join(substitute.get(k,"s."+k) for k in cols)
                    c.execute(f"INSERT INTO {table} SELECT {expr} FROM cases n CROSS JOIN seed_{table} s")
        assert c.execute("SELECT COUNT(*) FROM hands").fetchone()[0]==size
        print("Fictional scale database:",size, "hands;",c.execute("SELECT count(*) FROM stats").fetchone()[0],"stat rows", flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--new-profile",required=True,type=Path);p.add_argument("--size",type=int,default=550000)
    a=p.parse_args()
    if not 521740<=a.size<=1000000:p.error("Choose 521740 to 1000000 to exercise the scaled track")
    build(a.new_profile,a.size)

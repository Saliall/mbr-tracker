"""Real desktop backend soak on disposable archives; Qt rendering excluded."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter
from statistics import median, quantiles

from desktop import run
from database_manager import session
from tests.fixtures import walk
from tests.test_night_analyzer import river
from tools.hardening_soak import resources


def check(ok, text):
    if not ok:
        raise RuntimeError(text)


def run_soak(root, rounds):
    a=root/"base.txt"
    a.write_text(walk(1)+"\n"+river(),encoding="utf-8")
    b=root/"alternate.txt"
    b.write_text(walk(1).replace("As Ad","Kh Kd"),encoding="utf-8")
    times={}
    snapshots=[]

    def request(kind, payload, **kw):
        t=perf_counter()
        try:
            return run(kind,payload,**kw)
        finally:
            times.setdefault(kind,[]).append((perf_counter()-t)*1000)

    def db(action, **kw):
        return request("database",dict(kw,action=action))

    def verify_key(key, cards):
        db("switch",key=key)
        replay=request("replay","BR1")
        check(len(replay["seats"])==5 and any(" ".join(f["hero_cards"])==cards for f in replay["frames"]), "Missing replay seats")
        raw=request("explore",{"raw":"BR1"})
        check(f"Dealt to Hero [{cards}]" in raw,"Cross-archive replay/identity mismatch")
        with session() as manager, closing(manager.connect(migrate=False)) as c:
            check(c.execute("PRAGMA integrity_check").fetchone()[0]=="ok","Integrity failure")
            check(c.execute("PRAGMA foreign_key_check").fetchone() is None,"Foreign key failure")

    check(request("import",[a])==({"rush":1,"final":1},[]),"Initial import")
    alt=db("create",name="Alternate soak archive")
    db("switch",key=alt)
    check(request("import",[b])==({"rush":1},[]),"Alternate import")
    before=resources()
    for i in range(rounds):
        verify_key(1,"As Ad")
        for stage in ("rush","final"):
            result=request("explore",dict(stage=stage,breakdown=True,buyin="" if i%2 else "1"))
            check(result["n"] in (0,1),"Filter leaked data")
        request("night_stat_detail",{"stage":"final","stat":"WTSD"})
        request("night_activity",{"stage":"final"})
        final=request("night_context",{"hand":"BR9"})
        p=dict(hand="BR9",database_id=final["database_id"],index=3,
               ranges=["KsKd,9h9d" if i%2 else "9h9d"],samples=1000,seed=787)
        check(request("night_equity",p)["equity"] in (0.,.5),"Unexpected exact equity")
        review=request("night_review",{})
        check(review["scanned"]==1 and review["scored"]==0,"Unexpected review coverage")
        if i%10==0:
            try:
                request("night_review",{},cancelled=lambda:True)
            except (ValueError, RuntimeError) as exc:
                check(str(exc)=="Cancelled","Wrong cancellation response")
            else:
                raise RuntimeError("Review was not cancelled")
            check(request("import",[a])==({"duplicates":2},[]),"Duplicates changed state")
            target=root/f"snapshot-{i}.sqlite3"
            db("backup",key=1,path=str(target))
            restored=db("restore",name="Snapshot soak restore",path=str(target))
            verify_key(restored,"As Ad")
            db("switch",key=1)
            db("remove",key=restored,name="Snapshot soak restore")
            target.unlink()
            snapshots.append(resources())
        verify_key(alt,"Kh Kd")
        try:
            request("night_equity",p)
        except (ValueError, RuntimeError) as exc:
            check("Active archive changed" in str(exc),"Wrong stale-archive rejection")
        else:
            raise RuntimeError("Decision state crossed active archives")
    db("switch",key=1)
    check(request("status",None)["totals"]=={"rush":1,"final":1},"Final archive counts changed")
    return dict(rounds=rounds, operations=sum(map(len,times.values())),resource_start=before,
                resource_end=resources(),resource_observations=snapshots,latency={
                kind:dict(p50_ms=round(median(t),3),p95_ms=round(quantiles(t,n=20,method="inclusive")[-1],3) if len(t)>1 else round(t[0],3))
                for kind,t in times.items()})


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rounds",type=int,default=50)
    args=cli.parse_args()
    if not 1<=args.rounds<=1000:
        cli.error("--rounds must be between 1 and 1000")
    with tempfile.TemporaryDirectory(prefix="mbr-archive-soak-") as directory:
        os.environ["LOCALAPPDATA"]=directory
        print(json.dumps(run_soak(Path(directory),args.rounds)))


if __name__=="__main__":
    main()

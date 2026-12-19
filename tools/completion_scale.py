"""Generate/resume an explicitly labeled synthetic archive for scale benchmarks."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import shutil
from time import perf_counter

import store
from tools.representative import PROFILES,synthetic

MARKER="synthetic-benchmark-profile-v1.txt"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workdir",type=Path,required=True)
    p.add_argument("--size",type=int,required=True)
    p.add_argument("--profile",choices=PROFILES,default="mixed")
    p.add_argument("--reserve-mib",type=int,default=700)
    a=p.parse_args()
    if a.size<1 or a.reserve_mib<200:
        p.error("Use a positive size and at least 200 MiB disk reserve")
    a.workdir.mkdir(parents=True,exist_ok=True)
    marker=a.workdir/MARKER
    if marker.is_file():
        if marker.read_text(encoding="utf-8").strip()!=a.profile:
            p.error("Existing synthetic archive has different profile")
    elif any(a.workdir.iterdir()):
        p.error("Use a new empty directory or an existing labeled synthetic fixture")
    else:
        marker.write_text(a.profile+"\n",encoding="utf-8")
    folder=a.workdir
    with (folder/"generator.lock").open("x",encoding="utf-8"):
        try:
            grow(folder,a.profile,a.size,a.reserve_mib)
        finally:
            (folder/"generator.lock").unlink()


def grow(folder, profile, target, reserve):
    db=folder/"scale.sqlite3"
    raw=folder/"chunk.txt"
    begin=perf_counter()
    with closing(store.connect(db)) as c:
        existing=c.execute("SELECT COUNT(*) FROM hands").fetchone()[0]
        if existing>target:
            raise RuntimeError("The synthetic archive already exceeds the requested size")
        max_id=c.execute("SELECT max(CAST(substr(id,3) AS INTEGER)) FROM hands").fetchone()[0]
        if existing and max_id!=existing:
            raise RuntimeError("Synthetic sequence is inconsistent; do not extend it")
        for i in range(existing+1,target+1,2000):
            if shutil.disk_usage(folder).free<reserve*1024*1024:
                print(json.dumps(dict(stopped="disk reserve",next_id=i)),flush=True)
                break
            end=min(i+2000,target+1)
            raw.write_text("\n".join(synthetic(j,profile) for j in range(i,end)),encoding="utf-8")
            counts,errors=store.import_paths(c,[raw])
            if errors or sum(counts.values())!=end-i or counts.get("duplicates"):
                raise RuntimeError("Synthetic fixture did not import the complete expected batch")
            if (end-1)%50000==0:
                print(json.dumps(dict(hands=end-1,elapsed_s=round(perf_counter()-begin,3))),flush=True)
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        print(json.dumps(dict(hands=c.execute("SELECT COUNT(*) FROM hands").fetchone()[0],
                from_hands=existing,elapsed_s=round(perf_counter()-begin,3),bytes=db.stat().st_size)),flush=True)


if __name__=="__main__":
    main()

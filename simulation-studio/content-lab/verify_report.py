#!/usr/bin/env python3
"""Independent file binding check. Does not issue a quality verdict."""
import argparse,json,sys
from pathlib import Path
from pipeline import file_sha,parse_document,canonical,sha,scene_list
def verify(d):
    r=json.loads((d/"report.json").read_text(encoding="utf-8"))
    if r.get("fatal"):raise ValueError("Run failed: "+r["fatal"])
    for filename,key in [("source.json","input_sha256"),("physics.json","physics_sha256"),("source.meta.json","meta_sha256"),("accepted.json","accepted_sha256"),("accepted-physics.json","accepted_physics_sha256")]:
        p=d/filename;expected=r.get(key)
        if expected is not None and (not p.is_file() or file_sha(p)!=expected):raise ValueError("Digest mismatch: "+filename)
        if filename=="accepted.json" and expected is None and p.exists():raise ValueError("Unexpected output file")
    original=scene_list(parse_document((d/"source.json").read_bytes()))
    passed=[x for x in r["scenarios"] if x["status"]=="PASS"]
    for row in r["scenarios"]:
        for c in row.get("checks",[]):
            if c.get("id")=="diagnostic_frames" and c.get("status")=="PASS":
                for f in c["actual"]:
                    path=(d/f["file"]).resolve()
                    if d.resolve() not in path.parents or not path.is_file() or file_sha(path)!=f["sha256"]:raise ValueError("Frame digest mismatch")
    if passed:
        accepted=scene_list(parse_document((d/"accepted.json").read_bytes()))
        if len(accepted)!=len(passed):raise ValueError("Accepted count mismatch")
        for a,p in zip(accepted,passed):
            if sha(canonical(a))!=p["canonical_sha256"] or sha(canonical(original[p["index"]-1]))!=p["canonical_sha256"]:raise ValueError("Accepted scene altered")
        phys=json.loads((d/"accepted-physics.json").read_text())
        if [a["fingerprint"] for a in phys["scenarios"]]!=[p["fingerprint"] for p in passed]:raise ValueError("Fingerprint mismatch")
    elif r.get("accepted_sha256"):raise ValueError("Unexpected accepted package")
    return len(passed)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory",type=Path);a=p.parse_args()
    try:print("INTEGRITY_OK accepted="+str(verify(a.directory)))
    except Exception as e:print("INTEGRITY_FAIL",e,file=sys.stderr);sys.exit(1)

#!/usr/bin/env python3
"""KINETORY Content Lab 0.2.0. Offline, deterministic quality decisions; no model/API calls."""
import argparse, datetime, decimal, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path

LAB=Path(__file__).resolve().parent
ROOT=LAB.parent
VERSION="0.2.0"
MAX_BYTES=4_000_000
PROFILES={"destruction","escape","multiplication","versus","race","chain","optics","loop"}
ORDER={"PASS":0,"REVIEW":1,"FAIL":2}
class Pairs(dict):
    def __init__(self,pairs):
        super().__init__();self.duplicates=[]
        for k,v in pairs:
            if k in self:self.duplicates.append(k)
            self[k]=v
def sha(data):return hashlib.sha256(data).hexdigest()
def file_sha(p):return sha(p.read_bytes())
def parse_document(raw):
    s=raw.decode("utf-8-sig").strip()
    if s.startswith(chr(96)*3):
        lines=s.splitlines()
        if lines[0].strip().lower() not in (chr(96)*3,chr(96)*3+"json") or lines[-1].strip()!=chr(96)*3:
            raise ValueError("Invalid Markdown JSON fence")
        s="\n".join(lines[1:-1])
    def reject(s):raise ValueError("Non-finite JSON number: "+s)
    return json.loads(s,parse_float=decimal.Decimal,parse_constant=reject,object_pairs_hook=Pairs)
def has_duplicate(x):
    return bool(getattr(x,"duplicates",[])) or (any(has_duplicate(v) for v in x.values()) if isinstance(x,dict) else any(has_duplicate(v) for v in x) if isinstance(x,list) else False)
def canonical(x):
    """Preserve decimal lexemes as exact numeric values (including negative zero and 64-bit seed)."""
    if has_duplicate(x):raise ValueError("Duplicate JSON member")
    def enc(v):
        if isinstance(v,decimal.Decimal):
            if not v.is_finite():raise ValueError("Non-finite number")
            return str(v)
        if isinstance(v,dict):
            return "{"+",".join(json.dumps(k,ensure_ascii=False)+":"+enc(v[k]) for k in sorted(v))+"}"
        if isinstance(v,list):return "["+",".join(map(enc,v))+"]"
        return json.dumps(v,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    return (enc(x)+"\n").encode("utf-8")
def safe_json(x):
    if isinstance(x,decimal.Decimal):
        y=float(x);return y if math.isfinite(y) else str(x)
    if isinstance(x,float) and not math.isfinite(x):return None
    if isinstance(x,dict):return {k:safe_json(v) for k,v in x.items()}
    if isinstance(x,list):return [safe_json(v) for v in x]
    return x
def write_json(p,x):p.write_text(json.dumps(safe_json(x),ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def index_meta(meta,n):
    rows,errors={},{}
    if not isinstance(meta,dict) or meta.get("version")!=1 or not isinstance(meta.get("scenarios"),list) or getattr(meta,"duplicates",[]):
        return rows,{i:"Metadata sidecar missing or invalid (version 1, scenarios array)" for i in range(1,n+1)}
    ids={}
    for m in meta["scenarios"]:
        if not isinstance(m,dict):continue
        i=m.get("index")
        if type(i) is not int or not 1<=i<=n:continue
        if i in rows or i in errors:errors[i]="Duplicate metadata index";continue
        if has_duplicate(m) or not isinstance(m.get("id"),str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}",m["id"]) or m.get("profile") not in PROFILES or not isinstance(m.get("goal"),dict):
            errors[i]="Metadata requires unique id, valid profile, explicit goal";continue
        if m["id"] in ids:
            errors[i]="Duplicate scenario id";errors[ids[m["id"]]]="Duplicate scenario id";continue
        ids[m["id"]]=i;rows[i]=m
    for i in range(1,n+1):
        if i not in rows and i not in errors:errors[i]="Missing metadata"
    return rows,errors
def inferred(scene):
    if not isinstance(scene,dict):return None
    objs=scene.get("objects")
    if not isinstance(objs,list):return None
    objs=[o for o in objs if isinstance(o,dict)]
    kinds={o.get("kind") for o in objs}
    if any(isinstance(o.get("mechanics"),dict) and o["mechanics"].get("destructible") for o in objs):return "destruction"
    if "LASER" in kinds:return "optics"
    if "GENERATOR" in kinds:return "multiplication"
    if "RING" in kinds:return "escape"
    return None
def check(id,status,actual,threshold,detail):return {"id":id,"status":status,"actual":actual,"threshold":threshold,"detail":detail}
def combine(status,checks):
    s=status if status in ORDER else "REVIEW"
    for c in checks:
        t=c.get("status")
        if t not in ORDER:t="REVIEW"
        if ORDER[t]>ORDER[s]:s=t
    return s
def get_commit(declared):
    # The actual working checkout HEAD takes precedence; a declared commit is explicitly labelled.
    r=subprocess.run(["git","-C",str(ROOT),"rev-parse","--show-toplevel"],capture_output=True,text=True)
    actual=None
    if r.returncode==0:
        top=Path(r.stdout.strip()).resolve()
        if (top/"simulation-studio").resolve()==ROOT:
            actual=subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()
    if declared and not re.fullmatch(r"[0-9a-f]{40}",declared):raise ValueError("--commit must be a full lowercase Git SHA")
    if actual and declared and actual!=declared:raise ValueError("Declared commit does not match Git HEAD")
    return actual or declared, "git" if actual else "declared" if declared else "uncommitted"
def verify_lock(expected=None):
    lock_path=LAB/"quality-lock.json"
    h=file_sha(lock_path)
    if expected and h!=expected:raise ValueError("Quality lock digest differs from approved anchor")
    lock=json.loads(lock_path.read_text(encoding="utf-8"))
    if lock.get("lab_version")!=VERSION or not isinstance(lock.get("files"),dict):raise ValueError("Unsupported quality lock")
    for rel,digest in lock["files"].items():
        p=(ROOT/rel).resolve()
        if ROOT not in p.parents or not p.is_file() or file_sha(p)!=digest:raise ValueError("Quality lock mismatch: "+rel)
    required=["content-lab/analyzer.py","content-lab/criteria-v1.json","content-lab/pipeline.py","content-lab/verify_report.py","build_validator.sh"]
    if any(p not in lock["files"] for p in required):raise ValueError("Incomplete quality lock")
    return lock,h
def build_jar(lock,temp):
    # Copy only locked sources to a fresh directory, so no stale classes or mutable local JAR.
    for rel in lock["files"]:
        if rel=="build_validator.sh" or rel.startswith("src/com/saliall/simulationstudio/") or rel.startswith("validator/com/"):
            p=temp/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/rel,p)
    r=subprocess.run(["bash","build_validator.sh"],cwd=temp,capture_output=True,text=True,timeout=120)
    if r.returncode:raise RuntimeError("Locked validator build failed: "+r.stderr[-2000:])
    jar=temp/"validator/build/scenario-validator.jar"
    if not jar.is_file():raise RuntimeError("Validator did not produce JAR")
    return jar
def run_validator(jar,path,frames,compact=False):
    args=["java","-Djava.awt.headless=true","-Xmx512m","-jar",str(jar)]
    if compact:args+=["--compact"]
    else:args+=["--content","--interval","0.125","--frames",str(frames),"--frame-interval","1","--budget","60"]
    with tempfile.TemporaryDirectory(prefix="kinetory-font-") as cache:
        env=dict(os.environ,XDG_CACHE_HOME=cache)
        p=subprocess.run(args+[str(path)],capture_output=True,text=True,env=env,timeout=700)
    try:r=json.loads(p.stdout)
    except Exception as e:raise RuntimeError("Validator returned invalid report: "+p.stderr[-1000:]) from e
    if p.returncode not in (0,1) or not isinstance(r.get("scenarios"),list):raise RuntimeError("Validator process failed: "+str(p.returncode))
    return r,p.returncode
def scene_list(doc):
    if not isinstance(doc,dict):raise ValueError("Root must be a JSON object")
    if getattr(doc,"duplicates",[]):raise ValueError("Duplicate envelope fields")
    if "scenarios" in doc:
        a=doc["scenarios"]
        if not isinstance(a,list) or not 1<=len(a)<=10:raise ValueError("Package must contain 1–10 scenes")
        return a
    return [doc]
def frame_checks(r,out):
    paths=r.get("frames")
    if not isinstance(paths,list) or len(paths)<2:return [check("diagnostic_frames","REVIEW",0,">= 1 frame and contact sheet","No diagnostic frames")]
    files=[]
    for f in paths:
        p=Path(f).resolve()
        if out.resolve() not in p.parents or not p.is_file():return [check("diagnostic_frames","REVIEW",str(f),"existing PNG inside output","Missing or invalid frame path")]
        with p.open("rb") as stream:
            if stream.read(8)!=b"\x89PNG\r\n\x1a\n":return [check("diagnostic_frames","REVIEW",str(f),"PNG","Not a PNG")]
        files.append({"file":str(p.relative_to(out)),"sha256":file_sha(p)})
    return [check("diagnostic_frames","PASS",files,"frame(s) and contact sheet","Generated from actual simulation; diagnostic not final MP4")]
def summarize(report):
    lines=["# KINETORY Content Lab "+VERSION,"",f"Input SHA-256: {report['input_sha256']}",f"Accepted SHA-256: {report.get('accepted_sha256')}",f"Commit: {report.get('commit')} ({report.get('commit_source')})",f"Quality lock: {report.get('quality_lock_sha256')}",f"Time: {report.get('elapsed_s',0):.2f} s",""]
    if report.get("fatal"):lines+=["**Execution failure:** "+report["fatal"],""]
    for r in report.get("scenarios",[]):
        lines.append(f"## {r['index']} · {r.get('name','?')} — {r['status']}")
        lines.append(f"Profile: {r.get('profile')}; id: {r.get('id')}; physics: {r.get('fingerprint')}")
        for c in r.get("checks",[]):
            if c.get("status")!="PASS":
                actual=json.dumps(safe_json(c.get("actual")),ensure_ascii=False)[:400]
                lim=json.dumps(safe_json(c.get("threshold")),ensure_ascii=False)[:400]
                lines.append(f"- {c.get('status')} {c.get('id')}: {c.get('detail')}; actual={actual}; required={lim}")
        lines.append("")
    lines.append("PASS is a reproducible technical/content-metric gate, not a prediction of viewer interest or proof of visual quality. Final visual selection remains human.")
    return "\n".join(lines)+"\n"
def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path);parser.add_argument("--meta",type=Path);parser.add_argument("--out",type=Path)
    parser.add_argument("--commit");parser.add_argument("--expected-lock-sha");parser.add_argument("--require-all",action="store_true")
    args=parser.parse_args(argv);start=time.monotonic()
    out=(args.out or ROOT/"content-lab"/"out"/(args.input.stem+"-"+datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%f"))).resolve()
    if out.exists() and any(out.iterdir()):parser.error("Output directory is not empty")
    out.mkdir(parents=True,exist_ok=True)
    report={"lab_version":VERSION,"input_sha256":None,"accepted_sha256":None,"scenarios":[],"commit":None,"commit_source":"uncommitted"}
    code=1
    try:
        if args.input.stat().st_size>MAX_BYTES:raise ValueError("Input file exceeds 4 MB")
        raw=args.input.read_bytes();report["input_sha256"]=sha(raw);(out/"source.json").write_bytes(raw)
        lock,lock_hash=verify_lock(args.expected_lock_sha);report.update(validator_version=lock["validator_version"],quality_lock_sha256=lock_hash)
        report["commit"],report["commit_source"]=get_commit(args.commit)
        criteria=json.loads((LAB/"criteria-v1.json").read_text(encoding="utf-8"));report["criteria_version"]=criteria.get("version")
        if report["criteria_version"] is None:raise ValueError("Criteria missing version")
        doc=parse_document(raw);scenes=scene_list(doc)
        mpath=args.meta or args.input.with_suffix(".meta.json");metadata=None
        if mpath.exists():
            if mpath.stat().st_size>256000:raise ValueError("Metadata exceeds 256 KB")
            mb=mpath.read_bytes();(out/"source.meta.json").write_bytes(mb);report["meta_sha256"]=sha(mb);metadata=parse_document(mb)
        else:report["meta_sha256"]=None
        indexed,errors=index_meta(metadata,len(scenes))
        # Import analyzer only after hash checks of implementation and criteria.
        from analyzer import analyze
        with tempfile.TemporaryDirectory(prefix="kinetory-quality-build-") as tmp:
            jar=build_jar(lock,Path(tmp));report["validator_jar_sha256"]=file_sha(jar)
            phys,rc=run_validator(jar,out/"source.json",out/"frames")
            report["validator_exit_code"]=rc
            # Make diagnostic paths portable and bind all original data.
            for pr in phys["scenarios"]:
                pr["frames"]=[str(Path(f).resolve().relative_to(out)) if out in Path(f).resolve().parents else f for f in pr.get("frames",[])]
            write_json(out/"physics.json",phys);report["physics_sha256"]=file_sha(out/"physics.json")
            accepted=[]
            by={r.get("scene_number",i+1):r for i,r in enumerate(phys["scenarios"])}
            for i,scene in enumerate(scenes,1):
                meta=indexed.get(i,{});pr=by.get(i,{})
                row={"index":i,"id":meta.get("id"),"name":scene.get("name",f"Scene {i}") if isinstance(scene,dict) else f"Scene {i}","profile":meta.get("profile") or inferred(scene),"goal":meta.get("goal"),"fingerprint":pr.get("fingerprint"),"canonical_sha256":None,"checks":[],"metrics":{}}
                if not has_duplicate(scene):row["canonical_sha256"]=sha(canonical(scene))
                tc=row["checks"]
                if pr.get("status")!="ok" or has_duplicate(scene):tc.append(check("physics","FAIL",pr.get("error",pr.get("status","missing")),"ok and unique fields","Validator rejected or timed out"))
                else:
                    tc.append(check("physics","PASS","ok","ok","Actual locked validator completed"))
                    if pr.get("body_samples_omitted",0) or pr.get("event_log_omitted",0) or pr.get("warnings_truncated",False):
                        tc.append(check("complete_telemetry","REVIEW",{k:pr.get(k) for k in ("body_samples_omitted","event_log_omitted","warnings_truncated")},"no omission","Telemetry truncated; no PASS"))
                    elif not pr.get("samples") or not pr.get("final"):tc.append(check("complete_telemetry","REVIEW",None,"samples and final state","Missing telemetry"))
                    else:tc.append(check("complete_telemetry","PASS",True,True,"Full validator report"))
                    fp=dict(pr);fp["frames"]=[str(out/f) if not Path(f).is_absolute() else f for f in pr.get("frames",[])]
                    tc.extend(frame_checks(fp,out))
                    if i in errors:tc.append(check("metadata","REVIEW",errors[i],"explicit valid profile and goal","No automatic acceptance without declared objective"))
                    else:
                        try:
                            result=analyze(safe_json(scene),fp,safe_json(meta),criteria)
                            if not isinstance(result,dict) or not isinstance(result.get("checks"),list) or not result["checks"]:raise ValueError("Invalid or empty analyzer result")
                            row["metrics"]=result.get("metrics",{})
                            tc.extend(result["checks"])
                            tc.append(check("profile_gate",result.get("status","REVIEW"),result.get("status"),"PASS","Profile-specific measured decision"))
                        except Exception as e:tc.append(check("analyzer","FAIL",str(e),"successful complete analysis","Analysis failed"))
                if not report["commit"]:tc.append(check("provenance","REVIEW",None,"full Git or declared commit","Uncommitted development evaluation"))
                row["status"]=combine("PASS",tc)
                if row["status"]=="PASS":accepted.append((row,scene))
                report["scenarios"].append(row)
            if accepted:
                packet={"format":"simulation-studio","version":1,"name":str(doc.get("name","KINETORY production"))[:100]+" · accepted","scenarios":[s for _,s in accepted]}
                target=out/"accepted.json";target.write_bytes(canonical(packet))
                # Revalidate the actual output file, not just the input, using the same locked JAR.
                confirmation,cr=run_validator(jar,target,None,compact=True)
                write_json(out/"accepted-physics.json",confirmation);report["accepted_physics_sha256"]=file_sha(out/"accepted-physics.json")
                expected=[r["fingerprint"] for r,_ in accepted]
                observed=[r.get("fingerprint") for r in confirmation["scenarios"]]
                if cr or len(expected)!=len(observed) or expected!=observed:
                    target.unlink();raise RuntimeError("Output revalidation failed: accepted fingerprints differ or validator rejected it")
                report["accepted_sha256"]=file_sha(target)
            report["counts"]={k:sum(r["status"]==k for r in report["scenarios"]) for k in ORDER}
            code=0 if accepted and (not args.require_all or len(accepted)==len(scenes)) else 1
    except Exception as e:
        report["fatal"]=str(e);(out/"accepted.json").unlink(missing_ok=True);report["accepted_sha256"]=None
        # A fatal execution failure invalidates every apparent PASS in this run.
        for r in report["scenarios"]:
            if r["status"]=="PASS":r["status"]="FAIL";r["checks"].append(check("pipeline","FAIL",str(e),"complete run","Acceptance revoked"))
        code=2
    finally:
        report["elapsed_s"]=time.monotonic()-start
        write_json(out/"report.json",report);(out/"report.md").write_text(summarize(report),encoding="utf-8")
        print(str(out/"report.json"))
    return code
if __name__=="__main__":sys.exit(main())

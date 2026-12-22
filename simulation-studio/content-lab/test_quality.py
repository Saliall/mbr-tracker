"""Run hand-authored calibration/holdout fixtures on the actual Java engine."""
import argparse,json,subprocess,tempfile,time
from pathlib import Path
from analyzer import analyze
HERE=Path(__file__).resolve().parent
def run(jar,cases):
    config=json.loads((HERE/"criteria-v1.json").read_text())
    output=[]
    with tempfile.TemporaryDirectory(prefix="kin-content-benchmark-") as tmp:
        tmp=Path(tmp)
        for i,case in enumerate(cases):
            src=tmp/("scene-%02d.json"%i);src.write_text(json.dumps(case["scene"]))
            start=time.monotonic()
            proc=subprocess.run(["java","-jar",str(jar),"--content","--interval","0.125","--frames",str(tmp/("frames-%02d"%i)),"--frame-interval","1","--budget","60",str(src)],capture_output=True,text=True,timeout=90)
            rep=json.loads(proc.stdout)["scenarios"][0]
            result=analyze(case["scene"],rep,case["meta"],config)
            same_physics=None
            if case["id"] in {"race-good","destruction-good","chain-causal-good"}:
                plain=subprocess.run(["java","-jar",str(jar),"--interval","0.125",str(src)],capture_output=True,text=True,timeout=90,check=True)
                raw=json.loads(plain.stdout)["scenarios"][0]
                same_physics=all(raw[k]==rep[k] for k in ("fingerprint","events","samples","final"))
                if not same_physics:raise AssertionError("--content altered physics or event evidence")
            # No PASS on missing diagnostics, budget exhaustion or truncation.
            if case["id"]=="race-good":
                for mod in (dict(status="partial"),dict(frame_metrics=[]),dict(event_log_omitted=1)):
                    assert analyze(case["scene"],dict(rep,**mod),case["meta"],config)["status"]!="PASS"
            statuses={c["id"]:c["status"] for c in result["checks"]}
            # Negatives must exhibit specified physical/content reason, not just malformed input.
            want_check=case["expected"]
            success=result["status"]==case["expected"] and statuses.get(case["check"])==want_check
            known=case.get("known_mismatch")
            regression_ok=success or bool(known and result["status"]==known["actual"] and statuses.get(known["check"])=="FAIL")
            output.append(dict(content_vs_plain_identical=same_physics,regression_ok=regression_ok,known_mismatch=known,id=case["id"],split=case["split"],expected=case["expected"],status=result["status"],required_check=case["check"],required_check_status=statuses.get(case["check"]),matched=success,elapsed_s=time.monotonic()-start,failed_or_review=[x for x in result["checks"] if x["status"]!="PASS"]))
            print(case["id"],result["status"],"matched" if success else "MISMATCH",flush=True)
    return output
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jar",type=Path,default=HERE.parent/"validator/build/scenario-validator.jar");p.add_argument("--output",type=Path);p.add_argument("--split",choices=["calibration","holdout","all"],default="all");a=p.parse_args()
    cases=json.loads((HERE/"benchmarks/cases.json").read_text());cases=[c for c in cases if a.split=="all" or c["split"]==a.split]
    out=run(a.jar.resolve(),cases)
    if a.output:a.output.write_text(json.dumps(out,indent=2)+"\n")
    raise SystemExit(0 if all(x["regression_ok"] for x in out) else 1)

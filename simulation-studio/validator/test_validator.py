"""Entrypoint-level regression checks; run after build_validator.sh."""
import json, pathlib, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
def run(*args, expected=0):
    p=subprocess.run(["python3",str(ROOT/"validator/validate.py"),*map(str,args)],capture_output=True,text=True)
    assert p.returncode==expected,(p.returncode,p.stderr,p.stdout[:1500])
    return json.loads(p.stdout)
def codes(r):return {w["code"] for w in r["warnings"]}
with tempfile.TemporaryDirectory() as t:
    t=pathlib.Path(t)
    base={"format":"simulation-studio","version":1,"name":"Problem","seconds":5,"gravity":0,"counter":False}
    def scene(n,objects,rules=[]):
        p=t/(n+".json");p.write_text(json.dumps({**base,"objects":objects,"rules":rules}));return p
    ball={"id":1,"kind":"BALL","x":540,"y":960,"radius":15}
    static=scene("idle",[ball])
    malformed=t/"broken.json";malformed.write_text("{bad")
    escape=scene("escape",[{**ball,"vx":1000}])
    stop=scene("stop",[ball],[{"trigger":"TIME","period":1,"action":"STOP"}])
    growth=scene("growth",[{**ball,"collision":False}],[{"trigger":"TIMER","period":0.1,"action":"MULTIPLY","target":"BALL","a":3}])
    miss=scene("miss",[ball],[{"trigger":"COLLISION","action":"COUNTER"}])
    deletion=scene("delete",[ball],[{"trigger":"TIME","period":1,"action":"DELETE","target":"#1"}])
    invalid=t/"bad.json"; invalid.write_text("{bad")
    out=run("--compact",static,escape,stop,growth,miss,deletion,invalid,expected=1)["scenarios"]
    assert len(out)==7 and out[-1]["status"]=="error"
    for r,code in zip(out,["IDLE","OFFSCREEN","EARLY_STOP","GROWTH","RULE_NEVER_EXECUTED","DISAPPEARANCE"]):
        assert code in codes(r),(code,r["warnings"])
        assert all("from_s" in w and "to_s" in w and "ids" in w for w in r["warnings"])
    assert out[3]["peak_balls"]==180 and out[3]["limits"]["body_capacity"]>0
    assert out[2]["stop_s"]==1 and out[2]["rules"][0]["executed"]==1
    assert out[5]["events"]["DELETE"]==1
    assert out[1]["events"]["OFFSCREEN_ENTER"]==1
    crossing=next(e for e in out[1]["event_log"] if e["type"]=="OFFSCREEN_ENTER")
    assert crossing["tick"]==134 and crossing["source"]==1,crossing
    cluster=run("--compact",ROOT/"validator/problems/cluster.json")["scenarios"][0]
    assert "CLUSTER" in codes(cluster)
    assert len(cluster["final"]["bodies"])==12
    no_target=scene("no-target",[ball],[{"trigger":"START","action":"COLOR","target":"@missing"}])
    no=run("--compact",no_target)["scenarios"][0]
    assert no["rules"][0]["executed"]==1 and no["rules"][0]["no_target"]==1 and "RULE_NO_TARGET" in codes(no)
    pair_balls=[]
    for i in range(64):
        x=60+(i%8)*125; y=140+(i//8)*210
        pair_balls.extend([{"id":2*i+1,"kind":"BALL","x":x,"y":y,"radius":10,"vx":100},
                          {"id":2*i+2,"kind":"BALL","x":x+26,"y":y,"radius":10,"vx":-100}])
    storm=scene("collision-storm",pair_balls)
    sr=run("--compact","--duration","0.25",storm)["scenarios"][0]
    assert sr["events"]["COLLISION"]==64 and "COLLISION_RATE" in codes(sr),sr
    corrected=run("--compact",ROOT/"validator/demo/neon-corrected.json")["scenarios"][0]
    assert corrected["final"]["counter"]==1 and "OFFSCREEN" not in codes(corrected) and not corrected["warnings"]
    paths=sorted((ROOT/"scenarios").glob("*.json"))
    a=run("--compact",*paths)["scenarios"];b=run("--compact",*paths)["scenarios"]
    assert len(a)==10 and all(r["status"]=="ok" for r in a)
    for x,y in zip(a,b):
        x.pop("elapsed_ms");y.pop("elapsed_ms");assert x==y,x["name"]
    assert a[3]["events"]["PORTAL"]>0 and a[2]["events"]["OPTICAL"]>0
    assert a[0]["events"]["COLLISION"]>0 and a[0]["final"]["counter"]>0
    assert a[9]["stop_s"]==14
    prism=run("--duration","1",paths[2])["scenarios"][0]
    assert prism["samples"][0]["beams"] and prism["samples"][-1]["beams"]
    assert a[3]["events"]["PORTAL"]>0
    assert "RULE_NEVER_EXECUTED" not in codes(out[2])
    r=run("--frames",t/"frames","--frame-interval","1","--duration","2",paths[0])["scenarios"][0]
    assert len(r["samples"])==9 and r["samples"][-1]["t_s"]==2
    assert len(list((t/"frames").rglob("frame-*.png")))==3
    assert len(list((t/"frames").rglob("contact.png")))==1
print("VALIDATOR_TEST_OK")

# Batch envelope and independent errors: same exact raw document as Android.
from pathlib import Path
import tempfile, json, subprocess
batch_path=Path("batches/KINETORY-example-10.json")
batch=json.loads(batch_path.read_text())
assert len(batch["scenarios"])==10
with tempfile.TemporaryDirectory() as d:
    batch["scenarios"][2]["fps"]=99
    bad=Path(d)/"partial.json"
    bad.write_text(json.dumps(batch,ensure_ascii=False),encoding="utf-8")
    p=subprocess.run(["java","-jar","validator/build/scenario-validator.jar","--compact",str(bad)],capture_output=True,text=True)
    assert p.returncode==1,p.stderr
    rr=json.loads(p.stdout)["scenarios"]
    assert len(rr)==10 and rr[2]["status"]=="error" and "$.fps" in rr[2]["error"]
    assert [r["scene_number"] for r in rr]==list(range(1,11))
    assert all(r["status"]=="ok" for i,r in enumerate(rr) if i!=2)
print("BATCH_VALIDATOR_PARTIAL_OK")

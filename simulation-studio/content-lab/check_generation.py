"""Independent re-simulation of the first accepted holdout scene per family using the CLI.
Legacy Content Lab criteria are advisory for Generation Studio (not artistic acceptance).
"""
import argparse,json,subprocess
from pathlib import Path
from collections import Counter
from analyzer import analyze
ROOT=Path(__file__).resolve().parent.parent
def main():
 p=argparse.ArgumentParser();p.add_argument("out",type=Path);a=p.parse_args();d=a.out.resolve()
 src=d/"generated-sample.json";spec=json.loads(src.read_text());meta=json.loads((d/"generated-sample.meta.json").read_text())["scenarios"]
 cmd=["java","-jar",str(ROOT/"validator/build/scenario-validator.jar"),"--content","--interval","0.125","--frames",str(d/"frames"),"--frame-interval","1","--budget","60",str(src)]
 raw=subprocess.check_output(cmd,text=True,timeout=180);(d/"generation-physics.json").write_text(raw);rep=json.loads(raw)["scenarios"];cfg=json.loads((ROOT/"content-lab/criteria-v1.json").read_text())
 assert len(rep)==len(meta)==8
 result=[]
 for scene,m,r in zip(spec["scenarios"],meta,rep):
  assert r["status"]=="ok" and r["fingerprint"]==m["expected_fingerprint"] and not r["capacity_reached"],(m,r.get("status"),r.get("fingerprint"))
  profile=m["profile"];goal=m["goal"];local={}
  if profile=="versus":
   ids=set(goal["ids"]);initial={b["id"]:b["color"] for b in r["samples"][0]["bodies"]};colors=Counter(b["color"] for b in r["samples"][-1]["bodies"] if b["id"] in ids and b["color"]!=initial[b["id"]])
   ranks=colors.most_common();local={"painted":sum(colors.values()),"teams":dict(colors),"winner_color":ranks[0][0] if ranks and (len(ranks)==1 or ranks[0][1]>ranks[1][1]) else None}
   assert local["painted"]>=goal["min_tiles"] and local["winner_color"],local
   lab={"status":"NOT_APPLICABLE","detail":"Legacy survival-counter profile does not model color territory; independent final tile ownership verified."}
  else:
   lab=analyze(scene,r,m,cfg)
   if profile=="multiplication":
    cells={(min(3,int((b["x"]-60)/240)),min(5,int((b["y"]-330)/222))) for b in r["samples"][-1]["bodies"] if b["kind"]=="BALL" and 60<=b["x"]<=1020 and 330<=b["y"]<=1660}
    local={"occupied_cells":len(cells),"peak_balls":r["peak_balls"]};assert len(cells)>=12 and r["peak_balls"]>=goal["min_balls"],local
   if profile=="escape":
    unique=set(e["source"] for e in r["event_log"] if e["type"]=="RING_EXIT")
    target=sum(o["kind"]=="RING" for o in scene["objects"]);local={"rings_exited":len(unique),"rings_target":target};assert len(unique)>=target,local
  result.append({"profile":profile,"name":r["name"],"fingerprint_matches":True,"validator":"ok","independent_goal":local,"legacy_content_lab":lab})
  print("GENERATION_INDEPENDENT",profile,r["fingerprint"],lab["status"])
 (d/"generation-independent.json").write_text(json.dumps(result,indent=2)+"\n")
 print("GENERATION_INDEPENDENT_OK",len(result))
if __name__=="__main__":main()

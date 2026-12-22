"""Reproducible, hand-authored synthetic analogues; not evidence of publication success."""
import json
from pathlib import Path
C=[]
def ball(id,x,y,**kw): return dict(id=id,kind="BALL",x=x,y=y,radius=75,color="#52F5CA",mode="KINEMATIC",**kw)
def base(name,objects,rules=None,**kw):
    s=dict(format="simulation-studio",version=1,name=name,seed=701,seconds=12,fps=30,gravity=0,background="#101319",objects=objects,rules=rules or [])
    s.update(kw);return s
def add(id,split,scene,profile,goal,expected,check):
    C.append(dict(id=id,split=split,scene=scene,meta=dict(id=id,profile=profile,goal=goal),expected=expected,check=check))
def finish(ids,value=1050):return dict(type="finish_line",ids=ids,axis="y",direction="gte",value=value,min_finishers=len(ids))
def chain(n=4):return dict(type="event_count",event="RULE_EXECUTE",min_count=n)
def timer(target,period,action,**kw):return dict(trigger="TIMER",target=target,period=period,action=action,**kw)
def racers(radius=88):
    a=ball(1,270,240,vy=100);b=ball(2,810,190,vy=86)
    a.update(radius=radius,color="#52F5CA");b.update(radius=radius,color="#FF8CC7")
    return [a,b]
# Calibration: explicit failures in distinct measurable properties.
add("empty","calibration",base("Empty",[]),"chain",chain(),"FAIL","first_action")
add("tiny","calibration",base("Tiny",racers(6)),"race",finish([1,2]),"FAIL","mobile_size")
add("idle","calibration",base("Idle",[ball(1,350,400),ball(2,730,800)]),"chain",chain(),"FAIL","idle")
add("early_stop","calibration",base("Stop",racers(),[dict(trigger="TIME",period=1,action="STOP")]),"race",finish([1,2]),"FAIL","duration_completed")
add("offscreen","calibration",base("Lost", [ball(1,270,400,vx=-500),ball(2,810,900,vx=500)]),"chain",chain(),"FAIL","offscreen")
add("unreachable","calibration",base("Never finish",racers()),"race",finish([1,2],1890),"FAIL","goal_achieved")
add("race-good","calibration",base("Visible race",racers()),"race",finish([1,2]),"PASS","goal_achieved")
# Holdout: distinct scenes and mechanisms, not tuned to fixture outputs.
same=[ball(i+1,540,960,rotation=16) for i in range(10)]
add("cluster","holdout",base("Stack",same),"chain",chain(),"FAIL","cluster")
grow=[ball(1,540,960)]
add("growth","holdout",base("Unchecked growth",grow,[timer("BALL",.25,"MULTIPLY",a=3)]),"multiplication",dict(type="multiply",min_balls=100),"FAIL","capacity")
early=[dict(id=i,kind="RECT",x=200+i*150,y=720+i*150,w=120,h=110,color="#FFAA55",health=5) for i in range(1,5)]
add("early_destruction","holdout",base("All gone",early,[dict(trigger="TIME",period=1,action="DAMAGE",target="RECT",a=100)]),"destruction",dict(type="destroy",ids=[1,2,3,4],min_fraction=1),"FAIL","idle")
# Moving but no objective, independently distinguish motion from observed progress.
chaos=[ball(1,300,330,vx=80,vy=30),ball(2,600,900,vx=-20,vy=50)]
add("meaningless_motion","holdout",base("No chain",chaos),"chain",chain(),"FAIL","goal_achieved")
# A gravity setting alone does not establish movement or visual content.
weak=ball(1,540,960);weak.update(radius=8)
add("gravity_change","holdout",base("Unseen gravity",[weak],[dict(trigger="TIME",period=6,action="GRAVITY",a=1000)]),"chain",chain(1),"FAIL","mobile_size")
# High density initially: overlapping dynamic balls repeatedly collide in a small ring.
dense=[dict(id=i+2,kind="BALL",x=540+(i%7)*3,y=960+(i//7)*3,radius=12,mode="DYNAMIC",color="#FFAA55",vx=(i%2*2-1)*300,vy=200) for i in range(38)]
dense.append(dict(id=1,kind="RING",radius=120,x=540,y=960,thickness=12,gap=0,color="#52F5CA"))
add("collision_storm","holdout",base("Storm",dense),"chain",chain(),"FAIL","collisions")
# Independent positive fixtures: observable objective, not aesthetically approved content.
blocks=[dict(id=i,kind="RECT",x=170+i*150,y=500+i*230,w=150,h=160,color="#FFAA55",health=5) for i in range(1,5)]
rotor=dict(id=9,kind="RING",mode="KINEMATIC",x=540,y=960,radius=410,gap=75,thickness=22,rotation=29,color="#52F5CA")
rules=[dict(trigger="TIME",period=t,action="DAMAGE",target="#"+str(i),a=100) for i,t in enumerate((2,5,8,11),1)]
add("destruction-good","holdout",base("Staged destruction",blocks+[rotor],rules),"destruction",dict(type="destroy",ids=[1,2,3,4],min_fraction=1),"PASS","goal_achieved")
# Rotating asymmetric polygon completes one exact cycle in 12s.
poly=dict(id=1,kind="POLYGON",mode="KINEMATIC",x=540,y=960,radius=290,sides=5,rotation=30,color="#52F5CA")
add("loop-good","holdout",base("Seam", [poly]),"loop",dict(type="loop",ids=[1]),"PASS","loop_state")
# Additional positive controls, independently selected and authored after criteria were fixed.
runner=ball(2,300,960,vx=60);runner.update(mode="DYNAMIC",radius=60)
ring=dict(id=1,kind="RING",radius=320,x=300,y=960,thickness=24,gap=100,color="#52F5CA")
add("escape-control","holdout",base("Open arc escape",[ring,runner]),"escape",dict(type="escape",ids=[2],min_fraction=1),"PASS","goal_achieved")
founders=[ball(i+1,200+i*270,300+i*350,vy=25) for i in range(3)]
clones=[dict(trigger="TIME",period=t,action="MULTIPLY",target="#"+str(i),a=1) for i,t in enumerate((2,5,8),1)]
add("multiplication-control","holdout",base("Measured cloning",founders,clones),"multiplication",dict(type="multiply",min_balls=6),"PASS","goal_achieved")
rotor=dict(id=1,kind="RING",mode="KINEMATIC",x=540,y=960,radius=390,gap=50,thickness=26,rotation=35,color="#52F5CA")
starter=ball(2,540,700,vy=5)
chainrules=[dict(trigger="COUNT",countThreshold=n,delay=2.5,repeat=1,action="CREATE",kind="BALL",a=1,b=0,x=180+n*190,y=1020,color="#FF8CC7") for n in range(1,4)]
add("chain-control","holdout",base("Count cascade",[rotor,starter],chainrules),"chain",dict(type="event_count",event="RULE_EXECUTE",min_count=3),"PASS","chain_causality")
# Counter-only versus cannot pass; this is a deliberate REVIEW control.
teams=[ball(1,320,500,vy=45),ball(2,750,500,vy=65)]
add("versus-review","holdout",base("Counter alone",teams,[timer("*",1,"COUNTER",a=1)]),"versus",dict(type="counter",min_value=6),"REVIEW","winner")
# Retain mismatching predictions, don't rewrite the original expected content label.
# The separate fixed controls below change scenarios, not thresholds.
for row in C:
    if row["id"]=="chain-control":row["known_mismatch"]={"actual":"FAIL","check":"progress_distribution","reason":"COUNT source wildcard includes rotor; initial parallel firings cluster in two time bins. Original expectation retained."}
    if row["id"]=="versus-review":row["known_mismatch"]={"actual":"FAIL","check":"visible_coverage","reason":"Actual schematic pixel coverage is below threshold, in addition to unknown winner. Original expectation retained."}
chain_fixed=[dict(r,source="BALL") for r in chainrules]
add("chain-causal-good","holdout",base("Sequential ball-only cascade",[rotor,starter],chain_fixed),"chain",dict(type="event_count",event="RULE_EXECUTE",min_count=3),"PASS","chain_causality")
teams_fixed=[dict(t,radius=105) for t in teams]
add("versus-review-readable","holdout",base("Readable counter alone",teams_fixed,[timer("*",1,"COUNTER",a=1)]),"versus",dict(type="counter",min_value=6),"REVIEW","winner")
Path(__file__).with_name("cases.json").write_text(json.dumps(C,ensure_ascii=False,indent=2)+"\n")

"""Objective content gate. No alternate physics: only consumes actual validator data.
Geometry metrics use the validator's labelled schematic renderer (not final Android frames).
"""
from collections import defaultdict, Counter
from statistics import median
import math

ACTION_EVENTS = {"CREATE", "MULTIPLY", "DESTROY", "DELETE", "PORTAL", "RING_EXIT",
                 "RULE_EXECUTE", "OPTICAL", "COLLISION"}
PROFILE_GOALS = {"destruction":"destroy", "escape":"escape", "multiplication":"multiply",
                 "versus":"counter", "race":"finish_line", "chain":"event_count",
                 "optics":"event_count", "loop":"loop"}

def durations(rows, predicate):
    """Sampled runs: left sample holds until next sample. Return exact interval bounds of proxy."""
    spans = []
    for a,b in zip(rows, rows[1:]):
        if predicate(a):
            if spans and abs(spans[-1][1]-a["t_s"]) < 1e-6:
                spans[-1][1] = b["t_s"]
            else: spans.append([a["t_s"],b["t_s"]])
    return spans

def longest(spans):
    return max((b-a for a,b in spans), default=0)

def med(rows, key):
    vals=[r[key] for r in rows if r.get(key) is not None]
    return median(vals) if vals else None

def angular(a,b):
    return abs((a-b+180)%360-180)

def analyze(scene, report, meta, criteria):
    checks=[]; metrics={}
    def check(id, status, actual, threshold, detail):
        checks.append(dict(id=id,status=status,actual=actual,threshold=threshold,detail=detail))
    def limit(id, actual, threshold, direction, detail, failure="FAIL"):
        if actual is None: check(id,"REVIEW",actual,threshold,detail+"; measurement unavailable")
        else: check(id,"PASS" if (actual>=threshold if direction=="min" else actual<=threshold) else failure,actual,threshold,detail)
    def finish():
        return dict(status="FAIL" if any(c["status"]=="FAIL" for c in checks) else "REVIEW" if any(c["status"]=="REVIEW" for c in checks) else "PASS",
                    profile=profile,goal=goal,metrics=metrics,checks=checks)
    profile=meta.get("profile"); goal=meta.get("goal")
    c=criteria["common"]; p=criteria["profiles"].get(profile)
    if not p or not isinstance(goal,dict) or goal.get("type")!=PROFILE_GOALS.get(profile):
        check("metadata","FAIL",meta,PROFILE_GOALS,"Explicit compatible production profile and objective goal required"); return finish()
    if report.get("status")!="ok":
        check("technical","FAIL",report.get("status"),"ok",report.get("error","Incomplete validator execution"));return finish()
    samples=report.get("samples",[]); frames=report.get("frame_metrics",[])
    required=("events","event_log","event_log_omitted","body_samples_omitted","warnings_truncated","audio_metrics","limits","capacity_reached","requested_s","simulated_s","peak_objects","peak_balls")
    missing=[k for k in required if k not in report]
    if missing or not samples or not frames or any("bodies" not in s for s in samples):
        if report.get("capacity_reached"):check("capacity","FAIL",report.get("limits"),{},"Runtime capacity reached")
        check("complete_data","FAIL",missing+([] if samples else ["samples"])+([] if frames else ["frame_metrics"]),[], "Full --content diagnostic report required (not compact)");return finish()
    omitted={k:report[k] for k in ("event_log_omitted","body_samples_omitted","warnings_truncated") if report[k]}
    check("complete_data","FAIL" if omitted else "PASS",omitted,{},"Truncated evidence cannot pass")
    d=report["requested_s"]; end=report["simulated_s"]
    if "seconds" in scene:check("scene_duration","PASS" if abs(d-scene["seconds"])<=1e-5 else "FAIL",d,scene["seconds"],"Requested duration covers original scene")
    check("duration_completed","PASS" if abs(d-end)<=1e-5 else "FAIL",end,d,"Simulation must complete requested duration")
    limit("duration_min",d,c["min_duration_s"],"min","Short production clip", "REVIEW")
    limit("duration_max",d,c["max_duration_s"],"max","Long production clip","REVIEW")
    for label,rows,gap in (("samples",samples,c["max_sample_gap_s"]),("frames",frames,c["max_frame_gap_s"])):
        gaps=[b["t_s"]-a["t_s"] for a,b in zip(rows,rows[1:])]
        good=rows[0]["t_s"]==0 and abs(rows[-1]["t_s"]-end)<=1e-5 and all(0<g<=gap for g in gaps)
        check(label+"_coverage","PASS" if good else "FAIL",dict(count=len(rows),max_gap=max(gaps,default=0),start=rows[0]["t_s"],end=rows[-1]["t_s"]),dict(max_gap=gap,start=0,end=end),"Complete ordered sample coverage")
    log=report["event_log"]; byevent=defaultdict(list); bins=defaultdict(Counter)
    for e in log:
        byevent[e["type"]].append(e);bins[int(e["t_s"])][e["type"]]+=1
    meaningful=[e for e in log if e["type"] in ACTION_EVENTS-{"COLLISION"}];metrics["first_discrete_progress_event"]=min(meaningful,key=lambda e:e["t_s"],default=None);metrics["event_counts"]=report["events"];metrics["events_per_second"]={str(i):dict(bins[i]) for i in range(math.ceil(end)+1)}
    logcounts=Counter(e["type"] for e in log)
    check("event_count_consistency","PASS" if dict(logcounts)==report["events"] else "FAIL",dict(logcounts),report["events"],"Detailed log counts match aggregate")
    limit("peak_objects",report["peak_objects"],c["max_peak_objects"],"max","Exact runtime peak body count")
    check("capacity","FAIL" if report["capacity_reached"] or report["limits"] else "PASS",report["limits"],{},"Runtime capacity or execution limits reached")
    for key in ["coverage_fraction","mobile_coverage_fraction","bbox_fraction","mobile_overlap_fraction","body_overlap_fraction","visible_count","visible_mobile_count","mobile_median_equivalent_diameter_px","contrast_mean","mobile_contrast_mean","beam_coverage_fraction"]:
        metrics["median_"+key]=med(frames,key)
    limit("visible_coverage",metrics["median_coverage_fraction"],c["min_coverage_fraction"],"min","Schematic visible geometry pixel union, labels and effects excluded")
    limit("composition_extent",metrics["median_bbox_fraction"],c["min_bbox_fraction"],"min","Schematic enclosing rectangle; diagnostic proxy")
    if any(f.get("visible_mobile_count",0)>0 for f in frames):
        limit("mobile_size",metrics["median_mobile_median_equivalent_diameter_px"],c["min_mobile_diameter_px"],"min","Median visible mobile equivalent-area diameter in 1080px canvas")
        limit("mobile_contrast",metrics["median_mobile_contrast_mean"],c["min_contrast"],"min","Area-weighted schematic contrast versus background")
    limit("contrast",metrics["median_contrast_mean"],c["min_contrast"],"min","Schematic geometry/background contrast ratio")
    overlap=durations(frames,lambda f:f.get("visible_mobile_count",0)>=4 and f.get("mobile_overlap_fraction",0)>c["max_mobile_overlap"])
    metrics["mobile_overlap_intervals_s"]=overlap
    metrics["overlapping_body_ids"]=sorted({b["id"] for f in frames for b in f.get("visible_bodies",[]) if b["mobile"] and b["prior_overlap_fraction"]>c["max_mobile_overlap"]})
    limit("overlap",longest(overlap),c["max_overlap_seconds"],"max","Duration proxy of severe mobile pixel overlap")
    mobile=lambda s:[b for b in s["bodies"] if b["mode"]!="STATIC"]
    off=lambda s:len([b for b in mobile(s) if b["offscreen"]])/len(mobile(s)) if mobile(s) else 0
    offspans=durations(samples,lambda s:off(s)>=c["max_offscreen_fraction"])
    metrics["offscreen_intervals_s"]=offspans
    metrics["offscreen_ids"]=sorted({b["id"] for s in samples for b in mobile(s) if b["offscreen"]})
    metrics["peak_offscreen_fraction"]=max(map(off,samples))
    limit("offscreen",longest(offspans),c["max_offscreen_seconds"],"max","Sustained fraction of mobile bodies outside conservative bounds")
    maxcoll=max((v["COLLISION"] for v in bins.values()),default=0)
    metrics["peak_collisions_per_second"]=maxcoll
    limit("collisions",maxcoll,c["max_collisions_per_second"],"max","Exact collision count in aligned one-second bins")
    audio=report["audio_metrics"]; peak_audio=max((x["count"] for x in audio.get("candidate_events_by_second",[])),default=0)
    metrics["audio_candidate_metrics"]={**audio,"peak_per_second":peak_audio,"method":"IMPACT callbacks while sound enabled; not audible PCM, mixer may suppress/cap voices"}
    limit("audio_density",peak_audio,c["max_audio_per_second"],"max","Candidate audio-event density")
    limit("audio_density_review",peak_audio,c["review_audio_per_second"],"max","Potential sonic clutter; listen to final render","REVIEW")
    cost=report.get("peak_visual_cost_heuristic")
    metrics["peak_visual_cost_heuristic"]=cost
    limit("visual_load",cost,c["max_visual_cost"],"max","Validator visual cost proxy, not renderer FPS")
    limit("visual_load_review",cost,c["review_visual_cost"],"max","Potential expensive effects", "REVIEW")
    rules=report.get("rules",[]);never=[x["index"] for x in rules if x["executed"]==0]
    check("rules_never_executed","REVIEW" if never else "PASS",never,[],"Unused rules: may be intentional conditional branches")
    # Visible state changes, separately from bare event frequency.
    activity=[]; displacement=defaultdict(float); movement=0; state_changes=0
    for a,b in zip(samples,samples[1:]):
        dt=b["t_s"]-a["t_s"]; old={x["id"]:x for x in a["bodies"]}; new={x["id"]:x for x in b["bodies"]}
        active=bool(set(old)^set(new)) or a["counter"]!=b["counter"] or a.get("gravity")!=b.get("gravity")
        for id in set(old)&set(new):
            x,y=old[id],new[id]
            if x["offscreen"] and y["offscreen"]:continue
            travel=math.hypot(x["x"]-y["x"],x["y"]-y["y"])
            displacement[id]+=travel;movement+=travel
            changed=any(x.get(k)!=y.get(k) for k in ("color","health","radius","w","h"))
            state_changes+=int(changed)
            if travel>=dt*c["min_motion_px_per_second"] or angular(x["angle"],y["angle"])>=dt*c["min_turn_deg_per_second"] or changed:active=True
        if a.get("beams",[])!=b.get("beams",[]):active=True
        # A discrete destructive/spawn/portal/exit event counts even if missed between samples.
        if any(b.get("events_since_previous",{}).get(k,0) for k in ("CREATE","MULTIPLY","DESTROY","DELETE","PORTAL","RING_EXIT")):active=True
        activity.append(dict(t_s=a["t_s"],active=active))
    activity.append(dict(t_s=end,active=False))
    spans=durations(activity,lambda a:not a["active"])
    first=next((x["t_s"] for x in activity if x["active"]),None)
    metrics.update(first_meaningful_action_s=first, idle_intervals_s=spans, max_idle_s=longest(spans),
                   sampled_visible_displacement_px=movement,per_object_displacement_px=dict(displacement),sampled_state_changes=state_changes,
                   peak_balls=report["peak_balls"],peak_objects=report["peak_objects"],
                   object_count_series=[dict(t_s=s["t_s"],objects=s["objects"],balls=s["balls"],counter=s["counter"]) for s in samples])
    check("first_action","FAIL" if first is None else "PASS" if first<=c["max_first_action_s"] else "FAIL",first,c["max_first_action_s"],"Sampled visible activity begins")
    limit("idle",longest(spans),c["max_idle_s"],"max","Longest sampled interval without visible state change")
    # Validator warnings contain IDs and bounds. Profile-specific intentional removal is handled below.
    metrics["validator_warnings"]=report.get("warnings",[])
    clusters=[w for w in report.get("warnings",[]) if w["code"]=="CLUSTER"]
    limit("cluster",max((w["to_s"]-w["from_s"] for w in clusters),default=0),c["max_overlap_seconds"],"max","Sustained ball cluster in diagnostic grid")
    disappearing=[w for w in report.get("warnings",[]) if w["code"]=="DISAPPEARANCE"]
    if disappearing and profile not in ("destruction","escape"):
        check("disappearance","REVIEW",disappearing,[],"Over half of peak mobile bodies lost before ending")
    # Typed objective independently tied to actual events/state, never arbitrary claimed success.
    goal_times=[]; achieved=False; type_=goal["type"]
    initial={b["id"]:b for b in samples[0]["bodies"]}; final={b["id"]:b for b in samples[-1]["bodies"]}
    def ids_valid(ids):
        return isinstance(ids,list) and bool(ids) and all(isinstance(i,int) and not isinstance(i,bool) and i in initial for i in ids) and len(ids)==len(set(ids))
    def quant(v):
        return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
    try:
        if type_ in ("destroy","escape"):
            ids=goal.get("ids");fraction=goal.get("min_fraction")
            if not ids_valid(ids) or not quant(fraction) or not p["min_goal_fraction"]<=fraction<=1:raise ValueError("Invalid target IDs or min_fraction")
            event="DESTROY" if type_=="destroy" else "RING_EXIT"; seen={}
            for e in byevent[event]:
                if e["target"] in ids:seen.setdefault(e["target"],e["t_s"])
            goal_times=sorted(seen.values());need=math.ceil(len(ids)*fraction)
            achieved=len(seen)>=need
            metrics["goal_progress"]=dict(completed_ids=sorted(seen),expected_ids=ids,fraction=len(seen)/len(ids),goal_events_s=goal_times)
            limit("goal_fraction",len(seen)/len(ids),fraction,"min","Unique declared target IDs observed in "+event)
            reached=goal_times[need-1] if achieved else None
        elif type_=="multiply":
            target=goal.get("min_balls");start=samples[0]["balls"]
            if not quant(target) or target!=int(target) or target<max(2,start*p["min_growth_factor"]):raise ValueError("Target must imply substantive multiplicative growth")
            achieved=report["peak_balls"]>=target
            goal_times=[e["t_s"] for e in byevent["MULTIPLY"]+byevent["CREATE"]]
            reached=next((s["t_s"] for s in samples if s["balls"]>=target),None)
            metrics["goal_progress"]=dict(initial_balls=start,peak_balls=report["peak_balls"],target=target)
            limit("goal_ball_count",report["peak_balls"],target,"min","Exact peak ball count")
            if achieved and reached is None:check("goal_time","REVIEW",None,target,"Goal reached between samples; timing unavailable")
        elif type_=="counter":
            target=goal.get("min_value")
            if not quant(target) or target<samples[0]["counter"]+p["min_counter_change"]:raise ValueError("Counter target must increase")
            peak=max(s["counter"] for s in samples);achieved=peak>=target
            reached=next((s["t_s"] for s in samples if s["counter"]>=target),None)
            metrics["goal_progress"]=dict(peak_counter=peak,target=target)
            limit("goal_counter",peak,target,"min","Sampled counter target")
            winner=goal.get("winner")
            if winner is None:check("winner","REVIEW",None,"explicit opposing-team outcome","Counter alone cannot establish winner or readable team progress")
            else:
                aa=winner.get("team_a_ids");bb=winner.get("team_b_ids");wanted=winner.get("expected")
                if not ids_valid(aa) or not ids_valid(bb) or set(aa)&set(bb) or wanted not in ("a","b"):raise ValueError("Invalid disjoint team IDs or expected winner")
                na=len(set(aa)&set(final));nb=len(set(bb)&set(final))
                actual="a" if na>nb else "b" if nb>na else "tie"
                metrics["team_survival"]=dict(a_initial=len(aa),b_initial=len(bb),a_final=na,b_final=nb,winner=actual)
                check("winner","PASS" if actual==wanted and (na<len(aa) or nb<len(bb)) and len(aa)==len(bb) else "FAIL",metrics["team_survival"],dict(expected=wanted,equal_initial_teams=True,survival_change=True),"Objective: strictly more surviving declared team members; equal initial size, excludes spawned bodies")
                if byevent["CREATE"] or byevent["MULTIPLY"]:check("team_spawn_membership","REVIEW",len(byevent["CREATE"])+len(byevent["MULTIPLY"]),0,"Survival criterion ignores new bodies; verify team membership")
        elif type_=="finish_line":
            ids=goal.get("ids");axis=goal.get("axis");direction=goal.get("direction");value=goal.get("value");count=goal.get("min_finishers",1)
            if not ids_valid(ids) or len(ids)<p["min_racers"] or axis not in ("x","y") or direction not in ("gte","lte") or not quant(value) or not isinstance(count,int) or not 1<=count<=len(ids):raise ValueError("Invalid finish-line specification")
            if not 0<=value<=(1080 if axis=="x" else 1920):raise ValueError("Finish line outside canvas")
            beyond=lambda b:b[axis]>=value if direction=="gte" else b[axis]<=value
            if any(beyond(initial[i]) for i in ids):raise ValueError("Racers must start before finish line")
            crossed={}
            rankings=[]
            for sample in samples:
                bs={b["id"]:b for b in sample["bodies"] if b["id"] in ids}
                rankings.append(tuple(sorted(bs,key=lambda i:(bs[i][axis],i),reverse=direction=="gte")))
                for i,b in bs.items():
                    if beyond(b):crossed.setdefault(i,sample["t_s"])
            order=sorted(crossed,key=lambda i:(crossed[i],i))
            achieved=len(order)>=count;reached=crossed[order[count-1]] if achieved else None
            metrics["goal_progress"]=dict(finish_order=order,finish_sample_times=crossed,ranking_changes=sum(a!=b for a,b in zip(rankings,rankings[1:])))
            limit("goal_racers",len(order),max(count,math.ceil(p["min_crossing_fraction"]*len(ids))),"min","Unique sampled finish-line crossings")
            check("race_order","REVIEW" if len(order)>1 and crossed[order[1]]-crossed[order[0]]<=report["interval_s"]+1e-8 else "PASS",metrics["goal_progress"],"first finishers separated by sample interval","Sample precision cannot prove winner in a close race")
        elif type_=="event_count":
            event=goal.get("event");count=goal.get("min_count")
            if event!=p["event"] or not isinstance(count,int) or count<1:raise ValueError("Invalid required event/count")
            evs=byevent[event]
            if "rule_indices" in goal:
                if profile!="chain" or not isinstance(goal["rule_indices"],list) or not goal["rule_indices"]:raise ValueError("Invalid rule selector")
                evs=[e for e in evs if e["related"] in goal["rule_indices"]]
            if profile=="chain":
                causes={r["index"]:r["trigger"] for r in rules}
                causal=[e for e in evs if causes.get(e["related"]) in ("COLLISION","ENTER","EXIT","COUNT")]
                check("chain_causality","PASS" if len(causal)>=count else "REVIEW",len(causal),count,"Causally triggered rule executions, excluding independent TIME/TIMER/START events; does not prove a visually meaningful causal chain")
            goal_times=[e["t_s"] for e in evs];achieved=len(evs)>=count;reached=goal_times[count-1] if achieved else None
            metrics["goal_progress"]=dict(event=event,count=len(evs),target=count,distinct_target_ids=sorted({e["target"] for e in evs}))
            limit("goal_events",len(evs),count,"min","Exact count of declared engine trace events")
            if profile=="optics":
                limit("beam_visibility",metrics["median_beam_coverage_fraction"],p["min_beam_coverage"],"min","Visible schematic beam coverage")
        else:
            ids=goal.get("ids")
            if not ids_valid(ids):raise ValueError("Invalid loop body IDs")
            changed=set(initial)!=set(final)
            mobile_ids={i for i,b in initial.items() if b["mode"]!="STATIC"}
            check("loop_coverage","PASS" if mobile_ids<=set(ids) else "REVIEW",sorted(mobile_ids-set(ids)),[],"Declared IDs cover all initial mobile bodies")
            # Full scene seam including non-declared static bodies. No hiding a changing body.
            ids=sorted(set(initial)&set(final))
            if any(i not in final for i in ids):raise ValueError("Loop body missing from final state")
            pos=max(math.hypot(initial[i]["x"]-final[i]["x"],initial[i]["y"]-final[i]["y"]) for i in ids)
            ang=max(angular(initial[i]["angle"],final[i]["angle"]) for i in ids)
            vel=max(math.hypot(initial[i]["vx"]-final[i]["vx"],initial[i]["vy"]-final[i]["vy"]) for i in ids)
            properties=changed or any(initial[i].get(k)!=final[i].get(k) for i in ids for k in ("health","color","radius","w","h")) or samples[0]["counter"]!=samples[-1]["counter"]
            for id,v,k in (("loop_position",pos,"max_position_seam_px"),("loop_angle",ang,"max_angle_seam_deg"),("loop_velocity",vel,"max_velocity_seam_px_s")):limit(id,v,p[k],"max","Sampled state seam, not encoded video")
            check("loop_state","FAIL" if properties else "PASS",properties,False,"Initial/final body identity and properties preserved")
            achieved=not properties and pos<=p["max_position_seam_px"] and ang<=p["max_angle_seam_deg"] and vel<=p["max_velocity_seam_px_s"];reached=end if achieved else None
            metrics["goal_progress"]=dict(position_seam_px=pos,angle_seam_deg=ang,velocity_seam_px_s=vel)
    except (ValueError,TypeError,KeyError) as e:
        check("goal_metadata","FAIL",str(e),"valid objective","Goal invalid or unsupported by evidence");return finish()
    check("goal_achieved","PASS" if achieved else "FAIL",achieved,True,"Declared measurable objective")
    metrics["goal_reached_s"]=reached
    if reached is not None and type_!="loop":
        post_idle=max((b-max(a,reached) for a,b in spans if b>reached),default=0)
        metrics["post_goal_idle_s"]=post_idle
        if profile!="optics":
            limit("post_goal_idle",post_idle,c["max_post_goal_idle_s"],"max","Idle tail after declared payoff")
            if reached<d*c["min_goal_time_fraction"]:
                check("early_goal","FAIL" if post_idle>c["max_post_goal_idle_s"] else "REVIEW",reached,d*c["min_goal_time_fraction"],"Objective reached very early; verify remaining action is meaningful")
    if "min_active_progress_bins" in p:
        progress_bins=len({int(t) for t in goal_times})
        metrics["progress_bins"]=progress_bins
        limit("progress_distribution",progress_bins,p["min_active_progress_bins"],"min","Distinct one-second bins containing goal-progress events")
    return finish()

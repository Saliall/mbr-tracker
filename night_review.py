"""Bounded offline archive scans. Observed actions do not determine the model."""
from decision_state import actual, decisions
from night_analyzer import analyze, supported
from night_stats import selection


def fetch_page(c, payload, *, database_id):
    filters=dict(payload.get("filters") or {},stage="final")
    # Effective stack is filtered per decision against the covered opponent,
    # not the largest opponent in the beginning-of-hand catalog.
    filters.pop("min_bb",None)
    filters.pop("max_bb",None)
    query,args=selection(filters)
    offset=payload.get("offset",0)
    if type(offset) is not int or not 0<=offset<=1000000:
        raise ValueError("Invalid archive page")
    selected=c.execute("SELECT h.id,h.raw,h.tournament,h.buyin,h.played"+query+
                       " ORDER BY h.played DESC,h.id DESC LIMIT 101 OFFSET ?",[*args,offset]).fetchall()
    return dict(database_id=database_id,rows=list(map(dict,selected[:100])),
                next_offset=offset+100 if len(selected)>100 else None)


def review(page, payload, *, cancelled=lambda:False, report=lambda event:None, score_limit=20):
    rows=page["rows"]
    filters=payload.get("filters") or {}
    target=payload.get("observed_action") or ""
    if target not in ("","fold","call"):
        raise ValueError("Invalid decision filter")
    lo=float(filters.get("min_bb") or 0)
    hi=float(filters.get("max_bb") or float("inf"))
    modeled=bool(payload.get("range") and payload.get("assumed") is True
                 and payload.get("complete") is True and payload.get("profile"))
    found=[]
    rejected=0
    unsupported=0
    scored=0
    for i,rec in enumerate(rows):
        if cancelled():
            raise ValueError("Cancelled")
        if i%5==0:
            report(dict(night_review=i,night_total=len(rows)))
        try:
            all_states=decisions(rec["raw"])
            states=[s for s in all_states if supported(s) is None]
            unsupported+=len(all_states)-len(states)
            action_log=actual(rec["raw"])["actions"] if states else []
        except (ValueError, KeyError, IndexError):
            rejected+=1
            continue
        for s in states:
            if s["action_index"]>=len(action_log):
                continue
            street,actor,kind,_=action_log[s["action_index"]]
            if actor!="Hero" or kind not in ("folds","calls") or ("preflop","flop","turn","river")[street]!=s["street"]:
                continue
            observed=kind[:-1]
            other=next(n for n,v in s["players"].items() if n!="Hero" and not v["folded"])
            bb=s["effective"][other]["start"]/s["bb"]
            if not lo<=bb<hi or (target and observed!=target):
                continue
            result=dict(database_id=page["database_id"],id=rec["id"],tournament=rec["tournament"],buyin=rec["buyin"],
                        played=rec["played"],hero=s["hole"] or [],index=s["index"],action_index=s["action_index"],street=s["street"],
                        position=s["players"]["Hero"]["position"],effective_bb=bb,action=observed, alternatives=["fold","call"],
                        loss_usd=None,analysis=None,coverage="Prefix validated; roster and assumptions not confirmed")
            if modeled and (score_limit is None or scored<score_limit):
                try:
                    calc=analyze(s,complete=True,config=payload["profile"],ranges=[payload["range"]],
                                 samples=payload.get("samples",2000),seed=payload.get("seed",1),
                                 odd_clockwise=payload.get("odd_clockwise"),cancelled=cancelled)
                    values=calc["models"][0]
                    before=values[observed]["monetary_usd"]
                    result.update(analysis=calc,loss_usd=max(values[a]["monetary_usd"] for a in ("fold","call"))-before,
                                  coverage="Prefix validated; roster and rule model user-assumed")
                    scored+=1
                except ValueError as error:
                    if cancelled():
                        raise
                    result["coverage"]=str(error)
            elif modeled:
                result["coverage"]="Per-page model cap reached; inspect this moment manually"
            found.append(result)
    report(dict(night_review=len(rows),night_total=len(rows)))
    found.sort(key=lambda r:(r["loss_usd"] is not None,r["loss_usd"] or 0),reverse=True)
    return dict(items=found,scanned=len(rows),rejected=rejected,next_offset=page.get("next_offset"),
                database_id=page["database_id"],scored=scored,unsupported=unsupported)

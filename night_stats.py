"""Read-only statistics on the canonical Hero/stage/filter scope."""
from explorer import STAGE_SCOPE, scope
from performance_indexes import hero_ledger
from functools import lru_cache
from re import compile, MULTILINE

DEALT=compile(r"^Dealt to Hero \[([2-9TJQKA][cdhs])[ \t]+([2-9TJQKA][cdhs])\][ \t]*\r?$",MULTILINE)


@lru_cache(maxsize=2652)
def dealt_label(a,b):
    from night_ranges import IDS, label
    return label((IDS[a],IDS[b]))


def selection(filters, c=None):
    session_ids=None
    if "session_id" in filters:
        import sessions_analytics as sessions
        session_ids=sessions.ids(sessions.resolve(c,filters["session_id"],filters.get("session_gap",30)))
    query,args=scope(filters,session_ids=session_ids)
    chosen=filters.get("chosen",[])
    if not isinstance(chosen,list) or len(chosen)>12:
        raise ValueError("Invalid selected positions")
    if chosen:
        query+=" AND p.position IN ("+",".join("?" for _ in chosen)+")"
        args.extend(chosen)
    return query,args


def activity(c, filters):
    query,args=selection(filters,c)
    from collections import Counter
    from postflop_context import contexts
    from popup_stats import ROSTER
    import json
    counts=Counter()
    for raw,players in c.execute("SELECT h.actions,"+ROSTER+query+" AND h.board!='[]'",args):
        try:
            roster={name: row for name,*row in json.loads(players)}
            for i,records in enumerate(contexts(raw,roster)):
                if i:
                    counts.update((i,r["kind"]) for r in records if r["actor"]=="Hero" and r["legal"])
        except (ValueError,TypeError,KeyError,IndexError):
            continue
    return {name: summarize({k:counts.get((i,k),0) for k in ("bets","raises","calls","checks","folds")})
            for i,name in enumerate(("Flop","Turn","River"),1)}



def summarize(n):
    ag=n["bets"]+n["raises"]
    calls=n["calls"]
    total=sum(n.values())
    return dict(aggressive=ag,calls=calls,actions=total,factor=ag/calls if calls else None,
                share=ag/total if total else None)


def detail(c, filters):
    name=filters.get("stat")
    if not isinstance(name,str) or not name or len(name)>80:
        raise ValueError("Invalid statistic")
    if filters.get("cbet_filter") is not None:
        from cbet_stats import register
        register(c)
    query,args=selection(filters,c)
    ledger = hero_ledger(c)
    # Broad matrices read the original deal text. Sequential access avoids
    # a random seek per hand in position/chronological index order.
    if ledger and query == STAGE_SCOPE:
        query = query.replace('hands h JOIN', 'hands h NOT INDEXED CROSS JOIN', 1)
    if name=="@sample":
        rows=c.execute("SELECT h.raw,1,1"+query,args)
    else:
        join = 'CROSS JOIN' if ledger else 'JOIN'
        query=query.replace(" WHERE h.stage",f" {join} stats s{ledger} ON s.hand_id=h.id AND s.name='Hero' WHERE h.stage",1)
        rows=c.execute("SELECT h.raw,s.hits,s.opps"+query+" AND s.stat=? AND s.opps>0", [*args,name])
    seen=hits=opps=known_hands=known_opps=known_hits=0
    classes={}
    for raw,h,o in rows:
        seen+=1
        hits+=h
        opps+=o
        start=raw.find("\nDealt to Hero [")+1
        m=DEALT.match(raw,start) or DEALT.search(raw)
        if not m or m[1]==m[2]:
            continue
        category=dealt_label(m[1],m[2])
        known_hands+=1
        known_opps+=o
        known_hits+=h
        point=classes.get(category)
        if point is None:
            point=classes[category]=dict(hits=0,opportunities=0,hands=0)
        point["hits"]+=h
        point["opportunities"]+=o
        point["hands"]+=1
    return dict(stat=name,classes=classes,seen=seen,hits=hits,opportunities=opps,known_hands=known_hands,
                known_opps=known_opps,known_hits=known_hits)

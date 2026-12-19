"""Read-only statistics on the canonical Hero/stage/filter scope."""
from explorer import scope


def selection(filters):
    query,args=scope(filters)
    chosen=filters.get("chosen",[])
    if not isinstance(chosen,list) or len(chosen)>12:
        raise ValueError("Invalid selected positions")
    if chosen:
        query+=" AND p.position IN ("+",".join("?" for _ in chosen)+")"
        args.extend(chosen)
    return query,args


def activity(c, filters):
    query,args=selection(filters)
    query=query.replace(" WHERE h.stage"," JOIN json_each(h.actions) a ON 1 WHERE h.stage",1)
    sql="""SELECT json_extract(a.value,'$[0]') st,json_extract(a.value,'$[2]') kind,count(*) n"""
    rows=c.execute(sql+query+""" AND json_extract(a.value,'$[1]')='Hero'
                   AND json_extract(a.value,'$[0]') BETWEEN 1 AND 3
                   GROUP BY st,kind""",args)
    counts={(r[0],r[1]):r[2] for r in rows}
    return {name: summarize({k:counts.get((i,k),0) for k in ("bets","raises","calls","checks","folds")})
            for i,name in enumerate(("Flop","Turn","River"),1)}


def summarize(n):
    ag=n["bets"]+n["raises"]
    calls=n["calls"]
    total=sum(n.values())
    return dict(aggressive=ag,calls=calls,actions=total,factor=ag/calls if calls else None,
                share=ag/total if total else None)

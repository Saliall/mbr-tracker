"""One stack partition and scope for tables, history and graph comparisons.

All amounts are hand-start chips / recorded BB. Role-bound effective depth is
min(Hero, unique matched opponent); ambiguity and absent data are unknown.
"""
from ev_coverage import sql as coverage_sql
from bisect import bisect_right
from collections import defaultdict
from functools import lru_cache
import json
from math import isfinite

from line_filters import decode, role_key, ROLES
from research_filters import POSITION
from popup_stats import result_case, with_wtsd
from performance_indexes import hero_ledger

DEFAULT_EDGES = (5,10,15,20,30,40)
OPPONENT_ROLES = ("sole", *[x for x in ROLES if x!="any"])
ROSTER = "(SELECT json_group_array(json_array(x.name,x.position,x.stack,x.paid,x.won,x.folded)) FROM players x WHERE x.hand_id=h.id)"


def validate_spec(spec):
    if not isinstance(spec,dict) or set(spec)-{"basis","edges","role","position","street"}:
        raise ValueError("Invalid stack analysis configuration")
    basis=spec.get("basis");edges=spec.get("edges")
    if basis not in ("hero","opponent") or not isinstance(edges,list) or not 1<=len(edges)<=12:
        raise ValueError("Invalid stack analysis configuration")
    if any(type(x) not in (int,float) or not 0<x<=10000 or not isfinite(x) for x in edges) or any(a>=b for a,b in zip(edges,edges[1:])):
        raise ValueError("Stack boundaries must be finite, positive and strictly increasing")
    if basis=="hero":
        if set(spec)-{"basis","edges"}:raise ValueError("Own stack has no opponent role")
    else:
        role=spec.get("role");position=spec.get("position","");street=spec.get("street",0)
        if not isinstance(role,str) or role not in OPPONENT_ROLES or not isinstance(position,str) or position not in POSITION|{""} or type(street) is not int or not 0<=street<=3:
            raise ValueError("Invalid stack opponent scope")
        if role=="aggressor" and street==0:raise ValueError("Postflop aggressor requires a postflop street")
    return spec


def band_expr(spec):
    validate_spec(spec)
    payload=json.dumps(spec,sort_keys=True,separators=(",",":"),allow_nan=False)
    if spec["basis"]=="hero":return "mbr_stack_own(?,p.stack,h.bb)",[payload]
    return "mbr_stack_role(?,h.actions,h.board,h.bb,"+ROSTER+")",[payload]


def bucket(value,bb,edges):
    if type(value) not in (int,float) or type(bb) not in (int,float) or not isfinite(value) or not isfinite(bb) or value<=0 or bb<=0:return -1
    return bisect_right(edges,value/bb)


def effective_bucket(spec,raw,board,bb,players):
    try:
        if not players:return -1
        roster={name: row for name,*row in json.loads(players)}
        # A missing role is excluded; multiple role actors remain an explicit
        # ambiguity. Unknown stack/position is not proof of no match.
        if spec["role"]=="sole":
            candidates=set(roster)-{"Hero"}
            if len(candidates)>1:return -3
        else:
            _,_,roles,_,_,_,_,_=decode(raw,board,bb or 1,players,allow_unknown_stack=True)
            candidates=roles[role_key(spec["role"],spec.get("street",0))]-{"Hero"}
            if spec["role"] in ("push","reply") and any(not row[1] for row in roster.values()):return -1
        position=spec.get("position")
        if position:
            if any(not roster[n][0] for n in candidates):return -1
            candidates={n for n in candidates if roster[n][0]==position}
        if not candidates:return -2
        if len(candidates)>1:return -3
        opponent=roster[next(iter(candidates))][1];hero=roster["Hero"][1]
        if not hero or not opponent or hero<=0 or opponent<=0:return -1
        return bucket(min(hero,opponent),bb,spec["edges"])
    except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError):return -1


def register(c):
    parsed=lru_cache(32)(json.loads)
    c.create_function("mbr_stack_own",3,lambda cfg,stack,bb:bucket(stack,bb,parsed(cfg)["edges"]),deterministic=True)
    c.create_function("mbr_stack_role",5,lambda cfg,actions,board,bb,players:effective_bucket(parsed(cfg),actions,board,bb,players),deterministic=True)


def filter_scope(q,args,selection):
    if selection is None:return q,args
    if not isinstance(selection,dict) or set(selection)!={"spec","cells"}:raise ValueError("Invalid stack selection")
    spec=validate_spec(selection["spec"]);cells=selection["cells"]
    if not isinstance(cells,list) or len(cells)>144:raise ValueError("Invalid stack selection")
    expr,bind=band_expr(spec);params=list(args)+bind
    if not cells:
        return (q,args) if spec["basis"]=="hero" else (q+f" AND {expr}!=-2",params)
    cross=None;unique=[]
    for cell in cells:
        if not isinstance(cell,dict) or set(cell) not in ({"band"},{"band","position"}):raise ValueError("Invalid stack cell")
        band=cell["band"]
        if type(band) is not int or not (band in (-3,-1) or 0<=band<=len(spec["edges"])):raise ValueError("Invalid stack band")
        is_cross="position" in cell
        if cross is not None and cross!=is_cross:raise ValueError("Mixed stack selection dimensions")
        cross=is_cross
        pos=cell.get("position","")
        if is_cross and (not isinstance(pos,str) or pos not in POSITION|{""}):raise ValueError("Invalid stack position")
        item=(band,pos) if cross else band
        if item not in unique:unique.append(item)
    if cross:
        q+=f" AND ({expr},coalesce(p.position,'')) IN (VALUES "+','.join('(?,?)' for _ in unique)+')'
        for band,pos in unique:params.extend((band,pos))
    else:
        q+=f" AND {expr} IN ("+','.join('?' for _ in unique)+')';params.extend(unique)
    return q,params


def totals(rows):
    n=sum(r['n'] for r in rows)
    def add(k):return sum(r[k] for r in rows) if n and all(r[k] is not None for r in rows) else None
    result=dict(n=n,net_bb=add('net_bb'),ev_bb=add('ev_bb'),showdown_bb=add('showdown_bb'),non_showdown_bb=add('non_showdown_bb'),unknown_bb=add('unknown_bb'),
                chips=add('chips'),ev=add('ev'),unresolved=sum(r['unresolved'] for r in rows),missing_numeric=sum(r['missing_numeric'] for r in rows),missing_status=sum(r['missing_status'] for r in rows),showdown_n=sum(r['showdown_n'] for r in rows),non_showdown_n=sum(r['non_showdown_n'] for r in rows),unknown_n=sum(r['unknown_n'] for r in rows))
    for output,source in (('rate','net_bb'),('adjusted','ev_bb'),('non_showdown_rate','non_showdown_bb')):
        result[output]=100*result[source]/n if n and result[source] is not None else None
    ledger=defaultdict(lambda:[0,0])
    for r in rows:
        for k,(h,o) in r['counts'].items():ledger[k][0]+=h;ledger[k][1]+=o
    result['counts']=dict(ledger);result['facts']={k:100*h/o for k,(h,o) in ledger.items() if o}
    return result


def report(c,q,args,request):
    if not isinstance(request,dict) or set(request)!={'spec','mode'} or request['mode'] not in ('stacks','cross'):
        raise ValueError('Invalid stack report')
    expr,bind=band_expr(request['spec']);pos="coalesce(p.position,'')" if request['mode']=='cross' else "''"
    validnet="count(net)=count(*) AND min(coalesce(bb,0))>0";validev="count(ev)=count(*) AND min(coalesce(bb,0))>0"
    sql=f"""WITH picked AS MATERIALIZED (SELECT h.id,{pos} pos,{expr} band,h.net,h.ev,h.bb,h.ev_status,{result_case()} bucket{with_wtsd(q)})
    SELECT 0,pos,band,count(*),CASE WHEN count(net)=count(*) THEN sum(net) END,
      CASE WHEN count(ev)=count(*) THEN sum(ev) END,
      CASE WHEN {validnet} THEN sum(1.0*net/bb) END,
      CASE WHEN {validev} THEN sum(1.0*ev/bb) END,
      CASE WHEN {validnet} THEN sum(CASE WHEN bucket='showdown' THEN 1.0*net/bb ELSE 0 END) END,
      CASE WHEN {validnet} THEN sum(CASE WHEN bucket='non_showdown' THEN 1.0*net/bb ELSE 0 END) END,
      CASE WHEN {validnet} THEN sum(CASE WHEN bucket='unknown' THEN 1.0*net/bb ELSE 0 END) END,
      sum({coverage_sql()[0]}),
      sum(bucket='showdown'),sum(bucket='non_showdown'),sum(bucket='unknown'),sum({coverage_sql()[1]}),sum({coverage_sql()[2]}) FROM picked GROUP BY pos,band
    UNION ALL SELECT 1,x.pos,x.band,s.stat,sum(s.hits),sum(s.opps),NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL
     FROM picked x CROSS JOIN stats s{hero_ledger(c)} ON s.hand_id=x.id AND s.name='Hero'
     GROUP BY x.pos,x.band,s.stat HAVING sum(s.opps)>0"""
    result={}
    keys=('n','chips','ev','net_bb','ev_bb','showdown_bb','non_showdown_bb','unknown_bb','unresolved','showdown_n','non_showdown_n','unknown_n','missing_numeric','missing_status')
    for kind,pos,band,*values in c.execute(sql,[*bind,*args]):
        if kind==0:result[pos,band]={'position':pos,'band':band,**dict(zip(keys,values)), 'counts':{},'facts':{}}
        else:result[pos,band]['counts'][values[0]]=[values[1],values[2]]
    excluded=sum(r["n"] for r in result.values() if r["band"]==-2)
    rows=[r for r in result.values() if r["band"]!=-2];total=totals(rows)
    for r in rows:
        for k,v in totals([r]).items():r[k]=v
        r['share']=100*r['n']/total['n'] if total['n'] else None
    return dict(rows=rows,total=total,all_hands=total["n"]+excluded,excluded=excluded)

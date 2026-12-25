"""Lazy tactical reports. Every frequency reads the existing opportunity ledger."""
from ev_coverage import sql as coverage_sql
from performance_indexes import hero_ledger
from research_filters import POSITION, STREETS, match, act

BANDS = {"under10": (None, 10), "mid10": (10, 20), "mid20": (20, 40), "over40": (40, None)}
BUCKETS = ("showdown", "non_showdown", "unknown")
SEATS = "(SELECT count(*) FROM players hp WHERE hp.hand_id=h.id)"


def band(column):
    return f"CASE WHEN {column}<10 THEN 'under10' WHEN {column}<20 THEN 'mid10' WHEN {column}<40 THEN 'mid20' WHEN {column}>=40 THEN 'over40' END"


def result_case(alias="w"):
    # Shared with Graphs. Missing/inconsistent histories are not classified as non-showdown.
    return f"""CASE WHEN {alias}.opps=1 AND {alias}.hits=1 AND p.folded=0 THEN 'showdown'
      WHEN {alias}.opps=1 AND {alias}.hits=0 THEN 'non_showdown'
      WHEN {alias}.opps IS NULL AND (p.folded=1 OR (p.folded=0 AND h.board='[]'
       AND NOT EXISTS (SELECT 1 FROM players other WHERE other.hand_id=h.id
                        AND other.name!='Hero' AND other.folded=0))) THEN 'non_showdown'
      ELSE 'unknown' END"""


def with_wtsd(query):
    return query.replace(" WHERE h.stage"," LEFT JOIN stats w ON w.hand_id=h.id AND w.name='Hero' AND w.stat='WTSD' WHERE h.stage",1)


# The first voluntary cold-open raiser (no limpers), and Hero's first decision
# thereafter. Folded players and forced posts don't alter the opportunity ledger.
FIRST = "(SELECT min(o.key) FROM json_each(h.actions) o WHERE "+act("o",0)+"=0 AND "+act("o",2)+"='raises')"
ACTOR = f"json_extract(h.actions,'$['||{FIRST}||'][1]')"
OPENER = f"(SELECT op.position FROM players op WHERE op.hand_id=h.id AND op.name={ACTOR})"
RESPONSE = (f"(SELECT min(rx.key) FROM json_each(h.actions) rx WHERE rx.key>{FIRST} AND {act('rx',0)}=0 "
            f"AND {act('rx',1)}='Hero' AND {act('rx',2)} IN ('folds','calls','raises','checks'))")
OPEN_TARGET = (f"(json_extract(h.actions,'$['||{FIRST}||'][3]') + coalesce((SELECT sum({act('ps',3)}) FROM json_each(h.actions) ps "
               f"WHERE ps.key<{FIRST} AND {act('ps',1)}={ACTOR} AND {act('ps',2)} IN ('small blind','big blind')),0))")

ROSTER = "(SELECT json_group_array(json_array(x.name,x.position,x.stack,x.paid,x.won,x.folded)) FROM players x WHERE x.hand_id=h.id)"
PUSHER = "mbr_direct_shove(h.actions,"+ROSTER+",h.bb,'position')"
PUSH_DEPTH = "mbr_direct_shove(h.actions,"+ROSTER+",h.bb,'depth')"
DIRECT_SAMPLE = "EXISTS (SELECT 1 FROM stats ds WHERE ds.hand_id=h.id AND ds.name='Hero' AND ds.stat='Fold direct push' AND ds.opps>0)"
# For these incidence metrics the relevant raise count is fixed. Select a
# prefix, never the final aggressor of the hand. Initial opener remains a
# separate axis and does not imply a direct response.
AGGRESSOR = "mbr_preflop_aggressor(h.actions,"+ROSTER+",s.stat)"


def contextual(query,args,f):
    if not f:
        return query,args
    if not isinstance(f,dict) or set(f)-{"position","depth","seats","opener","sizing","direct","blind","pot","relative","street","holding","result","pusher","push_depth","aggressor","context_stat"}:
        raise ValueError("Invalid popup filter")
    args=list(args)
    conditions=[]
    pos=f.get("position")
    if pos:
        if not isinstance(pos,str) or (pos not in POSITION and pos!="unknown"): raise ValueError("Invalid popup position")
        if pos=="unknown": conditions.append("coalesce(p.position,'')=''")
        else: conditions.append("p.position=?");args.append(pos)
    if f.get("blind") is True: conditions.append("p.position IN ('BB','SB','BTN/SB')")
    if size:=f.get("seats"):
        if type(size) not in (str,int) or str(size) not in tuple(map(str,range(2,10))):
            raise ValueError("Invalid popup seats")
        conditions.append(SEATS+"=?");args.append(int(size))
    if depth:=f.get("depth"):
        if not isinstance(depth,str) or (depth not in BANDS and depth!="unknown"): raise ValueError("Invalid popup stack band")
        if depth=="unknown": conditions.append("p.effective_bb IS NULL")
        else: conditions.append(band("p.effective_bb")+"=?");args.append(depth)
    opener,sizing=f.get("opener"),f.get("sizing")
    if sizing or f.get("direct") is True:
        conditions.extend([ACTOR+"!='Hero'", f"{RESPONSE} IS NOT NULL",
            f"NOT EXISTS (SELECT 1 FROM json_each(h.actions) cp WHERE {act('cp',0)}=0 AND {act('cp',2)}='calls' AND cp.key<{FIRST})",
            f"NOT EXISTS (SELECT 1 FROM json_each(h.actions) rp WHERE {act('rp',0)}=0 AND {act('rp',2)}='raises' "
            f"AND rp.key>{FIRST} AND rp.key<{RESPONSE})"])
        if f.get("direct") is True:
            conditions.append(f"NOT EXISTS (SELECT 1 FROM json_each(h.actions) cc WHERE {act('cc',0)}=0 AND {act('cc',2)}='calls' "
                              f"AND cc.key>{FIRST} AND cc.key<{RESPONSE})")
        if sizing:
            ops={"small":"<=2.25","medium":">2.25 AND 1.0*"+OPEN_TARGET+"/h.bb<=3","large":">3"}
            if not isinstance(sizing,str) or sizing not in ops: raise ValueError("Invalid opening size")
            conditions.extend(["h.bb>0","1.0*"+OPEN_TARGET+"/h.bb"+ops[sizing]])
    if opener and opener!="any":
        if not isinstance(opener,str) or (opener not in POSITION and opener!="unknown"): raise ValueError("Invalid opener position")
        if opener=="unknown": conditions.append("coalesce("+OPENER+",'')=''")
        else: conditions.append(OPENER+"=?");args.append(opener)
    if f.get("pusher") or f.get("push_depth"):conditions.append(DIRECT_SAMPLE)
    for key,expr,values in (("pusher",PUSHER,POSITION),("push_depth",band(PUSH_DEPTH),BANDS)):
        if value:=f.get(key):
            if not isinstance(value,str) or value not in {*values,"unknown"}:raise ValueError("Invalid shove context")
            if value=="unknown":conditions.append(f"coalesce({expr},'')=''")
            else:conditions.append(expr+"=?");args.append(value)
    if value:=f.get("aggressor"):
        stat=f.get("context_stat")
        if not isinstance(value,str) or value not in POSITION|{"unknown"} or not isinstance(stat,str):
            raise ValueError("Invalid decision aggressor context")
        conditions.append("coalesce(mbr_preflop_aggressor(h.actions,"+ROSTER+",?),'unknown')=?")
        args.extend([stat,value])
    if value:=f.get("result"):
        if value not in BUCKETS: raise ValueError("Invalid result category")
        x=result_case("pw")
        conditions.append(f"(SELECT {x} FROM (SELECT 1) LEFT JOIN stats pw ON pw.hand_id=h.id "
                          "AND pw.name='Hero' AND pw.stat='WTSD')=?")
        args.append(value)
    query+="".join(" AND "+s for s in conditions)
    street=f.get("street")
    if street and (not isinstance(street,str) or street not in STREETS): raise ValueError("Invalid popup street")
    return match(query,args,{"pots":f.get("pot"),"relative":f.get("relative"),
                             "post_street":street if f.get("relative") else None,
                             "holding":[f["holding"]] if f.get("holding") else None})


def axis(f):
    dim=f.get("popup_group","position")
    mapping={"position":"p.position","seats":SEATS,"depth":band("p.effective_bb"),
             "opener":OPENER,"pusher":PUSHER,"push_depth":band(PUSH_DEPTH),"total":"'total'"}
    if not isinstance(dim,str) or dim not in mapping: raise ValueError("Invalid popup breakdown")
    return mapping[dim]


def frequencies(c,q,args,f):
    fields=f["popup_stats"]
    if not isinstance(fields,list) or not fields or len(fields)>24 or any(not isinstance(s,str) or not 1<=len(s)<=80 for s in fields):
        raise ValueError("Invalid popup statistics")
    if f.get("popup_group")=="aggressor":
        select=q.replace(" WHERE h.stage",f" CROSS JOIN stats s{hero_ledger(c)} ON s.hand_id=h.id AND s.name='Hero' WHERE h.stage",1)
        slots=",".join("?" for _ in fields)
        sql=f"WITH picked AS MATERIALIZED (SELECT {AGGRESSOR} g,s.stat,s.hits,s.opps,h.id"+select+f" AND s.stat IN ({slots}) AND s.opps>0) SELECT g,stat,sum(hits),sum(opps),count(DISTINCT id) FROM picked GROUP BY g,stat UNION ALL SELECT g,NULL,0,0,count(DISTINCT id) FROM picked GROUP BY g"
        rows={}
        total={}
        for g,stat,hits,opps,n in c.execute(sql,[*args,*fields]):
            group=rows.setdefault(str(g or "unknown"),dict(hands=0,stats={}))
            if stat is None:
                group["hands"]=n;continue
            group["stats"][stat]=[hits,opps]
            pair=total.setdefault(stat,[0,0]);pair[0]+=hits;pair[1]+=opps
        rows["total"]=dict(hands=c.execute("SELECT count(*)"+q,args).fetchone()[0],stats=total)
        return dict(rows=rows)
    dim=axis(f)
    if f.get("popup_group") in ("pusher","push_depth"):
        q+=" AND "+DIRECT_SAMPLE
    if f.get("popup_group")=="opener":
        # The opener expression has expensive correlated JSON. When the scope
        # has already eliminated most hands, the small join wins over materialization.
        rows={str(g or "unknown"):dict(hands=n,stats={}) for g,n in c.execute("SELECT "+dim+" g,count(*)"+q+" GROUP BY g",args)}
        select=q.replace(" WHERE h.stage",f" CROSS JOIN stats s{hero_ledger(c)} ON s.hand_id=h.id AND s.name='Hero' WHERE h.stage",1)
        sql=("SELECT "+dim+" g,s.stat,sum(s.hits),sum(s.opps)"+select+" AND s.stat IN ("+
             ",".join("?" for _ in fields)+") GROUP BY g,s.stat HAVING sum(s.opps)>0")
        for g,s,h,o in c.execute(sql,[*args,*fields]):
            rows[str(g or "unknown")]["stats"][s]=[h,o]
        return dict(rows=rows)
    # Seats/opener and complex predicates must be evaluated once per hand,
    # not a second time for every matching row of the opportunity ledger.
    slots=",".join("?" for _ in fields)
    sql=f"""WITH picked AS MATERIALIZED (SELECT h.id,{dim} g{q})
      SELECT g,NULL,0,count(*) FROM picked GROUP BY g
      UNION ALL
      SELECT x.g,s.stat,sum(s.hits),sum(s.opps)
      FROM picked x CROSS JOIN stats s{hero_ledger(c)} ON s.hand_id=x.id AND s.name='Hero'
      WHERE s.stat IN ({slots})
      GROUP BY x.g,s.stat HAVING sum(s.opps)>0"""
    rows={}
    for g,s,h,o in c.execute(sql,[*args,*fields]):
        key=str(g or "unknown")
        if s is None:
            rows[key]=dict(hands=o,stats={})
        else:
            rows[key]["stats"][s]=[h,o]
    return dict(rows=rows)


def results(c,q,args,f):
    dim=axis(f)
    def subtotal(bucket):
        # NULL in a nonempty bucket means unknown chips, not a zero contribution.
        return (f"CASE WHEN count(*) FILTER (WHERE bucket='{bucket}')="
                f"count(net) FILTER (WHERE bucket='{bucket}') "
                f"THEN sum(net) FILTER (WHERE bucket='{bucket}') END")
    sql=f"""WITH picked AS (SELECT {dim} g,{result_case()} bucket,h.net,h.ev,h.bb,h.ev_status{with_wtsd(q)})
     SELECT g,count(*) hands, CASE WHEN count(net)=count(*) THEN sum(net) END net,
     CASE WHEN count(net)=count(*) AND min(coalesce(bb,0))>0 THEN 100*avg(1.0*net/bb) END bb100,
     CASE WHEN count(ev)=count(*) AND min(coalesce(bb,0))>0
                AND sum({coverage_sql()[0]})=0
           THEN 100*avg(1.0*ev/bb) END evbb100,
     {subtotal('showdown')} showdown,
     {subtotal('non_showdown')} non_showdown,
     {subtotal('unknown')} unknown,
     sum(bucket='showdown') showdown_hands, sum(bucket='non_showdown') non_showdown_hands,
     sum(bucket='unknown') unknown_hands,sum({coverage_sql()[0]}) unresolved,sum({coverage_sql()[1]}) missing_numeric,sum({coverage_sql()[2]}) missing_status FROM picked GROUP BY g"""
    return dict(rows={str(r["g"] or "unknown"):dict(r) for r in c.execute(sql,args)})

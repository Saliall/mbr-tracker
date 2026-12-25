"""Private, database-bound experimental tracking. Only archived opportunities."""
from datetime import datetime, timedelta
from math import isfinite, sqrt
from collections import defaultdict
import json
from uuid import uuid4

import store
from night_stats import selection
from cbet_stats import options, prefilter, FACTS, facts, matches, register as register_cbet
from popup_stats import DIRECT_SAMPLE

FORMAT = 1
# A frozen baseline contains aggregates, not recoverable historic membership.
# The audited CBet/selection/stage definitions may invalidate that membership.
SEMANTIC = "commercial-audit-v9"
DATE = "%Y/%m/%d %H:%M:%S"
KEYS = {"stage","position","min_bb","max_bb","buyin","date_from","date_to","level","bb_from","bb_to","research",
        "seats","chosen","profile_depth","popup_scope","stack_filter","cbet_filter","leak_direct_sample"}


def timestamp(value, *, day=False):
    if not isinstance(value,str):
        raise ValueError("Invalid tracking date")
    try:
        return datetime.strptime(value,"%Y-%m-%d" if day else DATE)
    except ValueError:
        raise ValueError("Invalid tracking date") from None


def boundary(c, now):
    # PokerCraft timestamps have no explicit offset. Use the same local
    # wall-clock convention as the archive, never the import timestamp.
    actual=now().strftime(DATE)
    latest=c.execute("SELECT max(played) FROM hands WHERE length(played)=19").fetchone()[0]
    return max(actual,latest) if latest else actual


def window_scope(q,args,f):
    """Reuse exact same stage/period/last-N population for results and replay."""
    if f.get("leak_direct_sample") is True:
        q+=" AND "+DIRECT_SAMPLE
    w=f.get("leak_window")
    if w is None:return q,args
    if not isinstance(w,dict) or set(w)-{"after","through","from","to","last"}:
        raise ValueError("Invalid tracking window")
    args=list(args)
    conditions=[];params=[]
    for key,op in (("after",">"),("through","<="),("from",">="),("to","<")):
        v=w.get(key)
        if v:
            timestamp(v)
            conditions.append("played"+op+"?")
            params.append(v)
    tail="".join(" AND "+x for x in conditions)
    # Omit undated/malformed records rather than manufacture a date.
    q+=" AND length(h.played)=19"
    if w.get("last") is not None:
        n=w["last"]
        if type(n) is not int or n not in (5000,10000,20000):raise ValueError("Invalid tracking length")
        q+=" AND h.id IN (SELECT id FROM hands WHERE stage=? AND length(played)=19"+tail+" ORDER BY played DESC,id DESC LIMIT ?)"
        args.extend([f["stage"],*params,n])
    else:
        q+="".join(" AND h."+x for x in conditions);args.extend(params)
    return q,args


def normalize_source(source):
    if not isinstance(source,dict) or set(source)-{"stat","query","expected","derived","row"}:
        raise ValueError("Invalid tracked statistic")
    stat=source.get("stat");query=source.get("query");expected=source.get("expected")
    if not isinstance(stat,str) or not 1<=len(stat)<=80 or stat.startswith("@") or not isinstance(query,dict) or set(query)-KEYS or query.get("stage") not in ("rush","final"):
        raise ValueError("Invalid tracked statistic")
    if not isinstance(expected,list) or len(expected)!=2 or any(type(x) is not int or x<0 for x in expected) or expected[0]>expected[1]:
        raise ValueError("Invalid tracked counts")
    from blind_filter import posted_bounds
    posted_bounds(query.get("bb_from"),query.get("bb_to"))
    derived=source.get("derived")
    if derived is not None:
        if not isinstance(derived,dict) or set(derived)!={"spec","metric","band"}:
            raise ValueError("Invalid continuation target")
        spec=options(derived["spec"])
        mode=spec["mode"];metric=derived["metric"];band=derived["band"]
        if stat!=f"continuation.{mode}.{metric}" or metric not in ("frequency","distribution","fold","call","raise") or metric in ("frequency","distribution") and mode!="hero":
            raise ValueError("Invalid continuation target")
        options({**spec,"band":band},True)
        if metric=="frequency" and band!="total":raise ValueError("Invalid continuation frequency")
    elif stat.startswith("continuation."):raise ValueError("Missing continuation context")
    # JSON serialization is a bounded, stable immutable copy, never SQL text.
    encoded=json.dumps(source,ensure_ascii=False,allow_nan=False)
    if len(encoded)>50000:raise ValueError("Tracking context is too large")
    return json.loads(encoded)


def totals(h=0,o=0,hands=0,eligible=0):
    return dict(hits=h,opps=o,hands=hands,eligible_hands=eligible,value=100*h/o if o else None)


def derived_rules(derived):
    spec=derived["spec"];metric=derived["metric"];band=derived["band"]
    if metric=="frequency":
        numerator={**spec,"band":"total","reaction":"bet"}
        denominator={**spec,"band":"total","reaction":"sample"}
    elif metric=="distribution":
        numerator={**spec,"band":band,"reaction":"bet"}
        denominator={**spec,"band":"total","reaction":"bet"}
    else:
        numerator={**spec,"band":band,"reaction":metric}
        denominator={**spec,"band":band,"reaction":"response"}
    return numerator,denominator


def counts(c,source,query,*,interval=None):
    if query.get("cbet_filter"):register_cbet(c)
    q,args=selection(query)
    stat=source["stat"]
    grouping="substr(h.played,1,7)" if interval=="month" else "substr(h.played,1,10)" if interval else "''"
    if not source.get("derived"):
        join=q.replace(" WHERE h.stage"," LEFT JOIN stats s ON s.hand_id=h.id AND s.name='Hero' AND s.stat=? WHERE h.stage",1)
        rows=c.execute("SELECT "+grouping+" d,coalesce(sum(s.hits),0),coalesce(sum(s.opps),0),count(*),coalesce(sum(s.opps>0),0)"+join+" GROUP BY d ORDER BY d",[stat,*args]).fetchall()
        points=[dict(date=d,**totals(h,o,n,e)) for d,h,o,n,e in rows]
    else:
        spec=source["derived"]["spec"];nr,dr=derived_rules(source["derived"])
        # The canonical continuation projection and matches() supply the
        # exact event predicates. Only their counts are accumulated here.
        buckets={d:[0,0,n,0] for d,n in c.execute("SELECT "+grouping+" d,count(*)"+q+" GROUP BY d",args)}
        pq,pa=prefilter(q,args,spec)
        for d,*data in c.execute("SELECT "+grouping+","+FACTS+pq,pa):
            try:records=facts(*data)
            except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,StopIteration):continue
            o=sum(matches(r,dr) for r in records)
            h=sum(matches(r,nr) for r in records)
            row=buckets[d];row[0]+=h;row[1]+=o;row[3]+=bool(o)
        points=[dict(date=d,**totals(*a)) for d,a in sorted(buckets.items())]
    summed=totals(*(sum(r[k] for r in points) for k in ("hits","opps","hands","eligible_hands")))
    return summed,points


def base_query(source,cutoff):
    return {**source["query"],"leak_window":{"through":cutoff}}


def permanent(source):
    return {k:v for k,v in source["query"].items() if k not in ("date_from","date_to")}


def config(value):
    if not isinstance(value,dict) or set(value)-{"name","comment","direction","target","low","high","pinned"}:
        raise ValueError("Invalid goal settings")
    name=value.get("name","").strip() if isinstance(value.get("name"),str) else ""
    comment=value.get("comment","")
    direction=value.get("direction","observe")
    if not name or len(name)>120 or not isinstance(comment,str) or len(comment)>2000 or direction not in ("observe","increase","decrease","range") or type(value.get("pinned",False)) is not bool:
        raise ValueError("Invalid goal settings")
    def percent(k):
        n=value.get(k)
        if type(n) not in (int,float) or not isfinite(n) or not 0<=n<=100:
            raise ValueError("Target must be between 0 and 100")
        return n
    result=dict(name=name,comment=comment,direction=direction,pinned=value.get("pinned",False),target=None,low=None,high=None)
    if direction in ("increase","decrease"):result["target"]=percent("target")
    if direction=="range":
        result["low"],result["high"]=percent("low"),percent("high")
        if result["low"]>result["high"]:raise ValueError("Invalid target range")
    return result


def ensure(catalog):
    catalog.execute("""CREATE TABLE IF NOT EXISTS leak_goals(
      id TEXT PRIMARY KEY, database_id INTEGER NOT NULL, database_path TEXT NOT NULL,
      format INTEGER NOT NULL, semantic TEXT NOT NULL, analysis INTEGER NOT NULL,
      source TEXT NOT NULL, baseline TEXT NOT NULL, cutoff TEXT NOT NULL,
      created_at TEXT NOT NULL, settings TEXT NOT NULL, archived_at TEXT)""")
    catalog.execute("CREATE INDEX IF NOT EXISTS leak_goals_database ON leak_goals(database_id,database_path)")


def goal_row(row):
    d=dict(row)
    for k in ("source","baseline","settings"):d[k]=json.loads(d[k])
    d.update(d.pop("settings"))
    d.pop("database_path")
    d["compatible"]=d["format"]==FORMAT and d["semantic"]==SEMANTIC and d["analysis"]==store.ANALYSIS_VERSION
    return d


def get(catalog,db,ident):
    row=catalog.execute("SELECT * FROM leak_goals WHERE id=? AND database_id=? AND database_path=?",(ident,db["id"],db["path"])).fetchone()
    if not row:raise ValueError("Tracking goal not found in this database")
    return goal_row(row)


def preview(c,source,now):
    cutoff=boundary(c,now)
    baseline,_=counts(c,source,base_query(source,cutoff))
    if [baseline["hits"],baseline["opps"]]!=source["expected"]:
        raise ValueError("Statistic changed; reopen the source cell")
    return dict(cutoff=cutoff,baseline=baseline,created_at=now().strftime(DATE),analysis=store.ANALYSIS_VERSION,semantic=SEMANTIC,format=FORMAT)


def tracking_window(goal,request):
    w={"after":goal["cutoff"]}
    if goal["archived_at"]:w["through"]=goal["archived_at"]
    mode=request.get("mode","since")
    if mode in ("5000","10000","20000"):w["last"]=int(mode)
    elif mode=="custom":
        a=timestamp(request.get("date_from"),day=True);b=timestamp(request.get("date_to"),day=True)
        if a>b:raise ValueError("Invalid tracking period")
        w["from"]=a.strftime(DATE);w["to"]=(b+timedelta(days=1)).strftime(DATE)
    elif mode!="since":raise ValueError("Invalid tracking period")
    return w


def information(b,c):
    if not b["opps"] or not c["opps"]:return {"level":"none","variation":None}
    # Smoothed per-opportunity variability scale, descriptive only. Hands
    # and decisions are not independent; this is NOT a significance test.
    def noise(x):
        p=(x["hits"]+.5)/(x["opps"]+1)
        return p*(1-p)/(x["opps"]+1)
    scale=100*sqrt(noise(b)+noise(c))
    change=abs(c["value"]-b["value"])
    event_mass=min(b["hits"]+.5,b["opps"]-b["hits"]+.5,c["hits"]+.5,c["opps"]-c["hits"]+.5)
    change_events=change*min(b["opps"],c["opps"])/100
    level=("quiet" if change<scale and event_mass>=10 else
           "limited" if change<scale or change_events<1 else
           "early" if change<2*scale or change_events<5 or (event_mass<2 and change_events<10) else "clearer")
    return dict(level=level,variation=scale)


def detail(c,goal,request,*,summary=False):
    if not goal["compatible"]:
        return {**goal,"incompatible":True}
    w=tracking_window(goal,request)
    query={**permanent(goal["source"]),"leak_window":w}
    interval=request.get("interval","day")
    if interval not in ("day","month"):raise ValueError("Invalid chart interval")
    current,points=counts(c,goal["source"],query,interval=None if summary else interval)
    base=goal["baseline"]
    result={**goal,"current":current,"delta":current["value"]-base["value"] if current["value"] is not None and base["value"] is not None else None,"information":information(base,current)}
    if summary:return result
    # Bounds are those of the selected stage's N or time slice, before the
    # permanent game predicates. Count relevant opportunities separately.
    q,args=window_scope(" FROM hands h WHERE h.stage=?",[query["stage"]],{"stage":query["stage"],"leak_window":w})
    n,first,last=c.execute("SELECT count(*),min(played),max(played)"+q,args).fetchone()
    history=dict(query)
    if derived:=goal["source"].get("derived"):history["cbet_filter"]=derived_rules(derived)[1]
    else:history.update(stat=goal["source"]["stat"],hits=False)
    return dict(result,points=points,window=dict(n=n,first=first,last=last),history=history)


def command(c,catalog,db,request,*,now=datetime.now,cache=None,cancelled=lambda:False):
    if not isinstance(request,dict) or request.get("database_id")!=db["id"]:
        raise ValueError("Tracking database changed")
    ensure(catalog)
    action=request.get("action")
    def goals():
        return [goal_row(r) for r in catalog.execute("SELECT * FROM leak_goals WHERE database_id=? AND database_path=? ORDER BY created_at DESC,id",(db["id"],db["path"]))]
    if action=="list":return goals()
    if action in ("preview","create"):
        source=normalize_source(request.get("source"))
        if action=="preview":return preview(c,source,now)
        saved=request.get("preview")
        if not isinstance(saved,dict) or saved.get("format")!=FORMAT or saved.get("semantic")!=SEMANTIC or saved.get("analysis")!=store.ANALYSIS_VERSION:
            raise ValueError("Invalid baseline preview")
        cutoff=saved.get("cutoff");timestamp(cutoff)
        cutoff=max(cutoff,boundary(c,now))
        baseline,_=counts(c,source,base_query(source,cutoff))
        if baseline!=saved.get("baseline") or [baseline["hits"],baseline["opps"]]!=source["expected"]:
            raise ValueError("Statistic changed; reopen the source cell")
        settings=config(request.get("config"));ident=uuid4().hex;created=now().strftime(DATE)
        catalog.execute("INSERT INTO leak_goals VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)",(ident,db["id"],db["path"],FORMAT,SEMANTIC,store.ANALYSIS_VERSION,json.dumps(source),json.dumps(baseline),cutoff,created,json.dumps(settings)))
        return get(catalog,db,ident)
    if action=="pinned":
        pinned=[g for g in goals() if g["pinned"] and not g["archived_at"]]
        start=request.get("offset",0)
        if type(start) is not int or start<0:raise ValueError("Invalid pinned page")
        rows=[]
        for g in pinned[start:start+4]:
            read=lambda g=g:detail(c,g,{"mode":"since"},summary=True)
            rows.append(cache.get(db["path"],"leak_summary",g,read,cancelled) if cache else read())
        return dict(total=len(pinned),rows=rows)
    g=get(catalog,db,request.get("id"));ident=g["id"]
    if action=="detail":
        read=lambda:detail(c,g,request)
        return cache.get(db["path"],"leak_detail",{"goal":g,"request":request},read,cancelled) if cache else read()
    if action=="edit":
        catalog.execute("UPDATE leak_goals SET settings=? WHERE id=?",(json.dumps(config(request.get("config"))),ident))
    elif action=="archive":
        catalog.execute("UPDATE leak_goals SET archived_at=coalesce(archived_at,?) WHERE id=?",(boundary(c,now),ident))
    elif action=="restore":
        catalog.execute("UPDATE leak_goals SET archived_at=NULL WHERE id=?",(ident,))
    elif action=="delete":
        catalog.execute("DELETE FROM leak_goals WHERE id=?",(ident,));return True
    else:raise ValueError("Unknown tracking action")
    return get(catalog,db,ident)

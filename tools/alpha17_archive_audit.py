"""Aggregate-only regression and projection vs unindexed event scan.

Run on a private copied database. Emits no names, raw histories or hand IDs.
"""
import argparse,json,hashlib
from pathlib import Path
from contextlib import closing
from collections import Counter
import store
from explorer import explore,scope
from night_stats import detail

def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,default=list).encode()).hexdigest()

def inspect(db,candidate):
    out={}
    with closing(store.connect(db,migrate=False)) as c:
        out["integrity"]=c.execute("pragma quick_check").fetchone()[0]
        out["stages"]=dict(c.execute("select stage,count(*) from hands group by stage"))
        out["digests"]={}
        for table in ("hands","players","stats","final_context","partial_tournaments","pokercraft_finishes"):
            h=hashlib.sha256()
            for row in c.execute("select * from "+table+" order by "+",".join(str(i+1) for i in range(len(c.execute("select * from "+table+" limit 0").description)))):
                h.update(json.dumps(tuple(row),ensure_ascii=False,separators=(",",":")).encode())
            out["digests"][table]=h.hexdigest()
        out["ledger"]={}
        for stage in ("rush","final"):
            f=dict(stage=stage)
            for k,query in [("profile",dict(f,profile_only=True)),("graph",dict(f,graph_only=True,breakdown=True)),("popup",dict(f,popup_stats=["RFI","Flop cbet","Fold vs flop cbet","WTSD"],popup_group="position")),("stacks",dict(f,stack_report=dict(spec=dict(basis="hero",edges=[5,10,20,40]),mode="cross")))]:
                out["digests"][stage+"_"+k]=digest(explore(c,query))
            out["digests"][stage+"_matrix"]=digest(detail(c,dict(f,stat="Flop cbet")))
            out["ledger"][stage]={r[0]:[r[1],r[2]] for r in c.execute("select s.stat,sum(s.hits),sum(s.opps) from stats s join hands h on h.id=s.hand_id where h.stage=? and s.name='Hero' group by s.stat",(stage,))}
        if candidate:
            from cbet_stats import FACTS,facts,MODES,BANDS,eligible,matches
            out["projection"]={}
            for stage in ("rush","final"):
                q,args=scope(dict(stage=stage));truth=Counter();errors=0
                events=[]
                for row in c.execute("SELECT "+FACTS+q+" AND h.board!='[]'",args):
                    try:events.append(facts(*row))
                    except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,StopIteration):errors+=1
                assert not errors,errors
                for m in MODES:
                    for st in (1,2,3):
                        spec=dict(mode=m,street=st)
                        report=explore(c,dict(stage=stage,cbet_analysis=spec))["rows"]
                        for group in ("total",*BANDS):
                            test=dict(spec,band=group)
                            evs=[r for hand in events for r in hand if eligible(r,test)]
                            h=sum(any(matches(r,test) for r in hand) for hand in events)
                            truth[group]=len(evs)
                            row=report[group]
                            assert row["hands"]==h
                            assert row["responses"]==sum(r["kind"]=="response" for r in evs)
                            for reaction in ("fold","call","raise"):
                                assert row[reaction]==sum(r["kind"]=="response" and r["action"]==reaction for r in evs)
                                assert row["outcomes"][reaction]["hands"]==sum(any(matches(r,dict(test,reaction=reaction)) for r in hand) for hand in events)
                            assert row["responses"]==sum(row[a] for a in ("fold","call","raise"))
                            if m=="hero":assert row["opportunities"]==sum(r["kind"]=="opportunity" for r in evs)
                        v=report["total"]
                        out["projection"][f"{stage}/{m}/{st}"]={k:v[k] for k in ("hands","opportunities","bets","responses","fold","call","raise")}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("db",type=Path);p.add_argument("out",type=Path);p.add_argument("--candidate",action="store_true");a=p.parse_args()
    o=inspect(a.db,a.candidate);a.out.write_text(json.dumps(o,indent=2));print(o["stages"],len(o["digests"]),len(o.get("projection",{})),flush=True)

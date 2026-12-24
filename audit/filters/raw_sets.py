"""Read-only input/output differential. No HH payload, IDs, player or tournament names are printed.

Run from repository root: python audit/filters/raw_sets.py private-hands.zip imported.sqlite3
--focused: fewer indexed/representative predicates for a large archive. Small-control
pass uses all 169 starting hand cells and 5 x 3 x 5 pot/street/verb combinations.
Reference side uses only the Python standard library and original ZIP(s), not tracker modules.
"""
import argparse
import collections
import io
import itertools
import json
from pathlib import Path
import re
import sqlite3
import sys
import zipfile

RANK = "23456789TJQKA"
VERBS = ("checks", "folds", "calls", "bets", "raises")


def archives(path):
    with zipfile.ZipFile(path) as source:
        for name in source.namelist():
            if name.lower().endswith(".zip"):
                yield from archives(io.BytesIO(source.read(name)))
            elif name.lower().endswith(".txt"):
                data = source.read(name).decode("utf-8-sig").replace("\r", "")
                for h in re.split(r"(?m)(?=^Poker Hand #)", data):
                    if h.startswith("Poker Hand #"):
                        yield h


def money(s):
    return int(s.replace(",", ""))


def original(raw):
    text = raw.split("*** SUMMARY ***")[0]
    h = re.match(r"Poker Hand #(\w+): Tournament #(\d+),.*?\$([\d.,]+) Hold'em.*?Level\s*(\d+)\(([\d,]+)/([\d,]+)\(([\d,]+)\)\) - ([\d/: ]+)", text)
    i, tour, buy, lvl, sb, bb, ante, date = h.groups()
    mt = re.search(r" (\d+)-max Seat #(\d+) is the button", text)
    seats = {n:(int(k), money(v)) for k,n,v in re.findall(r"(?m)^Seat (\d+): (.+) \(([\d,]+) in chips\)$",text)}
    cards = re.search(r"(?m)^Dealt to Hero \[([^\]]+)\]", text)
    cards = cards.group(1).split() if cards else []
    cls = None
    if len(cards)==2:
        a,b = sorted((c[0] for c in cards),key=RANK.index,reverse=True)
        cls = a+b+("" if a==b else "s" if cards[0][1]==cards[1][1] else "o")
    verbs = collections.defaultdict(list)
    paid = collections.Counter()
    livebet = collections.Counter()
    won = collections.Counter()
    deadante = collections.Counter()
    folded = set()
    eligible = collections.defaultdict(set)
    allin = False
    returned_ante = False
    st = -1
    phase = ("HOLE CARDS", "FLOP", "TURN", "RIVER")
    for line in text.splitlines()[2:]:
        marker = next((idx for idx,s in enumerate(phase) if line.startswith("*** "+s+" ***")),None)
        if marker is not None:
            st = marker
            if st:
                livebet.clear()
            eligible[st] = set(seats)-folded
            continue
        if m:=re.match(r"(.+) collected ([\d,]+) from pot",line):
            won[m[1]]+=money(m[2]); continue
        if m:=re.match(r"Uncalled bet \(([\d,]+)\) returned to (.+)",line):
            n=m[2]; value=money(m[1])
            # An excess ante is dead money, not a live bet. A nominal call
            # later may be printed in this specific forced HU settlement.
            other=[a for a in seats if a!=n]
            is_ante=(st==0 and not verbs[0] and len(other)==1
                     and seats[other[0]][1]==deadante[other[0]]
                     and value==deadante[n]-deadante[other[0]] and value!=livebet[n])
            paid[n]-=value
            if is_ante:
                deadante[n]-=value;returned_ante=True
            else:
                livebet[n]-=value
            continue
        if ": " not in line: continue
        n,a=line.split(": ",1)
        if n not in seats: continue
        if m:=re.match(r"posts (the ante|small blind|big blind) ([\d,]+)",a):
            value=money(m[2]);paid[n]+=value
            if m[1]=="the ante": deadante[n]+=value
            else: livebet[n]+=value
            allin |= paid[n]==seats[n][1] and value>0
            continue
        v=a.split(" ",1)[0]
        if v not in VERBS: continue
        if v=="raises":
            value=money(re.search(r" to ([\d,]+)",a)[1])-livebet[n]
        elif v in ("bets","calls"):
            value=money(a.split()[1])
        else: value=0
        paid[n]+=value
        livebet[n]+=value
        allin |= value>0 and paid[n]==seats[n][1]
        if v=="folds":folded.add(n)
        verbs[st].append((n,v))
    depth=min(seats["Hero"][1],max(stack for n,(_,stack) in seats.items() if n!="Hero"))/money(bb)
    return dict(id=i, tour=tour, size=int(mt[1]), btn=int(mt[2]), n=len(seats), seats=seats,
                bb=money(bb), depth=depth, lvl=int(lvl), buy=float(buy.replace(",",".")),
                date=date, cards=cards, cls=cls, verbs=verbs, eligible=eligible,
                raises=sum(v=="raises" for _,v in verbs[0]), net=won["Hero"]-paid["Hero"],
                returned_ante=returned_ante, allin=allin)


def test_archive(zip_path, db_path, focused=False):
    # Imports below are the product UNDER test, never used to derive expected rows.
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from explorer import scope, explore, hand_filters
    from line_filters import register
    from stack_analytics import register as stack_register
    raw={x["id"]:x for x in map(original,archives(zip_path))}
    if not raw: raise ValueError("No hand exports")
    db=sqlite3.connect(Path(db_path).resolve().as_uri()+"?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    register(db);stack_register(db)
    counts=collections.Counter(); misses=[]

    def check(label, params, accepted, pages=False):
        want={i for i,x in raw.items() if accepted(x)}
        found=set()
        page_union=set()
        for stage in ("rush","final"):
            f={"stage":stage,**params}
            q,b=scope(f); q,b=hand_filters(q,b,f)
            actual={r[0] for r in db.execute("SELECT h.id"+q,b)}
            # Independent role/stage where table explicitly has 5/9 seats;
            # other table headers are tested in the stage union and by #5.
            wrong=sum(raw[i]["size"] in (5,9) and raw[i]["size"]!=(5 if stage=="rush" else 9)
                      for i in actual if i in raw)
            if wrong: misses.append((label,"explicit stage",wrong))
            found.update(actual)
            if pages:
                offset=0; listed=[]
                while True:
                    p=explore(db,dict(f,page=True,sort="net",descending=False,chips=True,offset=offset))
                    listed.extend(r["id"] for r in p["rows"])
                    if len(listed)>=p["count"] or not p["rows"]:break
                    offset+=100
                in_original=[i for i in listed if i in raw]
                if listed!=sorted(in_original,key=lambda i:(raw[i]["net"],i)) or set(listed)!=actual:
                    misses.append((label,"page/order",1))
                page_union.update(listed)
        for tag,values in (("set",found),("page",page_union) if pages else ("set",found)):
            if want!=values:
                misses.append((label,tag,len(values-want),len(want-values)))
                break
        counts["cases"]+=1
        counts["page_cases"]+=int(pages)
    check("universe",{},lambda x:True,not focused)
    for k in ([2,5,9] if focused else range(2,10)):
        check("seats"+str(k),{"seats":k},lambda x:x["n"]==k)
    for k in [20,80,120,600]:
        check("bb"+str(k),{"bb_from":k,"bb_to":k},lambda x:x["bb"]==k)
    for low,hi in [(0,5),(5,10),(10,20),(20,40),(40,10000)]:
        check("depth"+str(low),{"min_bb":low,"max_bb":hi},lambda x:low<=x["depth"]<hi)
    for holding in (["AA","AKs","72o"] if focused else
                    [v+v for v in RANK]+[b+a+s for a,b in itertools.combinations(RANK,2) for s in ("s","o")]):
        check("holding/"+holding,{"research":{"holding":[holding]}},lambda x:x["cls"]==holding,
              holding=="AKs")
    pots={"unraised":lambda n:n==0,"single":lambda n:n==1,"threebet":lambda n:n==2,
          "fourbet":lambda n:n==3,"reraised":lambda n:n>=2}
    for st,street in enumerate(("flop","turn","river"),1):
        for kind,is_pot in pots.items():
            for v in VERBS:
                if focused and (v not in ("calls","bets") or kind!="threebet" or st!=1):continue
                f={"post_street":street,"post_action":v,"pots":kind}
                check(f"{street}/{kind}/{v}",{"research":f},lambda x:is_pot(x["raises"]) and ("Hero",v) in x["verbs"][st])
        check("seen/"+street,{"research":{"post_street":street}},lambda x:"Hero" in x["eligible"][st])
    for result,fn in [("won",lambda a:a>0),("lost",lambda a:a<0),("flat",lambda a:a==0)]:
        check(result,{"research":{"outcome":result}},lambda x:fn(x["net"]))
    a={"kind":"holding","value":"AA"};k={"kind":"holding","value":"KK"}
    b={"kind":"raises","min":1,"max":2}
    check("AND_OR_NOT",{"research":{"tree":{"v":1,"kind":"and","items":[
        {"kind":"or","items":[a,k]},{"kind":"not","items":[b]}]}}},
        lambda x:x["cls"] in ("AA","KK") and x["raises"] not in (1,2),True)
    # Compare only cases with an independently identified no-choice settlement;
    # all unrelated hands are intentionally out of scope for this negative control.
    settle=[x["id"] for x in raw.values() if x["returned_ante"]]
    false_limp=0;nominal_hero_calls=0
    for i in settle:
        if ("Hero","calls") not in raw[i]["verbs"][0]:continue
        nominal_hero_calls+=1
        for stg in ("rush","final"):
            q,b=scope({"stage":stg,"research":{"tree":{"v":1,"kind":"heroRole","role":"limp"}}})
            false_limp+=db.execute("SELECT count(*)"+q+" AND h.id=?",[*b,i]).fetchone()[0]
    if false_limp:misses.append(("forced nominal limp","false hits",false_limp))
    print(json.dumps({"raw_hands":len(raw),**counts,"case_mismatches":len(misses),
          "differences":misses,"ante_refunds":len(settle),"nominal_hero_calls":nominal_hero_calls,
          "wrong_limp_rows":false_limp},ensure_ascii=False),flush=True)
    db.close()
    return not misses


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("zip");p.add_argument("db")
    p.add_argument("--focused",action="store_true");a=p.parse_args()
    sys.exit(0 if test_archive(a.zip,a.db,a.focused) else 1)

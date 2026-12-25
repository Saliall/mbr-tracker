"""Independent sole-opponent intersections, limited to a named posted big blind.

For postflop variants restrict to two dealt seats, actual Hero bets or raises (there
must be another actionable opponent), not calls/folds vs a short all-in.
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

from audit2.filters.raw_oracle import hands
from explorer import scope
from line_filters import register


def compare(archive,db):
    cases={key:set() for key in ("all","flopbets","flopraises","turnbets","turnraises","riverbets","riverraises")}
    for raw in hands(archive):
        play=raw.partition("*** SUMMARY ***")[0]
        if len(re.findall(r"(?m)^Seat \d+: .+ in chips\)$",play))!=2:continue
        if not (b:=re.search(r"(?m)^(.+): posts big blind ",play)) or b[1]=="Hero":continue
        key=play.split("#",1)[1].split(":")[0]
        cases["all"].add(key)
        st="preflop"
        for line in play.splitlines():
            if line.startswith(("*** FLOP ***","*** TURN ***","*** RIVER ***")):
                st=line.split()[1].lower()
            elif st!="preflop" and line.startswith(("Hero: bets ","Hero: raises ")):
                cases[st+line.split()[1]].add(key)
    c=sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True)
    register(c)
    results={}
    for name,expected in cases.items():
        research={"opponent":"BB"}
        if name!="all":
            st,act=re.fullmatch(r"(flop|turn|river)(bets|raises)",name).groups()
            research.update(table_players="2",post_street=st,post_action=act)
        actual=set()
        for stage in ("rush","final"):
            q,a=scope({"research":research,"stage":stage})
            actual.update(r[0] for r in c.execute("SELECT h.id"+q,a))
        results[name]=[len(expected),len(actual-expected),len(expected-actual)]
    print(json.dumps(results))
    c.close()
    return results

if __name__=="__main__":
    raise SystemExit(any(a or b for n,a,b in compare(*sys.argv[1:]).values()))

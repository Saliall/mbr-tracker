"""Named postflop hit filters: derive facts independently from the raw original street sequence."""
import collections
import itertools
import json
import re
import sqlite3
import sys
from pathlib import Path

from audit2.filters.raw_oracle import AMT, VERBS, amount, hands
from explorer import scope
from line_filters import register

EVENTS=("cbet","fold_cbet","check_raise","missed_cbet","delayed_cbet","turn_probe")
ST=("preflop","flop","turn","river")


def events(raw):
    text=raw.partition("*** SUMMARY ***")[0]
    stacks={n:amount(a) for n,a in re.findall(rf"(?m)^Seat \d+: (.+) \(({AMT}) in chips\)$",text)}
    folded=set()
    spent=collections.Counter()
    invested=collections.Counter()
    st=0
    pre=None
    next_bettor=None
    initial=None
    latest=None
    cb=None
    acts=[]
    checked=set()
    delay=False
    out=set()
    for line in text.splitlines()[2:]:
        if line.startswith(("*** FLOP ***","*** TURN ***","*** RIVER ***")):
            new=ST.index(line.split()[1].lower())
            if new==2:
                now={n for n in stacks if n not in folded and spent[n]<stacks[n]}
                delay=len(now)==2 and pre in now and now<=checked and latest is None
            next_bettor=pre if new==1 else cb if cb==latest else None
            initial=latest=cb=None
            invested.clear()
            acts=[]
            checked=set()
            st=new
            continue
        if line.startswith("Uncalled bet "):
            m=re.fullmatch(rf"Uncalled bet \(({AMT})\) returned to (.+)",line)
            spent[m[2]]-=amount(m[1])
            invested[m[2]]-=amount(m[1])
            continue
        if ": " not in line:continue
        n,a=line.split(": ",1)
        if n not in stacks: continue
        w=a.split()
        if w[0]=="posts":
            value=amount(w[-1])
            spent[n]+=value
            if w[1]!="the":invested[n]+=value
            continue
        v=w[0]
        if v not in VERBS:continue
        if st==0:
            if v=="raises":pre=n
        else:
            live={o for o in stacks if o not in folded and spent[o]<stacks[o]}
            # Count a checked option only when Hero could actually bet against someone.
            if n==next_bettor and v=="bets" and initial is None:
                cb=n
                if n=="Hero":out.add((st,"cbet"))
            if n=="Hero":
                if v=="folds" and cb and cb!="Hero" and latest==cb and not any(x[1]=="raises" for x in acts):
                    out.add((st,"fold_cbet"))
                if v=="raises" and n in checked:
                    out.add((st,"check_raise"))
                if st==1 and v=="checks" and n==pre and initial is None and len(live)>=2:
                    out.add((st,"missed_cbet"))
                if st==2 and delay and v=="bets" and initial is None:
                    if n==pre:out.add((st,"delayed_cbet"))
                    elif pre not in checked:out.add((st,"turn_probe"))
            if v=="checks":checked.add(n)
            else:checked.discard(n)
            if v in ("bets","raises"):
                if initial is None:initial=n
                latest=n
            acts.append((n,v))
        if v=="folds":folded.add(n)
        if v in ("raises","calls","bets"):
            delta=amount(w[3])-invested[n] if v=="raises" else amount(w[1])
            spent[n]+=delta
            invested[n]+=delta
    return out


def compare(archive,db):
    found=collections.defaultdict(set)
    for raw in hands(archive):
        key=raw.split("#",1)[1].split(":")[0]
        for st,kind in events(raw):
            found[st,kind].add(key)
            found[0,kind].add(key)
    c=sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True)
    register(c)
    results={}
    for st,kind in itertools.product(range(4),EVENTS):
        actual=set()
        for stage in ("rush","final"):
            f={"post_action":kind}
            if st:f["post_street"]=ST[st]
            q,a=scope({"research":f,"stage":stage})
            actual.update(row[0] for row in c.execute("SELECT h.id"+q,a))
        expected=found[st,kind]
        results[(ST[st] if st else 'any')+':'+kind]=[len(expected),len(actual-expected),len(expected-actual)]
    print(json.dumps(results,sort_keys=True))
    c.close()
    return results

if __name__=="__main__":
    raise SystemExit(any(a or b for n,a,b in compare(*sys.argv[1:]).values()))

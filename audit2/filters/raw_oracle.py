"""Read-only, standard-library PokerCraft oracle; no tracker or stage-I imports."""
from __future__ import annotations

import io
import re
import zipfile
from collections import Counter
from dataclasses import dataclass

EVENTS = ("limp", "open", "call_open", "threebet", "fourbet", "squeeze", "fold_threebet",
          "push", "call_push", "open_push", "cold_call", "rejam", "call_direct_push", "fold_fourbet")
VERBS = {"bets", "raises", "checks", "folds", "calls"}
AMT = r"[\d,]+"


def amount(s):
    return int(s.replace(",", ""))


def hands(file):
    with zipfile.ZipFile(file) as z:
        for path in z.namelist():
            if path.lower().endswith(".zip"):
                yield from hands(io.BytesIO(z.read(path)))
            elif path.lower().endswith(".txt"):
                for h in re.split(r"(?m)(?=^Poker Hand #)", z.read(path).decode("utf-8-sig").replace("\r", "")):
                    if h.startswith("Poker Hand #"):
                        yield h


@dataclass(frozen=True)
class Facts:
    key: str
    event: frozenset
    level: int
    bb: int
    holding: str
    seats: int
    actions: frozenset
    day: str
    depth: float
    buy: str
    cards: frozenset
    stage_hint: str


def parse(text):
    text = text.split("*** SUMMARY ***")[0]
    header, table = text.splitlines()[:2]
    key = header.split("#", 1)[1].split(":")[0]
    level, _, blind = re.search(r"Level\s*(\d+)\(([\d,]+)/([\d,]+)", header).groups()
    bb = amount(blind)
    buy = re.search(r"\$([\d.]+) Hold'em", header)[1]
    day = header.rsplit(" - ", 1)[1][:10]
    size = int(re.search(r"(\d+)-max", table)[1])
    seats = {n: (int(i), amount(s)) for i, n, s in re.findall(
        rf"(?m)^Seat (\d+): (.+) \(({AMT}) in chips\)$", text)}
    hero = "Hero"
    # Build evidence from the source phase, not its first regex hit.
    blocks = text.partition("*** HOLE CARDS ***")[2].splitlines()
    cardset = []
    for line in blocks:
        if not line.strip(): continue
        if not line.startswith("Dealt to "): break
        if line.startswith("Dealt to Hero ["):
            payload=line.partition("[")[2].partition("]")[0].split()
            for symbol in payload:
                if symbol not in cardset: cardset.append(symbol)
    cls = ""
    if len(cardset) == 2:
        a, b = sorted(cardset, key=lambda x: "AKQJT98765432".index(x[0]))
        cls = a[0]+b[0]+("" if a[0]==b[0] else "s" if a[1]==b[1] else "o")
    dead, live = Counter(), Counter()
    folded, acted, events, post = set(), set(), set(), set()
    raises, callers, volunteers = [], [], set()
    clean_first = False
    raise_increment = 0
    street = -1
    for line in text.splitlines()[2:]:
        if line.startswith("*** "):
            name = line.split(" ***")[0][4:]
            if name in ("HOLE CARDS", "FLOP", "TURN", "RIVER"):
                street = ("HOLE CARDS", "FLOP", "TURN", "RIVER").index(name)
            continue
        if street > 0:
            if line.startswith("Hero: ") and line.split()[1] in VERBS:
                post.add((street, line.split()[1]))
            continue
        if line.startswith("Uncalled bet ("):
            # Ante refunds before any voluntary action cannot change whether a Hero shove occurred;
            # only live amount still owed matters for subsequent nominal settlement labels.
            m = re.fullmatch(rf"Uncalled bet \(({AMT})\) returned to (.+)", line)
            if m:
                a, name = amount(m[1]), m[2]
                others = set(seats)-{name}
                if not acted and len(others)==1 and (o:=next(iter(others))) and dead[o]==seats[o][1] and dead[name]-dead[o]==a and a!=live[name]:
                    dead[name]-=a
                else:
                    live[name]-=a
            continue
        if ": " not in line:
            continue
        name, action = line.split(": ", 1)
        if name not in seats:
            continue
        words = action.split()
        if words[0] == "posts":
            (dead if words[1] == "the" else live)[name] += amount(words[-1])
            continue
        verb = words[0]
        if verb not in VERBS:
            continue
        alive = set(seats)-folded
        left = {n: seats[n][1]-live[n]-dead[n] for n in alive}
        price = max(live.values(), default=0)
        before = live[name]
        to = amount(words[3]) if verb == "raises" else before+amount(words[1]) if verb == "calls" else before
        jams = (verb in ("raises","calls") and to>before and to+dead[name]==seats[name][1])
        outstanding = max((live[n] for n in alive-{name}),default=0)>before
        meaningful = name in left and left[name]>0 and (outstanding or any(left[n]>0 for n in alive-{name}))
        if name == hero and meaningful:
            r = len(raises)
            if jams: events.add("push")
            if verb == "raises":
                if not r and not callers and name not in acted:
                    events.add("open")
                    if jams: events.add("open_push")
                if r==1:
                    events.add("threebet")
                    if callers: events.add("squeeze")
                    if jams and clean_first and not callers and left.get(raises[-1],0)>0:
                        events.add("rejam")
                if r==2: events.add("fourbet")
            if verb == "calls" and outstanding:
                if not r and name not in acted: events.add("limp")
                if r==1:
                    events.add("call_open")
                    # Tracked product's narrow 'cold call, action open behind'.
                    # Walk clockwise to the original raiser, not every seated player.
                    ix=seats[hero][0]
                    before_return = [n for n in alive-{hero,raises[0]} if
                        (seats[n][0]-ix)%size < (seats[raises[0]][0]-ix)%size]
                    if name not in volunteers and any(
                        n not in acted and live[n]+left[n]>price and
                        any(live[o]+left[o]>price for o in alive-{n}) for n in before_return):
                        events.add("cold_call")
                    # A limper can also reraise when action is reopened by a full raise.
                    if name not in volunteers and any(
                        n in acted and live[n]+left[n]>price and
                        raises and raise_increment>=bb and any(live[o]+left[o]>price for o in alive-{n})
                        for n in before_return): events.add("cold_call")
                if raises and raises[-1] in left and left[raises[-1]]==0:
                    events.add("call_push")
                    if len(alive)==2: events.add("call_direct_push")
            if verb=="folds" and outstanding:
                if r==2 and raises[0]==hero: events.add("fold_threebet")
                if r==3 and raises[1]==hero: events.add("fold_fourbet")
        if verb == "folds": folded.add(name)
        if verb == "raises":
            if not raises: clean_first = not callers
            raise_increment=to-max(bb,price)
            callers=[]
            raises.append(name)
        if verb=="calls": callers.append(name)
        if verb in ("raises","calls"): volunteers.add(name)
        acted.add(name)
        live[name]=to
    depth=min(seats[hero][1],max(s for n,(_,s) in seats.items() if n!=hero))/bb
    return Facts(key,frozenset(events),int(level),bb,cls,len(seats),frozenset(post),day,depth,buy,frozenset(cardset),{5:"rush",9:"final"}.get(size,""))

"""Fresh ordered raw-text census; aggregate only (no private identifiers emitted)."""
from collections import Counter
import re
import io
import sys
import zipfile


def scan(raw):
    lines = raw.splitlines()
    size, button = map(int, re.search(r"(\d+)-max Seat #(\d+)", lines[1]).groups())
    bb = int(re.search(r"/([\d,]+)\(", lines[0])[1].replace(",", ""))
    seats, stack, street_put, paid = {}, {}, Counter(), Counter()
    folder = set()
    seen = {}
    price = step = bb
    street = -1
    raises = 0
    events = []
    for line in lines[2:]:
        if line.startswith("*** SUMMARY"):
            break
        if line.startswith("Seat "):
            seat, name, chips = re.fullmatch(r"Seat (\d+): (.+) \(([\d,]+) in chips\)", line).groups()
            seats[name] = int(seat)
            stack[name] = int(chips.replace(",", ""))
        elif line.startswith("*** HOLE"):
            street = 0
            cursor = bigseat
        elif line.startswith(("*** FLOP", "*** TURN", "*** RIVER")):
            street += 1
            cursor = button
            price, step = 0, bb
            street_put.clear()
            seen.clear()
        elif ": posts " in line:
            name, desc = line.split(": posts ", 1)
            amt = int(desc.rsplit(" ", 1)[1].replace(",", ""))
            paid[name] += amt
            if "ante" not in desc:
                street_put[name] += amt
            if "big blind" in desc:
                bigseat = seats[name]
        elif line.startswith("Uncalled bet ("):
            amt, name = re.fullmatch(r"Uncalled bet \(([\d,]+)\) returned to (.+)", line).groups()
            paid[name] -= int(amt.replace(",",""))
            street_put[name] -= int(amt.replace(",",""))
        elif ": " in line:
            name, desc = line.split(": ", 1)
            words = desc.replace(",", "").split()
            kind = words[0]
            if kind not in {"calls","bets","raises","checks","folds"}:
                continue
            active = {n for n in stack if n not in folder and stack[n] > paid[n]}
            others = active - {name}
            pending = {n for n in active if n not in seen or seen[n] < price}
            if name in pending and others and pending:
                expected = min(pending, key=lambda n: (seats[n] - cursor - 1) % size)
                if expected != name:
                    events.append(("order", size, street, kind, name=="Hero"))
            due = max(0,price-street_put[name])
            if (others and name in active and stack[name]-paid[name] > due and
                    (name not in seen or price-seen[name]>=step) and
                    max(street_put[n]+stack[n]-paid[n] for n in others) <= price):
                events.append(("uncontestable", size, street, kind, name=="Hero", raises))
            cursor = seats[name]
            if kind=="folds": folder.add(name)
            if kind in {"calls","raises","bets"}:
                add = int(words[3])-street_put[name] if kind=="raises" else int(words[1])
                paid[name]+=add
                street_put[name]+=add
            if kind in {"bets","raises"}:
                step=max(step,street_put[name]-price)
                price=street_put[name]
                if not street: raises+=1
            seen[name]=price
    return events


def raws(path):
    with zipfile.ZipFile(path) as archive:
        for record in archive.infolist():
            if record.filename.lower().endswith(".zip"):
                yield from raws(io.BytesIO(archive.read(record)))
            if record.filename.lower().endswith(".txt"):
                content=archive.read(record).decode("utf-8-sig").replace("\r\n","\n")
                for m in re.finditer(r"(?ms)^Poker Hand #BR.*?(?=^Poker Hand #|\Z)", content):
                    yield m[0].strip()


def main(path):
    counts, hands = Counter(), Counter()
    for raw in raws(path):
        events=scan(raw)
        counts.update(events)
        hands.update(set((e[0], e[1], e[4]) for e in events))
        hands["all"]+=1
    print("hands",sorted(hands.items(),key=str))
    print("events",sorted(counts.items(),key=str))


if __name__=="__main__":
    main(sys.argv[1])

"""Source-only reconstruction, then read-only comparison. Never prints identifiers."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from io import BytesIO
from math import isclose
from pathlib import Path
import json
import re
import sqlite3
import sys
import zipfile


def members(z):
    with zipfile.ZipFile(z) as archive:
        for i in archive.infolist():
            if i.is_dir():
                continue
            with archive.open(i) as fd:
                b = fd.read()
            if b.startswith(b"PK\x03\x04"):
                yield from members(BytesIO(b))
            elif i.filename.lower().endswith(".txt"):
                yield b.decode("utf-8-sig").replace("\r", "")


def integer(t):
    return int(t.replace(",", ""))


def hands(text):
    for body in re.split(r"(?m)(?=^Poker Hand #)", text):
        if not body.strip():
            continue
        header, title, *lines = body.partition("*** SUMMARY ***")[0].strip().splitlines()
        ident = header.partition("#")[2].partition(":")[0]
        big = integer(re.search(r"/([\d,]+)\([\d,]+\)\)", header)[1])
        played = header.split(" - ")[-1]
        seats = int(re.search(r"(\d+)-max", title)[1])
        paid = collected = live_paid = 0
        for line in lines:
            if line.startswith(("*** FLOP", "*** TURN", "*** RIVER")):
                live_paid = 0
            elif line.startswith("Hero: posts "):
                chips = integer(line.split()[-1])
                paid += chips
                if "the ante" not in line:
                    live_paid += chips
            elif line.startswith(("Hero: calls ", "Hero: bets ")):
                chips = integer(line.split()[2])
                paid += chips
                live_paid += chips
            elif line.startswith("Hero: raises "):
                target = integer(line.split()[4])
                paid += target - live_paid
                live_paid = target
            elif line.startswith("Uncalled bet (") and line.endswith("returned to Hero"):
                returned = integer(line.split("(")[1].split(")")[0])
                paid -= returned
                # Excess refunds are terminal at a given price. No chip is
                # assumed won; the rare ante refund is tested by net conservation.
                live_paid -= returned
            elif line.startswith("Hero collected "):
                collected += integer(line.split()[2])
        yield ident, (paid, collected, big, played, seats)


def summary(text):
    ident = re.search(r"^Tournament #(\d+)", text)[1]
    cost = sum(Decimal(s.strip()[1:].replace(",", ".")) for s in re.search(r"(?m)^Buy-in: (.+)$", text)[1].split("+"))
    received = Decimal(re.search(r"(?m)^You received a total of \$(.+)\.$", text)[1].replace(",", "."))
    start = re.search(r"(?m)^Tournament started (.+)$", text)[1].strip()
    if cost*100 != int(cost*100) or received*100 != int(received*100):
        raise ValueError("Non-integral tournament cent total")
    return ident, (int(cost*100), int(received*100), start)


def check(ok, label):
    if not ok:
        raise AssertionError(label)


def checkpoints(points, count):
    check(bool(points) and points[0][:2] == [0,0], "Missing zero origin")
    xs=[row[0] for row in points]
    check(xs[-1] == count and all(type(x) is int and 0 <= x <= count for x in xs),
          "Wrong graph extent")
    check(all(a < b for a,b in zip(xs,xs[1:])), "Duplicate or reversed graph index")
    return {row[0]:row[1] for row in points}


def audit(zips, db):
    # No production import occurs before the expected source records exist.
    hs, ts = {}, {}
    for z in zips:
        for txt in members(z):
            txt = txt.strip()
            if txt.startswith("Poker Hand #"):
                for k, v in hands(txt):
                    check(k not in hs or hs[k] == v, "Conflicting raw hand")
                    hs[k] = v
            elif txt.startswith("Tournament #"):
                k, v = summary(txt)
                check(k not in ts or ts[k] == v, "Conflicting raw summary")
                ts[k] = v
    check(hs and ts, "Need hands and standalone summaries")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from explorer import explore
    from financial import report
    c = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    try:
        stored = list(c.execute("""SELECT h.id,h.tournament,h.stage,h.played,h.bb,h.net,h.ev_status,
                p.paid,p.won FROM hands h JOIN players p ON p.name='Hero' AND p.hand_id=h.id"""))
        check(set(hs) == {r["id"] for r in stored} and len(hs) == len(stored), "Hand IDs differ")
        sd = {}
        for r in stored:
            ident = r["id"]
            paid, won, bb, when, seats = hs[ident]
            check((r["paid"], r["won"], r["bb"], r["played"], r["net"]) == (paid, won, bb, when, won-paid), "Raw chip ledger differs")
            if seats in (5, 9):
                check(r["stage"] == {5: "rush", 9: "final"}[seats], "Explicit stage differs")
            sd.setdefault(r["stage"], []).append((when, ident, won-paid, bb))
        finances = {k: (cost, payout) for k, cost, payout in c.execute("SELECT tournament,cost,payout FROM tournament_finance")}
        check(finances == {k:v[:2] for k,v in ts.items()}, "Per-tournament amounts or IDs differ")
        stats = {}
        for stage, records in sd.items():
            n=len(records)
            result=explore(c, {"stage":stage,"graph_only":True})
            pts=result["graph"]
            tr=checkpoints(pts,n)
            total = Fraction()
            amount = 0
            for index, (_, _, gain, bb) in enumerate(sorted(records), 1):
                total += Fraction(gain,bb)
                amount += gain
                if index in tr:
                    check(isclose(tr[index],float(total),abs_tol=1e-8), "Raw chronological graph differs")
            s=result["summary"]
            check(s["n"]==n and s["chips"]==amount and isclose(s["bb100"],float(100*total/n),abs_tol=1e-10), "Wrong chip or normalized rate")
            stats[stage]={"n":n,"net_chips":amount,"bb_per_100":float(100*total/n),"graph_points":len(pts)}
        m=report(c,{})
        cost=sum(r[0] for r in ts.values()); prize=sum(r[1] for r in ts.values())
        check(m["known"]==m["total"]["count"]==len(ts) and (m["total"]["cost"],m["total"]["payout"],m["total"]["profit"])==(cost,prize,prize-cost) and isclose(m["total"]["roi"],float(Fraction(100*(prize-cost),cost)),abs_tol=1e-10),"Cash report differs")
        g=checkpoints(m["graph"],len(ts)); running=0
        for i,k in enumerate(sorted(ts, key=lambda k:(ts[k][2],k)),1):
            running+=ts[k][1]-ts[k][0]
            if i in g:check(g[i]==running, "Cash curve differs")
        return {"source_hands_verified_individually":len(hs),"source_summaries_verified_individually":len(ts),"cash_cost_cents":cost,
                "cash_received_cents":prize,"cash_net_cents":prize-cost,"roi_pct":m["total"]["roi"],"cash_curve_points":len(g),
                "stage":stats,"coverage_statuses":dict(Counter(r["ev_status"] for r in stored))}
    finally:
        c.close()


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("database", type=Path)
    args.add_argument("archives", type=Path, nargs="+")
    a = args.parse_args()
    print(json.dumps(audit(a.archives, a.database), indent=2))


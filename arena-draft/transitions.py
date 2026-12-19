"""Do not infer chronological completeness from BR numbers, levels or seat counts."""

import csv
import json
from itertools import groupby
from collections import defaultdict, Counter
from statistics import mean, median
from bisect import bisect_right
from explorer import history


def attest(c, path):
    # Independent, manually verified ordered prefix, NOT generated from the database.
    records = {}
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != ["tournament", "through", "ordered_ids"]:
            raise ValueError("Expected tournament,through,ordered_ids")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Invalid number of fields")
            t, end = row["tournament"], row["through"]
            ids = row["ordered_ids"].split()
            if (
                not t.isdigit()
                or t in records
                or end not in ("first_final", "rush_bust")
                or not ids
                or len(set(ids)) != len(ids)
                or any(not x.startswith("BR") or not x[2:].isdigit() for x in ids)
            ):
                raise ValueError("Invalid or duplicate confirmation: " + t)
            records[t] = (end, json.dumps(ids))
    if not records:
        raise ValueError("Empty confirmation file")
    with c:
        c.executemany(
            "INSERT OR REPLACE INTO verified_prefix VALUES(?,?,?)",
            [(t, *v) for t, v in records.items()],
        )
    return len(records)


def classify(c, rows, proof):
    rush = [r for r in rows if r["stage"] == "rush"]
    finals = [r for r in rows if r["stage"] == "final"]
    if not rush or any(r["stage"] == "unknown" for r in rows):
        return "Incomplete", {}
    if len({r["buyin"] for r in rows}) != 1 or any(
        not r["played"]
        or not r["buyin"]
        or not r["bb"]
        or not r["stack"]
        or r["stack"] < 0
        or r["bb"] < 0
        or r["net"] is None
        for r in rows
    ):
        return "Missing / conflict", {}
    if not proof:
        return ("Unconfirmed" if finals else "Incomplete"), {}
    end, encoded = proof
    ids = json.loads(encoded)
    lookup = {r["id"]: r for r in rows}
    win = end == "first_final"
    if (
        win != bool(finals)
        or len(ids) != len(rush) + int(win)
        or any(x not in lookup for x in ids)
    ):
        return "Incomplete", {}
    prefix = [lookup[x] for x in ids]
    last = prefix[-1]
    if (
        [r["stage"] for r in prefix] != ["rush"] * len(rush) + ["final"] * int(win)
        or any(
            a["played"] > b["played"] or a["stack"] + a["net"] != b["stack"]
            for a, b in zip(prefix, prefix[1:])
        )
        or any(r["played"] < last["played"] for r in finals)
    ):
        return "Missing / conflict", {}
    if not win:
        return ("Bust" if last["stack"] + last["net"] == 0 else "Incomplete"), {}
    chips = last["stack"]
    stacks = [
        v[0]
        for v in c.execute("SELECT stack FROM players WHERE hand_id=?", (last["id"],))
    ]
    if not all(stacks) or any(v <= 0 for v in stacks):
        return "Missing / conflict", {}
    if len(stacks) != 9:
        return "Incomplete", {}
    bb = chips / last["bb"]
    return "Final", dict(
        chips=chips,
        bb=bb,
        share=100 * chips / sum(stacks),
        rank=1 + sum(v > chips for v in stacks),
        bucket=bisect_right([5, 10, 15, 20, 30], bb),
        first=last["id"],
    )


def metrics(items):
    valid = [r for r in items if r["status"] in ("Final", "Bust")]
    wins = [r for r in valid if r["status"] == "Final"]
    n, k = len(valid), len(wins)
    result = dict(
        observed=len(items),
        n=n,
        finals=k,
        rate=100 * k / n if n else None,
        rush=mean(r["rush"] for r in valid) if n else None,
    )
    for key in ["chips", "bb", "share", "rank"]:
        values = [r[key] for r in wins]
        result[key] = mean(values) if k else None
        if key in ("chips", "bb"):
            result["median_" + key] = median(values) if k else None
    return result


def transitions(c, f):
    proofs = {
        t: (end, ids) for t, end, ids in c.execute("SELECT * FROM verified_prefix")
    }
    sql = """SELECT h.tournament,h.id,h.played,h.buyin,h.bb,h.net,h.stage,p.stack
             FROM hands h LEFT JOIN players p ON p.hand_id=h.id AND p.name='Hero'
             ORDER BY h.tournament,h.played,h.id"""
    items, days = [], defaultdict(list)
    for t, group in groupby(c.execute(sql), lambda r: r[0]):
        rows = list(group)
        day, buyin = (
            rows[0]["played"][:10] if rows[0]["played"] else "?",
            rows[0]["buyin"],
        )
        if (
            (f.get("buyin") and f["buyin"] != buyin)
            or (f.get("date_from") and day < f["date_from"])
            or (f.get("date_to") and day >= f["date_to"])
        ):
            continue
        status, info = classify(c, rows, proofs.get(t))
        item = dict(
            id=t,
            day=day,
            buyin=buyin,
            status=status,
            rush=sum(r["stage"] == "rush" for r in rows),
            **info,
        )
        items.append(item)
        days[day].append(item)
    result = dict(
        metrics=metrics(items),
        days={d: metrics(days[d]) for d in sorted(days)},
        statuses=Counter(i["status"] for i in items),
        bins=Counter(i["bucket"] for i in items if "bucket" in i),
    )
    if f.get("bucket") is not None:
        items = [v for v in items if v.get("bucket") == f["bucket"]]
    items.sort(key=lambda v: v["day"], reverse=True)
    start = max(0, int(f.get("start", 0)))
    result.update(items=items[start : start + 100], count=len(items))
    t = f.get("tournament")
    if t and any(i["id"] == t for i in items):
        q = " FROM hands h JOIN players p ON p.hand_id=h.id WHERE p.name='Hero' AND h.tournament=?"
        result.update(
            rows=history(c, q, [t], f.get("offset", 0)),
            matched=c.execute("SELECT count(*)" + q, [t]).fetchone()[0],
        )
    return result

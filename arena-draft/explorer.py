"""Read a consistent snapshot on the existing desktop worker."""

import json
from collections import defaultdict
from math import ceil


def history(c, query, args, offset=0):
    sql = """SELECT h.id,h.tournament,h.stage,h.played,h.net,h.ev,h.ev_status,h.bb,
        h.board,h.buyin,h.level,p.position,p.effective_bb,p.cards,
        (SELECT count(*) FROM players WHERE hand_id=h.id) seats"""
    rows = []
    for row in c.execute(
        sql + query + " ORDER BY h.played DESC,h.id DESC LIMIT 500 OFFSET ?",
        [*args, max(0, int(offset))],
    ):
        item = dict(row)
        for key in ("cards", "board"):
            item[key] = json.loads(item[key])
        rows.append(item)
    return rows


def explore(c, f):
    stage = f.get("stage", "rush")
    if stage not in ("rush", "final"):
        raise ValueError("Invalid stage")
    q = " FROM hands h JOIN players p ON p.hand_id=h.id WHERE p.name='Hero' AND h.stage=?"
    args = [stage]
    for key, cond in [
        ("min_bb", "p.effective_bb>="),
        ("max_bb", "p.effective_bb<"),
        ("buyin", "h.buyin="),
        ("level", "h.level="),
        ("date_from", "h.played>="),
        ("date_to", "h.played<"),
        ("seats", "(SELECT count(*) FROM players WHERE hand_id=h.id)="),
    ]:
        if f.get(key) not in (None, ""):
            q += " AND " + cond + "?"
            args.append(int(f[key]) if key == "seats" else f[key])
    selected = list(dict.fromkeys(filter(None, f.get("position", "").split(","))))
    narrowed, params = q, list(args)
    if selected:
        narrowed += " AND p.position IN (" + ",".join("?" for _ in selected) + ")"
        params.extend(selected)
    if f.get("hands_only"):
        return matches(c, narrowed, params, f)
    summary = """count(*) n,sum(h.net) chips,sum(h.ev) ev,sum(1.0*h.net/h.bb) bb,
        sum(1.0*h.ev/h.bb) evbb,100*avg(1.0*h.net/h.bb) bb100,100*avg(1.0*h.ev/h.bb) evbb100,
        sum(h.ev_status IN ('partial','unresolved')) unresolved"""
    positions = {
        r["position"]: dict(r, facts={})
        for r in c.execute(
            "SELECT p.position," + summary + q + " GROUP BY p.position", args
        )
    }
    stats = defaultdict(lambda: [0, 0])
    for pos, stat, hits, opps in c.execute(
        "SELECT p.position,s.stat,sum(s.hits),sum(s.opps)"
        + q.replace(
            " WHERE p.name",
            " JOIN stats s ON s.hand_id=h.id AND s.name=p.name WHERE p.name",
        )
        + " GROUP BY p.position,s.stat HAVING sum(s.opps)>0",
        args,
    ):
        positions[pos]["facts"][stat] = [hits, opps]
        if not selected or pos in selected:
            stats[stat][0] += hits
            stats[stat][1] += opps
    q, args = narrowed, params
    total = dict(c.execute("SELECT " + summary + q, args).fetchone())
    volume = [
        r[0]
        for r in c.execute(
            "SELECT count(*)"
            + q
            + " GROUP BY substr(h.played,1,10) ORDER BY substr(h.played,1,10) DESC LIMIT 45",
            args,
        )
    ][::-1]
    step = max(1, ceil(total["n"] / 900))
    graph = [[0, 0, 0]]
    lines = {pos: [0] for pos in positions if not selected or pos in selected}
    by_pos = defaultdict(float)
    net = ev = 0
    for i, (pos, a, b, blind) in enumerate(
        c.execute(
            "SELECT p.position,h.net,h.ev,h.bb" + q + " ORDER BY h.played,h.id", args
        ),
        1,
    ):
        unit = 1 if f.get("unit") == "Chips" else blind
        net += a / unit
        ev += b / unit
        by_pos[pos] += a / unit
        if i % step == 0 or i == total["n"]:
            graph.append([i, net, ev])
            for key in lines:
                lines[key].append(by_pos[key])
    return dict(
        positions=positions,
        summary=total,
        volume=volume,
        graph=graph,
        lines=lines,
        stats=[dict(stat=k, hits=a, opps=b) for k, (a, b) in sorted(stats.items())],
        **matches(c, q, args, f),
    )


def matches(c, query, args, f):
    params = list(args)
    if f.get("stat"):
        col = "hits" if f.get("hits") else "opps"
        query += f" AND EXISTS (SELECT 1 FROM stats x WHERE x.name='Hero' AND x.hand_id=h.id AND x.stat=? AND x.{col}>0)"
        params.append(f["stat"])
    return dict(
        matched=c.execute("SELECT count(*)" + query, params).fetchone()[0],
        rows=history(c, query, params, f.get("offset", 0)),
    )

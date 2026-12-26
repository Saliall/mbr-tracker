"""Descriptive within-player comparisons. Only the existing Hero opportunity ledger is counted."""
from collections import defaultdict
from dataclasses import dataclass, field
import json

from performance_indexes import hero_ledger
from popup_stats import BANDS, PUSH_DEPTH, SEATS, band
from research_filters import POSITION

DIRECT = "Call direct push"
STATS = ("RFI", "Open push", "3bet", "Rejam", "Fold vs 3bet", DIRECT, "Flop cbet", "Fold vs flop cbet")
SIZES = (25, 100, 500)
MIN_CELL = 3  # distinct tournaments per side, so deleting one never empties a cell
MIN_TOURNAMENTS = 15
MIN_WEIGHT = 30
MIN_COVERAGE = .5
# Used both to discover windows and to retrieve hands in them.
DATED = """strftime('%Y/%m/%d %H:%M:%S',replace(h.played,'/','-'),'+0 seconds')=h.played"""
COVER = """(SELECT x.stat FROM stats x WHERE x.hand_id=h.id AND x.name='Hero'
           AND x.stat IN ('Call direct push · Cover','Call direct push · Covered','Call direct push · Equal')
           AND x.opps>0)"""
ROLES = {DIRECT+" · "+v for v in ("Cover", "Covered", "Equal")}


def windows(c, q, args, size):
    """Stop after the two windows. A tournament is owned by its latest matching hand."""
    if type(size) is not int or size not in SIZES:
        raise ValueError("Invalid comparison window")
    order = q.replace(" JOIN players p ", " CROSS JOIN players p ", 1)
    sql = "SELECT h.tournament,h.played" + order + f" AND {DATED} ORDER BY h.played DESC,h.id DESC"
    last = {}
    for tournament, played in c.execute(sql, args):
        last.setdefault(tournament, played)
        if len(last) > 2 * size:
            break
    ids = list(last)[:2*size]
    split = (len(ids)+1)//2
    recent, earlier = ids[:split], ids[split:]
    tied = bool(earlier and last[recent[-1]] == last[earlier[0]])
    def describe(group):
        return dict(ids=group, first=last[group[-1]] if group else None, last=last[group[0]] if group else None)
    return [describe(earlier), describe(recent)], tied


def restrict(q, args, ids):
    if (not isinstance(ids, list) or not 1 <= len(ids) <= max(SIZES)*2
            or any(not isinstance(i, str) or not i or len(i)>100 for i in ids)
            or len(ids) != len(set(ids))):
        raise ValueError("Invalid tournament selection")
    # Drive the join from a short ID list, even for complex research predicates.
    q = q.replace(" FROM hands h JOIN players p ",
                  " FROM json_each(?) w CROSS JOIN hands h INDEXED BY hands_by_tournament ON h.tournament=w.value CROSS JOIN players p ", 1)
    return q + " AND " + DATED, [json.dumps(ids), *args]


def group_scope(q, args, group, stat):
    """Freeze the tournament set in the replay cursor, intersect with the original scope."""
    if (not isinstance(group, dict) or stat not in STATS or set(group)-{"ids", "cell"}
            or not isinstance(group.get("ids"), list) or len(group["ids"])>max(SIZES)):
        raise ValueError("Invalid comparison group")
    q, args = restrict(q, args, group["ids"])
    cell = group.get("cell")
    if cell is not None:
        if not isinstance(cell, list) or len(cell)!=5:
            raise ValueError("Invalid comparison cell")
        position, depth, seats, buyin, role = cell
        if (not isinstance(position,str) or position not in POSITION or not isinstance(depth,str)
                or depth not in BANDS or type(seats) is not int or not 2 <= seats <= 9
                or not isinstance(buyin,str) or not buyin or not isinstance(role,str)
                or (role not in ROLES if stat==DIRECT else role!="")):
            raise ValueError("Invalid comparison context")
        column = PUSH_DEPTH if stat==DIRECT else "p.effective_bb"
        q += f" AND p.position=? AND {band(column)}=? AND {SEATS}=? AND h.buyin=?"
        args.extend([position,depth,seats,buyin])
        if stat==DIRECT:
            q += f" AND {COVER}=?"
            args.append(role)
    return q, args


@dataclass
class Sample:
    hits: int = 0
    opps: int = 0
    by_tournament: dict = field(default_factory=dict)

    def add(self, tournament, hits, opps):
        self.hits += hits
        self.opps += opps
        a, b = self.by_tournament.get(tournament, (0,0))
        self.by_tournament[tournament] = (a+hits, b+opps)

    @property
    def counts(self):
        return [self.hits, self.opps]


def summarize(stat, cells, blocked=None):
    """Symmetric overlap weights. Sensitivity deletes a whole tournament across all its cells."""
    totals = [Sample(), Sample()]
    unique = [set(), set()]
    covered = [0, 0]
    weighted = [0., 0.]
    changes = defaultdict(float)
    weight = 0
    contexts = []
    for key, sides in cells.items():
        for total, side in zip(totals, sides):
            for tournament, (h, n) in side.by_tournament.items():
                total.add(tournament, h, n)
        position, depth, seats, buyin, role = key
        if (position not in POSITION or depth not in BANDS or not 2<=seats<=9 or not buyin
                or (stat==DIRECT and role not in ROLES)):
            continue  # Still in raw rates and denominators of coverage.
        supported = min(len(s.by_tournament) for s in sides) >= MIN_CELL
        w = min(s.opps for s in sides) if supported else 0
        contexts.append(dict(cell=list(key), counts=[s.counts for s in sides],
                             tournaments=[len(s.by_tournament) for s in sides], weight=w))
        if not w:
            continue
        weight += w
        for i, side in enumerate(sides):
            covered[i] += side.opps
            unique[i].update(side.by_tournament)
            rate = side.hits / side.opps
            weighted[i] += w * rate
            sign = 1 if i else -1
            for tour, (hits, opps) in side.by_tournament.items():
                reduced = (side.hits-hits)/(side.opps-opps)
                changes[tour] += sign * w * (reduced-rate)
    coverage = [n/s.opps if s.opps else 0 for n,s in zip(covered, totals)]
    reason = blocked
    if not reason:
        if not weight:
            reason = "no_overlap"
        elif min(coverage)<MIN_COVERAGE:
            reason = "coverage"
        elif weight<MIN_WEIGHT or min(map(len, unique))<MIN_TOURNAMENTS:
            reason = "small"
    adjusted = None
    if not reason:
        rates = [100*v/weight for v in weighted]
        delta = rates[1]-rates[0]
        adjusted = dict(rates=rates, delta=delta,
                        sensitivity=[delta+100*f(changes.values())/weight for f in (min,max)])
    contexts.sort(key=lambda c:(-c["weight"], -c["counts"][1][1], -c["counts"][0][1], c["cell"]))
    mix = None
    if adjusted:
        # Distinguish exposure to a spot from action frequency within it.
        # Compare integer numerators so tied shares stay deterministic.
        def shift(context):
            a, b = context["counts"]
            return b[1]*totals[0].opps - a[1]*totals[1].opps
        lead = max((x for x in contexts if x["weight"]), key=lambda x: (abs(shift(x)), shift(x)))
        if shift(lead):
            mix = dict(cell=lead["cell"], counts=lead["counts"],
                       shares=[100*pair[1]/s.opps for pair,s in zip(lead["counts"],totals)])
    return dict(stat=stat, counts=[s.counts for s in totals], tournaments=[len(s.by_tournament) for s in totals],
                covered=covered, matched_tournaments=list(map(len, unique)), weight=weight,
                adjusted=adjusted, reason=reason, mix=mix, contexts=contexts)


def compare(c, q, args, f):
    groups, tied = windows(c, q, args, f["decision_windows"])
    ids = groups[0]["ids"] + groups[1]["ids"]
    result = dict(groups=groups, tied=tied, rows=[],
                  limits=dict(cell=MIN_CELL, tournaments=MIN_TOURNAMENTS, weight=MIN_WEIGHT, coverage=MIN_COVERAGE))
    if not ids:
        return result
    recent = set(groups[1]["ids"])
    q, args = restrict(q, args, ids)
    join = f" CROSS JOIN stats s{hero_ledger(c)} ON s.hand_id=h.id AND s.name='Hero'"
    q = q.replace(" WHERE h.stage", join+" WHERE h.stage", 1)
    depth = band("p.effective_bb")
    push = band(PUSH_DEPTH)
    sql = f"""SELECT h.tournament, s.stat, s.hits, s.opps, p.position,
               CASE WHEN s.stat='{DIRECT}' THEN {push} ELSE {depth} END,
               {SEATS}, h.buyin, CASE WHEN s.stat='{DIRECT}' THEN {COVER} ELSE '' END"""
    sql += q + " AND s.opps>0 AND s.stat IN (" + ",".join("?" for _ in STATS) + ")"
    ledger = {stat: defaultdict(lambda: [Sample(), Sample()]) for stat in STATS}
    for tournament, stat, hits, opps, *cell in c.execute(sql, [*args, *STATS]):
        ledger[stat][tuple(cell)][int(tournament in recent)].add(tournament,hits,opps)
    # A filter on a later action, board or result may bake in the event of interest.
    conditioned = any(v and k not in ("holding","table_players") for k,v in (f.get("research") or {}).items())
    blocked = "conditional" if conditioned else "tied" if tied else None
    rows = [summarize(stat,cells,blocked) for stat,cells in ledger.items() if cells]
    rows.sort(key=lambda r:(r["adjusted"] is None, -r["weight"], -r["tournaments"][1], -r["counts"][1][1]))
    result["rows"] = rows
    return result

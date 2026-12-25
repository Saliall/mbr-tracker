"""Actual USD tournament results; independent of hand-stage and equity data."""
from decimal import Decimal, InvalidOperation
import json
import re

SCHEMA = """CREATE TABLE IF NOT EXISTS tournament_finance(
    tournament TEXT PRIMARY KEY, cost INTEGER, payout INTEGER, conflict INTEGER NOT NULL DEFAULT 0);
"""

_AMOUNT = r'\$([0-9]{1,9}(?:[.,][0-9]{1,2})?)'
_COMPONENT = r'\$([0-9]{1,9}(?:[.,][0-9]{1,9})?)'
_COST = re.compile(r'Buy-in: ' + _COMPONENT + r'(?:\s*\+\s*' + _COMPONENT + r'){0,5}')
_PAYOUT = re.compile(r'You received a total of ' + _AMOUNT + r'\.')


def cents(value):
    return int(Decimal(value.replace(',', '.')) * 100)


def parse_money(text):
    """Missing/ambiguous monetary fields remain NULL; zero is a valid payout."""
    lines = [line.strip() for line in text.splitlines()]
    costs = [line for line in lines if line.startswith('Buy-in:')]
    payouts = [line for line in lines if line.startswith('You received a total of')]
    cost = None
    if len(costs) == 1 and _COST.fullmatch(costs[0]):
        total = sum(Decimal(x.replace(',', '.')) for x in re.findall(_COMPONENT, costs[0])) * 100
        if total == total.to_integral_value():
            cost = int(total)
    payout = cents(m[1]) if len(payouts) == 1 and (m := _PAYOUT.fullmatch(payouts[0])) else None
    return (cost if cost and cost > 0 else None, payout, 0)


def merge(old, new):
    if old is None:
        return new
    if old[2] or new[2] or any(a is not None and b is not None and a != b for a,b in zip(old[:2],new[:2])):
        return (None, None, 1)
    return tuple(a if a is not None else b for a,b in zip(old[:2],new[:2])) + (0,)


def collect(records, ident, text):
    cost,payout,conflict=parse_money(text)
    from core import tournament_finish
    evidence=tournament_finish(text)
    # tournament_finish accepts indentation, so use the same normalized rank
    # row here. A contradictory total is evidence of a conflict, not a missing
    # value: NULL alone could silently retain a bad non-NULL legacy payout.
    rank = re.compile(r"(\d+)(?:st|nd|rd|th)\s*:\s*Hero,\s*\$([0-9]+(?:[.,][0-9]{1,2})?)")
    prize = next((m for line in text.splitlines() if (m := rank.fullmatch(line.strip()))), None)
    if prize and payout is not None and payout < cents(prize[2]):
        records[ident] = merge(records.get(ident), (None, None, 1))
        return "Conflicting payout below recorded Hero rank prize"
    if evidence is not None and cost is not None and Decimal(cost)/100 != evidence[1].buyin:
        cost=None
    records[ident] = merge(records.get(ident), (cost,payout,conflict))
    return "; ".join(reason for value,reason in ((cost,"Missing or inconsistent buy-in components"),(payout,"Missing or malformed payout")) if value is None)


def retain(c, records):
    for ident, value in records.items():
        row = c.execute('SELECT cost,payout,conflict FROM tournament_finance WHERE tournament=?',(ident,)).fetchone()
        result = merge(tuple(row) if row is not None else None, value)
        c.execute('INSERT INTO tournament_finance VALUES(?,?,?,?) ON CONFLICT(tournament) DO UPDATE SET cost=excluded.cost,payout=excluded.payout,conflict=excluded.conflict WHERE cost IS NOT excluded.cost OR payout IS NOT excluded.payout OR conflict!=excluded.conflict',
                  (ident,*result))


def copy_whole(c):
    # The source and destination have been opened with the additive schema.
    # Preserve the existing classification evidence format and collision veto.
    from store import TournamentFinish, retain_finishes
    finishes = {}
    for ident, evidence in c.execute("""SELECT s.* FROM src.pokercraft_finishes s
                                       JOIN groups_to_copy g ON g.t=s.tournament"""):
        if evidence is None:
            finishes[ident] = None
        else:
            buyin, started, players, place = json.loads(evidence)
            finishes[ident] = TournamentFinish(Decimal(buyin), started, players, place)
    retain_finishes(c, finishes)
    records = {r[0]: tuple(r[1:]) for r in c.execute("""SELECT f.* FROM src.tournament_finance f
               JOIN groups_to_copy g ON g.t=f.tournament""")}
    retain(c, records)


def nominal(value):
    try:
        d=Decimal(str(value).replace(',', '.'))
        return d if d.is_finite() and d>0 else None
    except InvalidOperation:
        return None


def aggregate(count, cost, payout):
    if not count:
        return dict(count=0,cost=None,payout=None,profit=None,roi=None,average=None)
    profit=payout-cost
    return dict(count=count,cost=cost,payout=payout,profit=profit,
                roi=float(Decimal(profit)*100/Decimal(cost)),
                average=float(Decimal(profit)/Decimal(count)))


def tournament_rows(c):
    """One row per known tournament, including summary-only tournaments."""
    return c.execute("""WITH hands_by_t AS (
        SELECT tournament,min(played) AS hand_start,max(played) AS hand_end,
               min(buyin) AS hand_buyin,max(buyin) AS hand_max,
               count(*) AS hands,count(nullif(played,'')) AS timed
        FROM hands WHERE tournament!='' GROUP BY tournament),
        ids AS (SELECT tournament FROM hands_by_t UNION SELECT tournament FROM pokercraft_finishes)
        SELECT ids.tournament,h.hand_start,h.hand_end,h.hand_buyin,h.hand_max,
               coalesce(h.hands,0) hands,coalesce(h.timed,0) timed,
               s.evidence,f.cost,f.payout,f.conflict,
               pt.tournament IS NOT NULL AS partial
        FROM ids LEFT JOIN hands_by_t h USING(tournament)
        LEFT JOIN pokercraft_finishes s USING(tournament)
        LEFT JOIN tournament_finance f USING(tournament)
        LEFT JOIN partial_tournaments pt USING(tournament)""")


def metadata(row):
    return json.loads(row['evidence']) if row['evidence'] is not None else None


def consistent_metadata(row, meta):
    if not meta or nominal(meta[0]) is None:
        return False
    return not row['hand_start'] or (
        meta[1]<=row['hand_start'] and nominal(row['hand_buyin'])==nominal(meta[0])
        and nominal(row['hand_max'])==nominal(meta[0]))


def report(c, filters):
    return report_rows(tournament_rows(c), filters)


def report_rows(rows, filters):
    # Summary time, otherwise earliest recorded hand for coverage only.
    # Preserve the alpha.20 scope and valuation rules.
    selected=nominal(filters.get('buyin'))
    lo, hi = filters.get('date_from'), filters.get('date_to')
    known=0
    groups={}
    events=[]
    for row in rows:
        meta=metadata(row)
        started=meta[1] if meta else row['hand_start']
        limit=nominal(meta[0] if meta else row['hand_buyin'])
        if ((lo and (not started or started<lo)) or (hi and (not started or started>=hi))
                or (filters.get('buyin') and (selected is None or limit!=selected))):
            continue
        known+=1
        cost,payout=row['cost'],row['payout']
        if (row['conflict'] or cost is None or cost<=0 or payout is None or payout<0
                or not consistent_metadata(row,meta) or Decimal(cost)/100!=nominal(meta[0])):
            continue
        sums=groups.setdefault(cost,[0,0,0])
        sums[0]+=1
        sums[1]+=cost
        sums[2]+=payout
        events.append((started,row['tournament'],payout-cost))
    total=aggregate(sum(s[0] for s in groups.values()),sum(s[1] for s in groups.values()),sum(s[2] for s in groups.values()))
    graph=[[0,0]] if events else []
    running=0
    stride=max(1,(len(events)+1599)//1600)
    for i,(_,_,profit) in enumerate(sorted(events),1):
        running+=profit
        if i%stride==0 or i==len(events):
            graph.append([i,running])
    return dict(known=known,total=total,rows=[dict(buyin=cost,**aggregate(*s)) for cost,s in sorted(groups.items())],graph=graph)

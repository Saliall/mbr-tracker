"""Actual USD tournament results; independent of hand-stage and equity data."""
from decimal import Decimal, InvalidOperation
import json
import re

SCHEMA = """CREATE TABLE IF NOT EXISTS tournament_finance(
    tournament TEXT PRIMARY KEY, cost INTEGER, payout INTEGER, conflict INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tournament_cash_guard(
    tournament TEXT PRIMARY KEY, rank_floor INTEGER NOT NULL, cost_conflict INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS audit2_cash_guard_state(done INTEGER PRIMARY KEY CHECK(done=1));
"""

_AMOUNT = r'\$([0-9]{1,9}(?:[.,][0-9]{1,2})?)'
_COMPONENT = r'\$([0-9]{1,9}(?:[.,][0-9]{1,9})?)'
_COST = re.compile(r'Buy-in: ' + _COMPONENT + r'(?:\s*\+\s*' + _COMPONENT + r'){0,5}')
_PAYOUT = re.compile(r'You received a total of ' + _AMOUNT + r'\.')


def cents(value):
    return int(Decimal(value.replace(',', '.')) * 100)


def _components(lines):
    costs = [line for line in lines if line.startswith('Buy-in:')]
    if len(costs) == 1 and _COST.fullmatch(costs[0]):
        return sum(Decimal(x.replace(',', '.')) for x in re.findall(_COMPONENT, costs[0]))
    return None


def _parse_money(lines, components):
    payouts = [line for line in lines if line.startswith('You received a total of')]
    total = components * 100 if components is not None else None
    cost = int(total) if total and total == total.to_integral_value() else None
    payout = cents(m[1]) if len(payouts) == 1 and (m := _PAYOUT.fullmatch(payouts[0])) else None
    return (cost if cost and cost > 0 else None, payout, 0)


def parse_money(text):
    """Missing/ambiguous monetary fields remain NULL; zero is a valid payout."""
    lines = [line.strip() for line in text.splitlines()]
    return _parse_money(lines, _components(lines))


def merge(old, new):
    if old is None:
        return new
    if old[2] or new[2] or any(a is not None and b is not None and a != b for a,b in zip(old[:2],new[:2])):
        return (None, None, 1)
    return tuple(a if a is not None else b for a,b in zip(old[:2],new[:2])) + (0,)


_RANK = re.compile(r"\d+(?:st|nd|rd|th)\s*:\s*Hero,\s*\$([0-9]+(?:[.,][0-9]{1,2})?)")


def combine_evidence(old, new):
    # First three items are compatible with previous cost/payout/conflict rows.
    def guards(record):
        return record[3:] if record and len(record) == 5 else (0, 0)
    floor = max(guards(old)[0], guards(new)[0])
    bad_cost = max(guards(old)[1], guards(new)[1])
    cost, payout, conflict = merge(old[:3] if old else None, new[:3])
    if payout is not None and payout < floor or bad_cost and cost is not None:
        cost, payout, conflict = None, None, 1
    return cost, payout, conflict, floor, bad_cost


def extract(text, finish):
    lines = [line.strip() for line in text.splitlines()]
    components = _components(lines)
    cost,payout,conflict = _parse_money(lines, components)
    prize=next((m for line in text.splitlines() if (m:=_RANK.fullmatch(line.strip()))),None)
    # Format supports at most 999,999,999.99 USD total. Any rank above that
    # supplies the same impossible lower bound; never overflow SQLite INTEGER.
    floor=int(min(Decimal(prize[1].replace(",", ".")),Decimal(10**9))*100) if prize else 0
    # A parsed zero or sub-cent discrepancy is explicit evidence even when
    # the amount itself cannot be persisted as a positive integer of cents.
    bad_cost=int(finish is not None and components is not None and components != finish.buyin)
    if bad_cost:cost=None
    issue="; ".join(reason for value,reason in ((cost,"Missing or inconsistent buy-in components"),(payout,"Missing or malformed payout")) if value is None)
    if payout is not None and payout < floor:
        issue="Conflicting payout below recorded Hero rank prize"
    return (cost,payout,conflict,floor,bad_cost),issue


def collect(records, ident, text):
    from core import tournament_finish
    evidence=tournament_finish(text)
    value,issue=extract(text,evidence[1] if evidence else None)
    records[ident]=combine_evidence(records.get(ident),value)
    return issue


def retain(c, records):
    for ident, value in records.items():
        row=c.execute("""SELECT f.cost,f.payout,f.conflict,coalesce(g.rank_floor,0),coalesce(g.cost_conflict,0)
             FROM tournament_finance f LEFT JOIN tournament_cash_guard g USING(tournament)
             WHERE f.tournament=?""",(ident,)).fetchone()
        result=combine_evidence(tuple(row) if row is not None else None, value)
        c.execute('INSERT INTO tournament_finance VALUES(?,?,?,?) ON CONFLICT(tournament) DO UPDATE SET cost=excluded.cost,payout=excluded.payout,conflict=excluded.conflict WHERE cost IS NOT excluded.cost OR payout IS NOT excluded.payout OR conflict!=excluded.conflict',
                  (ident,*result[:3]))
        if any(result[3:]):
            c.execute("""INSERT INTO tournament_cash_guard VALUES(?,?,?) ON CONFLICT(tournament) DO UPDATE SET
                rank_floor=excluded.rank_floor,cost_conflict=excluded.cost_conflict
                WHERE rank_floor!=excluded.rank_floor OR cost_conflict!=excluded.cost_conflict""",(ident,*result[3:]))


def restore_cash_guards(c):
    """Only existing diagnostic source texts can prove a legacy floor/contradiction."""
    if c.execute("SELECT 1 FROM audit2_cash_guard_state").fetchone():return
    with c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM audit2_cash_guard_state").fetchone():return
        replay_constraints(c)
        c.execute("INSERT INTO audit2_cash_guard_state VALUES(1)")


def replay_constraints(c):
    from core import tournament_finish
    from store import saved_tournament_finish
    for raw, in c.execute("SELECT raw FROM summary_diagnostics"):
        try:proof=tournament_finish(raw)
        except ValueError:continue
        if not proof:continue
        ident,finish=proof
        if saved_tournament_finish(c,ident).get(ident)!=finish:continue
        if not c.execute("SELECT 1 FROM tournament_finance WHERE tournament=?",(ident,)).fetchone():continue
        (_,payout,_,floor,bad_cost),_=extract(raw,finish)
        conflict=int(payout is not None and payout<floor)
        # Do not backfill money from a diagnostic. Replay only constraints.
        if floor or bad_cost or conflict:retain(c,{ident:(None,None,conflict,floor,bad_cost)})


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
    records = {r[0]: tuple(r[1:]) for r in c.execute("""SELECT f.*,coalesce(guard.rank_floor,0),coalesce(guard.cost_conflict,0) FROM src.tournament_finance f
               LEFT JOIN src.tournament_cash_guard guard USING(tournament) JOIN groups_to_copy g ON g.t=f.tournament""")}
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

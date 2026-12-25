"""Chronological tournament-start sessions; no hand-time range selection."""
from datetime import datetime
from itertools import groupby
import json

import financial

STAMP = '%Y/%m/%d %H:%M:%S'


def parse_stamp(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, STAMP)
    except (ValueError,TypeError):
        return None


def chronology(c, gap=30):
    """Group adjacent known/observed starts; no artificial midnight split."""
    if type(gap) is not int or not 1<=gap<=1440:
        raise ValueError('Invalid session gap')
    unassigned=0
    ordered=[]
    for row in financial.tournament_rows(c):
        meta=financial.metadata(row)
        confirmed=financial.consistent_metadata(row,meta) and parse_stamp(meta[1]) is not None
        timestamp=parse_stamp(meta[1]) if confirmed else parse_stamp(row['hand_start'])
        if timestamp is None:
            unassigned+=1
            continue
        end=parse_stamp(row['hand_end'])
        complete=bool(confirmed and end is not None and end>=timestamp and
                      row['hands']>0 and row['hands']==row['timed'] and not row['partial'])
        ordered.append((timestamp,row['tournament'],row,confirmed,end,complete))
    ordered.sort(key=lambda i: (i[0],i[1]))
    groups=[]
    for entry in ordered:
        if not groups or (entry[0]-groups[-1][-1][0]).total_seconds()>gap*60:
            groups.append([])
        groups[-1].append(entry)
    return groups,unassigned


def summary(group):
    start,ident,_,confirmed,_,_=group[0]
    last=max((x[4] for x in group if x[4] is not None),default=None)
    complete=all(x[5] for x in group)
    span=int((last-start).total_seconds()) if complete and last is not None else None
    money=financial.report_rows((x[2] for x in group),{})
    return dict(id=ident,start=start.strftime(STAMP),start_confirmed=bool(confirmed),
                end=last.strftime(STAMP) if last is not None else None,
                timing_complete=complete,duration=span,tournaments=len(group),
                hands=sum(x[2]['hands'] for x in group),profit=money['total']['profit'],
                financial_count=money['total']['count'])


def index(c, gap=30):
    groups,unassigned=chronology(c,gap)
    return dict(sessions=[summary(group) for group in reversed(groups)],unassigned=unassigned)


def resolve(c, ident, gap=30):
    groups,_=chronology(c,gap)
    for group in groups:
        if group[0][1]==ident:
            return group
    raise ValueError('Session not found; refresh the archive')


def ids(group):
    return [x[1] for x in group]


def detail(c, group):
    # Reuse the original observed-prefix and denominator definitions.
    from explorer import observation, metrics
    picked=ids(group)
    rows=c.execute("""SELECT h.tournament,h.id,h.stage,h.played,h.buyin,h.bb,h.net,p.stack,h.level,h.table_size,fc.participants AS final_roster
        FROM hands h LEFT JOIN players p ON p.hand_id=h.id AND p.name='Hero'
        LEFT JOIN final_context fc ON fc.hand_id=h.id
        WHERE h.tournament IN (SELECT value FROM json_each(?))
        ORDER BY h.tournament,h.played,h.id""",(json.dumps(picked),))
    items={key:observation(c,list(group_rows)) for key,group_rows in groupby(rows,lambda r:r['tournament'])}
    for _,ident,row,_,_,_ in group:
        item=items.setdefault(ident,dict(outcome=None,status='Incomplete',rush=0))
        meta=financial.metadata(row)
        if financial.consistent_metadata(row,meta) and not item.get('place_conflict'):
            # All verified tournament places, including Rush busts. Do not
            # infer a Final start from place alone.
            item['place']=meta[3]
    outcomes=metrics(list(items.values()))
    info=summary(group)
    money=financial.report_rows((x[2] for x in group),{})
    hours=info['duration']/3600 if info['duration'] else None
    return dict(session=info,finance=money,outcomes=outcomes,
                profit_hour=money['total']['profit']/hours if hours and money['total']['count']==info['tournaments'] else None,
                tournaments_hour=info['tournaments']/hours if hours else None)

"""Fresh exact cents and cross-date/limit weighted ROI oracle for recorded USD results."""
from collections import defaultdict
from datetime import datetime,timedelta
from decimal import Decimal
from fractions import Fraction
import re
import sys
import sqlite3
from pathlib import Path
from .pot_oracle import members
import financial


def check(db,archive):
    grouped=defaultdict(list); seen={}
    amount=lambda s:Decimal(s.replace(',','.'))
    for content in members(Path(archive).read_bytes()):
        for raw in re.split(r'(?m)(?=^(?:Tournament #|Poker Hand #))',content):
            if not raw.startswith('Tournament #'): continue
            lines=[s.strip() for s in raw.splitlines() if s.strip()]
            tournament=lines[0].split('#',1)[1].split(',')[0]
            buyin=amount(re.search(r'Mystery Battle Royale \$([\d.,]+),',lines[0])[1])
            parts=next(x for x in lines if x.startswith('Buy-in:')).split(':',1)[1].split('+')
            cost=sum(amount(x.strip().removeprefix('$')) for x in parts)*100
            paid=amount(next(x for x in lines if x.startswith('You received a total of $')).split('$')[-1].removesuffix('.'))*100
            day=next(x for x in lines if x.startswith('Tournament started ')).split()[2]
            assert cost==buyin*100 and cost==int(cost) and paid==int(paid)
            record=(str(buyin.normalize()),day,int(cost),int(paid))
            if tournament in seen:
                assert seen[tournament]==record
                continue
            seen[tournament]=record
            for key in [(None,None),(record[0],None),(None,day),(record[0],day)]:
                grouped[key].append((cost,paid))
    c=sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
    rows=list(financial.tournament_rows(c))
    for (limit,day),values in grouped.items():
        cond={}
        if limit:cond['buyin']=limit
        if day:
            cond['date_from']=day
            cond['date_to']=(datetime.strptime(day,'%Y/%m/%d')+timedelta(days=1)).strftime('%Y/%m/%d')
        report=financial.report_rows(rows,cond);r=report['total']
        costs=sum(int(x) for x,_ in values);payouts=sum(int(x) for _,x in values);count=len(values)
        assert [r['count'],r['cost'],r['payout'],r['profit']]==[count,costs,payouts,payouts-costs]
        assert report['graph'][-1]==[count,payouts-costs]
        assert abs(r['average']-float(Fraction(payouts-costs,count)))<1e-10
        assert abs(r['roi']-float(Fraction(100*(payouts-costs),costs)))<1e-10
    print(dict(unique_results=len(seen),date_and_limit_scopes=len(grouped)))
    c.close()
if __name__=='__main__':check(*sys.argv[1:])

"""Capture shipped Decision State prefix records and check applicable independent action snapshots."""
import argparse
import collections
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from auditio import digest,freeze,gzwrite,readcsv,readj,writej
from diff import Ledger


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','gate','actual','stats','out'):p.add_argument('--'+key,required=True,type=Path)
    p.add_argument('--product',type=Path,default=Path(__file__).resolve().parents[2]);a=p.parse_args();freeze(a.gate,a.root)
    assert json.loads((a.actual/'capture.json').read_text())['gate_sha256']==digest(a.gate)
    sys.path.insert(0,str(a.product.resolve()));from decision_state import decisions
    E=collections.defaultdict(list)
    for e in readcsv(a.stats/'decisions.csv.gz'):
        if e['player']=='Hero':E[e['hand_id']].append(e)
    a.out.mkdir(parents=True,exist_ok=False);database=a.actual/'isolated/MBRTracker/tracker.sqlite3';errors=collections.Counter();n=0
    with closing(sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True)) as c,gzwrite(a.out/'actual.jsonl.gz') as f,gzwrite(a.out/'differences.jsonl.gz') as fd:
        l=Ledger(fd)
        for h,raw in c.execute('SELECT id,raw FROM hands WHERE stage=\'final\' ORDER BY id'):
            n+=1;rows=[];reason=None
            try:
                for d in decisions(raw):
                    hh=d['players']['Hero'];rows.append(dict(street=d['street'].title(),chips_before=hh['stack'],pot_before=d['pot'],amount_to_call=d['to_call'],live_to_price=hh['live'],price_before=d['price'],raise_legal=int(bool({'raise','bet'}&set(d['legal']))),live_n=sum(not v['folded'] for v in d['players'].values()),active_n=sum(not v['folded'] and v['stack']>0 for v in d['players'].values()),legal=d['legal'],action_index=d['action_index']))
            except (ValueError,TypeError,KeyError,IndexError) as err:reason=str(err);errors[reason]+=1
            rec={'id':h,'error':reason,'rows':rows};f.write(json.dumps(rec,separators=(',',':'))+'\n');l.eq('decision:origin-valid',h,None,reason)
            if reason:continue
            exp=E[h];l.eq('decision:count',h,len(exp),len(rows))
            for i,(e,r) in enumerate(zip(exp,rows)):
                for k in ('street','chips_before','pot_before','amount_to_call','live_to_price','price_before','raise_legal','live_n','active_n'):l.eq('decision:'+k,[h,i],e[k] if k=='street' else int(e[k]),r[k])
    writej(a.out/'summary.json',dict(final_hands=n,checked=l.checked,mismatches=l.counts,error_reasons=errors,total=sum(l.counts.values())));print(n,'Final;',dict(errors));return int(bool(l.counts))

if __name__=='__main__':raise SystemExit(main())

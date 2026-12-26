"""Как три уже существовавшие проверки III обрабатывают ровно те же случаи."""
from pathlib import Path
import sys
from independent.gap import shove
from independent.layers import side
from independent.button import hand
from independent.cash import load
from independent.places import summary
import store
import financial
from audit3.math import ledgers

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'audit3'/'stats'),str(root/'audit3'/'qa')]
import rawhh
from postfreeze_diagnostic import postfreeze
from validate import parse as referee
from rules import Invalid
from financial_checks import financial as qa_cash


def dollars():
    base=summary(3, cost='$0.50 + $0.08 + $0.42', buyin='1.00')
    ranks=[]
    for i in range(1,19):
        name='Hero' if i==3 else 'P'+str(i)
        suffix={1:'st',2:'nd',3:'rd'}.get(i,'th')
        ranks.append(f"{i}{suffix}: {name}, ${max(0,5-i) if i<=3 else 0}.00")
    return base.replace('3rd: Hero, $0.00','Total Prize Pool: $9.00\n'+'\n'.join(ranks))


if __name__ == '__main__':
    missing=shove().replace('S: folds\n','')
    for raw in (shove(),missing,side(),side(True)):
        ledger=postfreeze(rawhh.parse(raw))
        stats=[ledger.get(('Hero',k)) for k in ('3bet','Call direct push','W$SD')]
        try:
            referee(raw)
            status='accepted'
        except Invalid as exc:
            status=str(exc)
        print('postfreeze',stats,'referee',status)
    print('empty button, stats parser',rawhh.parse(hand(4)).pos)
    for scale,raw in ((1,dollars()),(100,dollars().replace('.00',',00').replace('$0.','$0,'))):
        c=store.connect(':memory:')
        load(c,raw)
        t=financial.report(c,{})['total']
        m=ledgers.summary(raw)
        q=qa_cash(raw)
        print('product cents',t['cost'],t['payout'],'math cents',m['cost_cents'],m['payout_cents'],
              'QA dollars',q[0],q[3], 'ROI',m['roi_pct'])
        assert t['cost']==100 and t['payout']==200 and t['roi']==100
        assert m['cost_cents']==scale*100 and m['payout_cents']==scale*200
        assert q[0]==scale and q[3]==scale*2
        c.close()

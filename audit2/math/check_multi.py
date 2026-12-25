"""Usage: python -m audit2.math.check_multi path/to/private.zip. Aggregates only."""
import sys
import re
import json
from pathlib import Path
from collections import Counter
from .pot_oracle import members,read,claims,value
from core import parse
from ev import adjusted


def run(path,flop_limit=6):
    counts=Counter(); totals=Counter(); worst=0
    for txt in members(path.read_bytes()):
        if not txt.startswith('Poker Hand #'):continue
        for raw in re.split(r'(?m)(?=^Poker Hand #)',txt):
            if not raw.strip():continue
            counts['raw']+=1
            if '*** RIVER' not in raw or raw.count(': shows [')<2:continue
            result=read(raw)
            if not result:continue
            b,board,cards,paid,refund,won=result
            key=f'{len(b)}-street';totals[key]+=1
            if len(b) not in (3,4) or (len(b)==3 and counts[key]>=flop_limit):continue
            groups=claims(paid,cards)
            expectation,combos=value(cards,b,groups)
            ev,status=adjusted(parse(raw))
            assert status=='adjusted'
            delta=abs(ev-float(expectation-paid['Hero']))
            assert delta<1e-8, 'closed multiway EV disagrees with raw-only oracle'
            counts[key]+=1;counts['boards']+=combos
            counts['sidepots']+=len(groups)>1;counts['refunded']+=bool(refund)
            counts['dead_chips']+=any(paid[n] for n in paid if n not in cards)
            counts['split_on_actual_board']+=len(won)>1
            worst=max(worst,delta)
    return dict(eligible=dict(totals),checked=dict(counts),maximum_absolute_chip_error=worst)

if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=2))

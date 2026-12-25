"""Run from any candidate checkout: PYTHONPATH=. python path/to/cross_review.py. No private inputs.
Exhaustively enumerate per-pot tie placements; vary physical-pot dead caps, partitions and guarantees.
"""
from collections import Counter
from itertools import product
import json
from types import SimpleNamespace
from unittest.mock import patch

import ev


def run():
    seen=Counter()
    # Masks 7 and 3 have equal best hands. Independent conservative room rule permits
    # every division of the remainder among tied winners, including all to one seat.
    players=[None]*3
    def value(p,b,masks,amounts):return sum(x/m.bit_count() for x,m in zip(amounts,masks))
    for side,dead,a,b,g in product(range(2,9),range(1,5),(3,4),(1,3),[0,2]):
        main=a+b+dead
        vals=[]
        for psize,n in [(main,3),(side,2)]:
            base,rem=divmod(psize,n)
            # Enumerate each labelled leftover chip's owner directly, NOT floor/ceil intervals.
            vals.append({base+owners.count(0) for owners in product(range(n),repeat=rem)})
        for recorded in range(-1,main+side+2):
            possible={side_award for main_award,side_award in product(*vals) if main_award+side_award==recorded}
            fake=SimpleNamespace(board=[],hero=SimpleNamespace(won=recorded+g))
            with patch.object(ev,'payout',value):
                try:got=ev.mixed_award(fake,players,[(7,a),(7,b),(7,dead)],[(3,side)],g,validate=True)
                except ev.InconsistentMixedAward:
                    assert not possible;seen['inconsistent']+=1
                else:
                    assert possible and (got==next(iter(possible)) if len(possible)==1 else got is None)
                    seen['unique' if len(possible)==1 else 'ambiguous']+=1
    return seen

if __name__=='__main__':print(json.dumps(run(),indent=2))

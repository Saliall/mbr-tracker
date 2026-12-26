"""Два пути классификации. Изолируем регрессию BB от номера уровня и стеков."""
import explorer
from independent.preflop import imported
from independent.places import summary


def fold(i, capacity, seats, stack, blind, label, level):
    sb=blind//2
    extra=''.join(f'Seat {s}: P{s} (600 in chips)\n' for s in range(3,seats+1))
    out=''.join(f'P{s}: folds\n' for s in range(3,seats+1))
    return f"""Poker Hand #BR500{i}: Tournament #104, Mystery Battle Royale $1 Hold'em No Limit - Level{level}({sb}/{blind}(0)) - 2026/01/01 10:0{i}:00
Table '{label}' {capacity}-max Seat #{seats if seats>2 else 1} is the button
Seat 1: Hero ({stack} in chips)
Seat 2: B (500 in chips)
{extra}Hero: posts small blind {sb}
B: posts big blind {blind}
*** HOLE CARDS ***
Dealt to Hero [3s 2d]
{out}Hero: folds
Uncalled bet ({sb}) returned to B
B collected {blind} from pot
*** SUMMARY ***
Total pot {blind} | Rake 0"""


if __name__ == '__main__':
    for chain in (False,True):
        for bb,level in ((20,3),(10,3),(20,1)):
            a=fold(1,5,3,200,20,'R',2)
            b=fold(2,3 if chain else 2,3 if chain else 2,190,bb,'T' if chain else 'R',level)
            z=fold(3,9 if chain else 5,4,190-bb//2,40,'F' if chain else 'R',4)
            c=imported((summary(3)+'\n' if chain else '')+a,b,z)
            r=c.execute("""SELECT stage,ev_status,(SELECT count(*) FROM stats WHERE hand_id=hands.id AND name='Hero')
                           FROM hands WHERE id='BR5002'""").fetchone()
            profile=explorer.explore(c,{'stage':'rush','profile_only':True})
            print('chain',chain,'bb',bb,'level',level,tuple(r),profile['stats']['VPIP'])
            assert r[0]==('unknown' if level==1 else 'rush')
            c.close()

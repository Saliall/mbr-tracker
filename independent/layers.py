"""Два банка, 42 ривера. Проверка обычного и противоречивого распределений."""
from fractions import Fraction
from math import isclose
from independent.preflop import imported
import explorer
import decision_state


def side(swap=False, deep=False):
    stack = 200 if deep else 90
    ending = '' if deep else ' and is all-in'
    river = 'S: checks\nHero: checks\n' if deep else ''
    winner = 'S' if swap else 'Hero'
    return f"""Poker Hand #BR93{int(deep)}{int(swap)}: Tournament #104, Mystery Battle Royale $1 Hold'em No Limit - Level1(5/10(0)) - 2026/01/01 10:03:00
Table '104' 9-max Seat #1 is the button
Seat 1: A (40 in chips)
Seat 2: S ({stack} in chips)
Seat 3: Hero ({stack} in chips)
S: posts small blind 5
Hero: posts big blind 10
*** HOLE CARDS ***
Dealt to Hero [As Ad]
A: calls 10
S: calls 5
Hero: checks
*** FLOP *** [Ah Kc Qh]
S: checks
Hero: checks
A: checks
*** TURN *** [Ah Kc Qh] [2s]
S: checks
Hero: checks
A: bets 30 and is all-in
S: raises 50 to 80{ending}
Hero: calls 80{ending}
*** RIVER *** [Ah Kc Qh 2s] [Qc]
{river}*** SHOWDOWN ***
A: shows [Qs Qd]
S: shows [Ks Kd]
Hero: shows [As Ad]
A collected 120 from pot
{winner} collected 100 from pot
*** SUMMARY ***
Total pot 220 | Rake 0"""


if __name__ == '__main__':
    main = 120 * Fraction(40,42)
    extra = 100 * Fraction(41,42)
    for deep in (False,True):
        for swap in (False,True):
            raw = side(swap,deep)
            decision_state.decisions(raw)
            c = imported(raw)
            actual = tuple(c.execute('SELECT net,ev,ev_status FROM hands').fetchone())
            diag = list(c.execute('SELECT reason FROM ev_diagnostics'))
            result = explorer.explore(c,{'stage':'final','profile_only':True})
            wsd = result['stats']['W$SD']
            print(deep,swap,actual, [d[0] for d in diag],wsd,result['summary']['bb100'])
            assert actual[0] == (-90 if swap else 10)
            assert wsd == [int(not swap),1]
            if deep and swap:
                assert actual[2]=='unresolved' and diag[0][0]=='inconsistent_mixed_award'
            else:
                assert isclose(actual[1], float(main+(100 if deep else extra)-90))
                assert actual[2]=='adjusted' and not diag
            c.close()

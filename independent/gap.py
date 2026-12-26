"""Два текста с одинаковыми деньгами. Один потерял только строку фолда."""
from independent.preflop import imported
import decision_state


def shove(size=5):
    return f"""Poker Hand #BR71{size}: Tournament #102, Mystery Battle Royale $1 Hold'em No Limit - Level1(5/10(0)) - 2026/01/01 10:01:00
Table '102' {size}-max Seat #1 is the button
Seat 1: A (50 in chips)
Seat 2: S (200 in chips)
Seat 3: Hero (200 in chips)
S: posts small blind 5
Hero: posts big blind 10
*** HOLE CARDS ***
Dealt to Hero [As Ad]
A: raises 40 to 50 and is all-in
S: folds
Hero: calls 40
*** FLOP *** [Ah Ac 2d]
*** TURN *** [Ah Ac 2d] [7s]
*** RIVER *** [Ah Ac 2d 7s] [9h]
*** SHOWDOWN ***
A: shows [Kd Kc]
Hero: shows [As Ad]
Hero collected 105 from pot
*** SUMMARY ***
Total pot 105 | Rake 0"""


def probe(raw):
    try:
        decision_state.decisions(raw)
        replay = 'accepted'
    except ValueError as exc:
        replay = str(exc)
    c = imported(raw)
    row = tuple(c.execute('SELECT net,ev,ev_status FROM hands').fetchone())
    stats = dict(c.execute("SELECT stat,printf('%d/%d',hits,opps) FROM stats WHERE name='Hero'"))
    result = [stats.get(k) for k in ('3bet','Push','Call direct push','Call push','Call vs open')]
    print(replay, row, result)
    c.close()
    return replay, row, result


if __name__ == '__main__':
    for size in (5,9):
        ok = probe(shove(size))
        bad = probe(shove(size).replace('S: folds\n',''))
        assert ok[0] == 'accepted' and bad[0] != 'accepted'
        assert ok[2] == [None,None,'1/1','1/1','1/1']
        assert bad[2] == ['0/1','0/1',None,'1/1','1/1']

"""Запуск из корня: python -m independent.preflop"""
from pathlib import Path
from tempfile import TemporaryDirectory
import decision_state
import store


def imported(*hands):
    c = store.connect(':memory:')
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'cases.txt'
        path.write_text('\n\n'.join(hands), encoding='utf-8')
        counts, errors = store.import_paths(c, [path])
        assert not errors and c.execute('SELECT count(*) FROM hands').fetchone()[0] == len(hands), (counts, errors)
    return c


def short(target, size=5):
    return f"""Poker Hand #BR{size}{target}: Tournament #101, Mystery Battle Royale $1 Hold'em No Limit - Level1(5/10(0)) - 2026/01/01 10:00:00
Table '101' {size}-max Seat #1 is the button
Seat 1: Hero (200 in chips)
Seat 2: S (200 in chips)
Seat 3: B ({target} in chips)
S: posts small blind 5
B: posts big blind 10
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Hero: raises 20 to 30
S: calls 25
B: raises {target-30} to {target} and is all-in
Hero: calls {target-30}
S: calls {target-30}
*** FLOP *** [Ah Ac 2d]
S: checks
Hero: checks
*** TURN *** [Ah Ac 2d] [7s]
S: checks
Hero: checks
*** RIVER *** [Ah Ac 2d 7s] [9h]
S: checks
Hero: checks
*** SHOWDOWN ***
Hero: shows [As Ad]
Hero collected {target*3} from pot
*** SUMMARY ***
Total pot {target*3} | Rake 0"""


if __name__ == '__main__':
    for size in (5, 9):
        for target, reopen in ((49, False), (50, True)):
            raw = short(target, size)
            state = decision_state.decisions(raw)[1]
            c = imported(raw)
            ledger = {k: (h, o) for k,h,o in c.execute("SELECT stat,hits,opps FROM stats WHERE name='Hero'")}
            print(size, target, state['legal'], {k: ledger.get(k) for k in ('4bet','Call vs 3bet','Push')})
            assert state['can_raise'] is reopen
            assert ledger.get('4bet') == ((0,1) if reopen else None)
            assert ledger['Call vs 3bet'] == (1,1) and ledger['Push'] == (0,1+int(reopen))
            c.close()

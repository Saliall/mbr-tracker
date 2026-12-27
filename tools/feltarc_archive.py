"""Generate offline QA data using actual import. No real players or archives."""
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from random import Random
import sys
import re
from tempfile import TemporaryDirectory
import store
from tests.test_decision_state import archive
from tests.test_financial import summary
from tools.representative import template, FLOP, TURN, RIVER
from tools.range_lab_smoke import HAND


def histories():
    fold = 'BTN: raises 20 to 40\nSB: folds\nHero: folds\nUncalled bet (20) returned to BTN'
    call = 'BTN: raises 20 to 40\nSB: folds\nHero: calls 20\n' + FLOP + '\nHero: checks\nBTN: bets 40\n'
    seats = dict.fromkeys(['BTN', 'SB', 'Hero'], 500)
    yield archive(seats, fold, 50, 'BTN', 5)
    yield archive(seats, call + 'Hero: folds\nUncalled bet (40) returned to BTN', 90, 'BTN', 5)
    yield archive(seats, call + 'Hero: raises 80 to 120\nBTN: folds\nUncalled bet (80) returned to Hero', 170, size=5)
    yield archive(seats, call+'Hero: calls 40\n'+TURN+'\nHero: checks\nBTN: checks\n'+RIVER+'\nHero: checks\nBTN: checks\n*** SHOWDOWN ***\nBTN: shows [Ks Kd]', 170, size=5)
    yield HAND
    for name in ('walk', 'rush-postflop', 'rush-showdown', 'final-river', 'four-way', 'split'):
        yield template(name, 1)
    yield template('rush-showdown', 1).replace('[As Ad]','[Qs Qd]').replace('Hero collected','V collected')


def generate(path, count):
    rng = Random(5019)
    deck = [r+s for r in 'AKQJT98765432' for s in 'shdc' if r+s not in '2c 3c 4d Jh 9h 4c 2d 7s']
    pool = list(histories())
    candidates = rng.choices(range(len(pool)), weights=[20,13,9,7,16,6,3,7,5,4,3,10], k=count)
    start = datetime(2026,1,1,16)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.touch(exist_ok=False)
    with TemporaryDirectory() as d, closing(store.connect(path)) as c:
        raw = Path(d)/'synthetic.txt'
        finishes = []
        for offset in range(0,count,1500):
            hands = []
            for i, index in enumerate(candidates[offset:offset+1500],offset):
                stamp = (start+timedelta(days=i//300, seconds=i%300*38)).strftime('%Y/%m/%d %H:%M:%S')
                tournament = 100000+i//25
                if i%25==0:
                    payout = rng.choice(['$0']*6+['$1.30','$1.80','$2.75','$5'])
                    finishes.append(summary(tournament, payout=payout, date=stamp))
                body = pool[index]
                if index in (0,1,2,4,5,6):
                    body = re.sub(r'Dealt to Hero \[.*?\]', 'Dealt to Hero ['+' '.join(rng.sample(deck,2))+']',body)
                head, rest = body.split('\n',1)
                head = re.sub(r'BR\d+: Tournament #\d+,.*? Hold', f'BR{i+1}: Tournament #{tournament}, Mystery Battle Royale $1 Hold',head)
                hands.append(head.split(' - 2026')[0]+' - '+stamp+'\n'+rest)
            raw.write_text('\n'.join(hands), encoding='utf8')
            result, errors = store.import_paths(c,[raw])
            assert not errors and sum(result.values())==len(hands), (errors[:1],result)
            print(offset+len(hands), result, flush=True)
        paths = []
        for i, body in enumerate(finishes):
            item = Path(d)/f'summary-{i}.txt'
            item.write_text(body, encoding='utf8')
            paths.append(item)
        result, errors = store.import_paths(c, paths)
        assert not errors, errors[:2]
        print(result)
        print(c.execute('select stage,count(*) from hands group by stage').fetchall())
        c.execute('PRAGMA wal_checkpoint(TRUNCATE)')


if __name__ == '__main__':
    generate(Path(sys.argv[1]), int(sys.argv[2]))

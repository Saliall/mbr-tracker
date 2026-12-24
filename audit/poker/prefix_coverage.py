"""Private archive local validator. Print aggregate categories only (no raw, IDs, paths)."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

from decision_state import decisions


def scan(path):
    counts = Counter()
    with sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True) as db:
        for stage, raw in db.execute('SELECT stage,raw FROM hands'):
            try:
                states = decisions(raw)
            except (ValueError, KeyError, TypeError, IndexError) as err:
                # Do not log exceptions that might contain player or hand IDs.
                safe = {'invalid call', 'inactive actor', 'invalid return', 'invalid post',
                        'invalid raise', 'missing or out-of-turn action', 'incomplete runout',
                        'unclosed betting round', 'unanswered all-in', 'duplicate action'}
                reason = str(err) if str(err) in safe else "other"
                counts[f'{stage}:reject:{reason}'] += 1
            else:
                counts[f'{stage}:validated'] += 1
                if states and states[0]['stage'] != stage:
                    counts[f'{stage}:raw_stage_differs_from_database'] += 1
    return dict(sorted(counts.items()))


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('database')
    print(json.dumps(scan(a.parse_args().database)))

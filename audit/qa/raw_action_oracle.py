"""Independent, aggregate-only verification from original PokerCraft histories.

Run with --db PRIVATE_COPY --zip ORIGINAL (can repeat). No private record is
written. Registry stage is not used as oracle: only explicit 5/9-max histories
are included. Missing showdown proof is kept distinct from a definite miss.
"""
from collections import Counter
from contextlib import closing
from io import BytesIO
from pathlib import Path
import argparse
import json
import re
import sqlite3
import sys
import zipfile


STATS = ('VPIP', 'PFR', 'WWSF', 'WTSD', 'W$SD')
BOARD = re.compile(r'^\*\*\* (FLOP|TURN|RIVER) \*\*\*', re.M)
MOVE = re.compile(r'^(.+?): (folds|checks|calls|raises|bets)\b(?: ([\d,]+))?(?: to ([\d,]+))?')
SEATS = re.compile(r'^Seat \d+: (.+?) \(([\d,]+) in chips\)$', re.M)


def entire_texts(blob):
    with zipfile.ZipFile(BytesIO(blob)) as z:
        for entry in z.infolist():
            n = entry.filename.lower()
            if n.endswith('.zip'):
                yield from entire_texts(z.read(entry))
            elif n.endswith('.txt'):
                yield z.read(entry).decode('utf-8-sig').replace('\r\n', '\n')


def chips(amount):
    return int(amount.replace(',', ''))


def observation(raw):
    """Only player-level frequencies (one hit or miss per qualifying hand)."""
    body = raw.split('*** SUMMARY ***')[0]
    before, _, after = body.partition('*** HOLE CARDS ***')
    stack = {name: chips(value) for name, value in SEATS.findall(before)}
    live = set(stack)
    invest = Counter()
    dead_ante = Counter()
    seen_action = False
    for name, posting, amount in re.findall(
        r'^(.+?): posts (small blind|big blind|the ante) ([\d,]+)', before, re.M
    ):
        stack[name] -= chips(amount)
        if posting != 'the ante':
            invest[name] += chips(amount)
        else:
            dead_ante[name] += chips(amount)
    street = 0
    saw_flop = False
    opportunity = voluntary = raise_hit = False
    for line in after.splitlines():
        if line.startswith('*** FLOP'):
            saw_flop = 'Hero' in live
            street = 1
        if line.startswith(('*** TURN', '*** RIVER')):
            street += 1
        if street == 0 and line.startswith('Uncalled bet ('):
            m = re.fullmatch(r'Uncalled bet \(([\d,]+)\) returned to (.+)', line)
            stack[m[2]] += chips(m[1])
            others=live-{m[2]}
            is_ante=(not seen_action and len(others)==1 and
                     all(stack[n]==0 and invest[n]==0 for n in others) and
                     chips(m[1])==dead_ante[m[2]]-dead_ante[next(iter(others))] and
                     chips(m[1])!=invest[m[2]])
            if is_ante:
                dead_ante[m[2]]-=chips(m[1])
            else:
                invest[m[2]]-=chips(m[1])
        m = MOVE.match(line)
        if not m:
            continue
        seen_action = True
        actor, verb, amount, to = m.groups()
        if street == 0:
            still_betting = [p for p in live if p != actor and stack[p] > 0]
            if actor == 'Hero' and stack[actor] > 0 and (
                still_betting or any(invest[p] > invest[actor] for p in live if p != actor)
            ):
                opportunity = True
                voluntary |= verb in ('calls', 'raises')
                raise_hit |= verb == 'raises'
            if verb in ('calls', 'raises'):
                added = chips(to) - invest[actor] if to else chips(amount)
                invest[actor] += added
                stack[actor] -= added
        if verb == 'folds':
            live.discard(actor)
    out = {}
    if opportunity:
        out.update(VPIP=int(voluntary), PFR=int(raise_hit))
    if saw_flop:
        won = bool(re.search(r'^Hero collected ([1-9][\d,]*) from pot$', body, re.M))
        out['WWSF'] = int(won)
        if 'Hero' not in live or len(live) < 2:
            out['WTSD'] = 0
        elif (re.search(r'^\*\*\* SHOW ?DOWN \*\*\*', body, re.M)
              or re.search(r'^.+?: shows \[', body, re.M)):
            out['WTSD'] = 1
            out['W$SD'] = int(won)
        else:
            # Unknown here instead of guessing at closed betting in truncated inputs.
            out['skip_unknown_showdown'] = 1
    return out


def _read_inputs(paths):
    stages = {'rush': {}, 'final': {}}
    unknown = set()
    for path in paths:
        for text in entire_texts(path.read_bytes()):
            for raw in re.split(r'(?m)(?=^Poker Hand #)', text):
                if not raw.startswith('Poker Hand #'):
                    continue
                ident = re.match(r'^Poker Hand #(BR\d+):', raw)[1]
                cap = int(re.search(r"^Table '[^']+' (\d+)-max", raw, re.M)[1])
                stage = {5:'rush', 9:'final'}.get(cap)
                if not stage:
                    unknown.add(ident)
                    continue
                assert ident not in stages[stage], 'duplicate source ID'
                stages[stage][ident] = observation(raw)
    return stages, unknown


def verify(db, paths, *, full_pages=True):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from explorer import explore
    from night_stats import detail
    from line_filters import register
    raw, unknown = _read_inputs(paths)
    report = {'direct':{k:len(v) for k,v in raw.items()}, 'inferred_omitted':len(unknown),
              'exact_source_universe':False, 'page_sets_checked':0, 'ledger_sets_checked':0,
              'matrix_profile_checks':0, 'results':{}, 'mismatches':[]}
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)) as c:
        c.row_factory = sqlite3.Row
        register(c)
        actual_universe = {r[0] for r in c.execute('SELECT id FROM hands')}
        expected_universe = set(raw['rush']) | set(raw['final']) | unknown
        report['exact_source_universe'] = actual_universe == expected_universe
        for stage, group in raw.items():
            report['results'][stage] = {}
            profile = explore(c, {'stage':stage, 'profile_only':True})['stats']
            for stat in STATS:
                skip = unknown | {i for i,f in group.items()
                                  if stat in ('WTSD','W$SD') and f.get('skip_unknown_showdown')}
                lookup = dict(c.execute(
                    "SELECT s.hand_id,s.hits FROM stats s JOIN hands h ON h.id=s.hand_id "
                    "WHERE s.name='Hero' AND s.stat=? AND s.opps=1 AND h.stage=?", (stat, stage)))
                original = {i:f[stat] for i,f in group.items() if stat in f}
                hm = len({i for i in lookup.keys() & original.keys() if lookup[i] != original[i]})
                missing = len(original.keys()-lookup.keys())
                extra = len(lookup.keys()-original.keys()-skip)
                if missing or extra or hm:
                    report['mismatches'].append([stage,stat,'raw/ledger',missing,extra,hm])
                report['ledger_sets_checked'] += 1
                obs = detail(c, {'stage':stage,'stat':stat})
                total = [sum(original.values()), len(original)]
                skipped = [sum(v for i,v in lookup.items() if i in skip), len(lookup.keys()&skip)]
                expected = [n + s for n,s in zip(total,skipped)]
                if expected != list(profile.get(stat,[0,0])) or expected != [obs['hits'],obs['opportunities']]:
                    report['mismatches'].append([stage,stat,'matrix/profile totals'])
                report['matrix_profile_checks'] += 1
                report['results'][stage][stat] = total
                if full_pages:
                    for mode in ('hits','missed','opportunities'):
                        selected = {i for i,v in original.items()
                                    if mode=='opportunities' or v==int(mode=='hits')}
                        check_pages(c,stage,stat,mode,skip,selected,explore,report)
    return report


def check_pages(c,stage,stat,mode,skip,selected,explore,report):
    actual = []
    offset = 0
    while True:
        page = explore(c,{'stage':stage,'stat':stat,'stat_outcome':mode,'page':True,'offset':offset})
        batch = [r['id'] for r in page['rows']]
        actual.extend(batch)
        offset += len(batch)
        if offset >= page['count'] or not batch:
            break
    actual_set = set(actual)-skip
    if len(actual)!=page['count'] or len(set(actual))!=len(actual) or actual_set!=selected:
        report['mismatches'].append([stage,stat,mode,len(selected-actual_set),len(actual_set-selected)])
    report['page_sets_checked'] += 1


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,required=True)
    p.add_argument('--zip',type=Path,action='append',required=True)
    p.add_argument('--ledger-only',action='store_true',help='Skip repeated page requests, not raw-to-ledger comparisons.')
    a = p.parse_args()
    result = verify(a.db,a.zip,full_pages=not a.ledger_only)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    sys.exit(int(not result['exact_source_universe'] or bool(result['mismatches'])))

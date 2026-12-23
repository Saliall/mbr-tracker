"""Synthetic buy-ins and missing dealt cards: do not infer real room availability."""
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import store
from desktop import overview
from explorer import explore
from night_stats import detail
from hand_replay import load_replay


def one_hand(ident, tour, label, stage, class_known):
    table = 9 if stage == 'final' else 5
    dealt = 'Dealt to Hero [As   Ad]' if class_known else 'Dealt to Hero'
    return f"""Poker Hand #BR{ident}: Tournament #{tour}, Mystery Battle Royale ${label} Hold'em No Limit - Level1(10/20(0)) - 2026/01/01 00:01:00
Table '1' {table}-max Seat #1 is the button
Seat 1: Hero (100 in chips)
Seat 2: V (100 in chips)
Hero: posts small blind 10
V: posts big blind 20
*** HOLE CARDS ***
{dealt}
Hero: raises 80 to 100 and is all-in
V: folds
Uncalled bet (80) returned to Hero
Hero: shows [As Ad]
Hero collected 40 from pot
*** SUMMARY ***
Total pot 40 | Rake 0
"""


class ArchiveBoundaries(unittest.TestCase):
    def test_numeric_limits_and_dealt_vs_later_revealed_cards(self):
        with tempfile.TemporaryDirectory() as work, closing(store.connect(':memory:')) as c:
            hands, expect = [], {}
            for n, value in enumerate(('0.25', '1', '3', '10', '25'), 1):
                for stage_index, stage in enumerate(('rush', 'final')):
                    ids = [1000+n*10+2*stage_index+i for i in range(2)]
                    expect[value, stage] = ['BR'+str(i) for i in ids]
                    for i, ident in enumerate(ids):
                        label = value if not i else f'{float(value):.3f}'
                        hands.append(one_hand(ident,n,label,stage,class_known=not i))
            path = Path(work)/'fixture.txt'
            path.write_text('\n'.join(hands), encoding='utf-8')
            counts, errors = store.import_paths(c, [path])
            self.assertEqual((counts,errors),({'rush':10,'final':10},[]))
            self.assertEqual(overview(c)['choices'],['0.25','1','3','10','25'])
            for (limit, stage), (dealt, shown) in expect.items():
                with self.subTest(stage=stage,buyin=limit):
                    q = dict(stage=stage, buyin=f'{float(limit):.4f}', bb_from=20, bb_to=20, stat='RFI')
                    m = detail(c,q)
                    self.assertEqual((m['hits'],m['opportunities'],m['known_hands'],m['known_hits']), (2,2,1,1))
                    self.assertEqual(m['classes'],{'AA':dict(hands=1,hits=1,opportunities=1)})
                    history=lambda f:{r['id'] for r in explore(c,{**q,'page':True,**f})['rows']}
                    self.assertEqual(history({'stat_outcome':'hits'}), {dealt,shown})
                    self.assertEqual(history({'popup_scope':{'holding':'AA'}}), {dealt})
                    self.assertEqual(history({'popup_scope':{'holding':'AKs'}}), set())
                    self.assertEqual(history({'hero_card':'As','hero_card2':'Ad'}), {dealt})
                    self.assertEqual(history({'bb_from':21,'bb_to':22}), set())
                    self.assertEqual(history({'stat_outcome':'missed'}), set())
                    replay=load_replay(c,shown)
                    self.assertFalse(any(f['hero_cards'] for f in replay['frames'] if f['event']['kind']=='raises'))
                    self.assertEqual(set(replay['frames'][-1]['hero_cards']),{'As','Ad'})

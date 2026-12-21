"""Adapter checks for the Qt host on top of the unchanged alpha.2.1 core."""
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from contextlib import closing

from desktop import run, store
from tests.fixtures import allin, walk

PARTIAL = allin(3).replace('SB: folds', 'SB: folds\nSB: shows [5c]')


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        patcher = patch.dict(os.environ, LOCALAPPDATA=self.folder.name)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.sample = Path(self.folder.name, 'hands.txt')
        self.sample.write_text(walk(1) + '\n' + allin(2) + '\n' + PARTIAL, encoding='utf8')

    def test_final_is_separate(self):
        self.sample.write_text(walk(4).replace('5-max', '9-max'), encoding='utf8')
        run('import', [str(self.sample)])
        data = run('report', {'position': 'BB'})
        self.assertEqual(data['summary']['n'], 0)
        self.assertEqual(data['final']['total']['n'], 1)
        self.assertEqual(sum(r['chips'] for r in data['final']['positions'].values()),
                         data['final']['total']['chips'])

    def test_report_matches_core(self):
        counts, errors = run('import', [str(self.sample)])
        self.assertEqual(errors, [])
        self.assertEqual(counts['rush'], 3)
        self.assertEqual(run('import', [str(self.sample)])[0]['duplicates'], 3)
        with closing(store.connect(migrate=False)) as db:
            for filters in (
                {},
                {'position': 'BB'},
                {'min_bb': '10', 'max_bb': '101'},
                {'buyin': '1', 'level': '1'},
                {'date_to': '1990/01/01'},
            ):
                data = run('report', filters)
                summary, stats = store.report(db, **filters)
                self.assertEqual(data['summary'], summary)
                self.assertEqual(data['stats'], stats)
                self.assertEqual(data['graph'][-1], [summary['n'], *store.graph(db, **filters)[-1]])
                self.assertEqual(
                    [row['id'] for row in data['rows']],
                    [row['id'] for row in store.list_hands(db, **filters)],
                )
                self.assertEqual(sum(data['volume']), summary['n'])
                self.assertFalse(data['needs'])
                self.assertEqual(data['analysis'], store.ANALYSIS_VERSION)
            self.assertEqual(run('status', None)['totals'], {'rush': 3})

    def test_partial_reveal_is_exposed(self):
        # Revealed cards must not leak into earlier steps.
        run('import', [str(self.sample)])
        frames = run('replay', 'BR3')['frames']
        first=next(i for i,f in enumerate(frames) if f.get('shown_cards', {}).get('SB'))
        self.assertEqual(frames[first]['event']['kind'],'show')
        self.assertTrue(all('SB' not in f.get('shown_cards', {}) for f in frames[:first]))
        self.assertEqual(frames[-1]['shown_cards']['SB'], ['5c'])
        self.assertEqual(frames[-1]['hero_cards'], ['As', 'Ad'])

    def test_replay_keeps_original_text(self):
        run('import', [str(self.sample)])
        replay = run('replay', 'BR1')
        self.assertEqual(replay['raw'].strip(), self.sample.read_bytes().decode('utf8').split('Poker Hand #BR2')[0].strip())
        self.assertEqual(replay['frames'][-1]['event']['kind'], 'collect')
        self.assertIn('Hero', [seat['name'] for seat in replay['seats']])
        with self.assertRaises(ValueError):
            run('replay', 'BR404')

    def test_schema_migration_is_reported(self):
        run('import', [str(self.sample)])
        with closing(store.connect(migrate=False)) as db:
            db.execute('PRAGMA user_version=1')
        self.assertTrue(run('status', None)['needs'])
        events = []
        data = run('report', {}, events.append)
        self.assertEqual(data['summary']['n'], 3)
        self.assertEqual(events[-1], {'reanalyzed': 3, 'total': 3})
        self.assertFalse(run('status', None)['needs'])
        with closing(store.connect(migrate=False)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], store.ANALYSIS_VERSION)

    def test_unknown_command(self):
        with self.assertRaises(ValueError):
            run('hud', None)


if __name__ == '__main__':
    unittest.main()

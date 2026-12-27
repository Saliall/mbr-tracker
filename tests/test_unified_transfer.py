"""Cross-tool contracts on synthetic physical combinations; no real hand histories."""
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import desktop
from range_lab import parse


class Transfer(unittest.TestCase):
    def test_exact_unit_archive_roundtrip_all_physical_combos(self):
        # Independent literal deck and integer units. Reversed token order tests
        # identity rather than relying on any product ordering/formatting.
        deck = [r+s for r in '23456789TJQKA' for s in 'cdhs']
        expected, tokens = {}, []
        boundaries = (0, 1, 100000000, 99999999, 29000000, 55123456)
        for i, (a, b) in enumerate(combinations(deck, 2)):
            u = boundaries[i] if i < len(boundaries) else (i*971279) % 100000001
            if u:
                expected[a+b] = u
            tokens.append(f'{b+a}:{Decimal(u)/1000000:f}')
        self.assertEqual(len(tokens), 1326)
        source = ','.join(tokens)
        with TemporaryDirectory() as d, patch('store.db_path', return_value=Path(d)/'archive.db'):
            # Both inputs and reads use the same commands as the native bridge.
            norm = desktop.run('range_lab', {'action':'normalize','range':source})
            put = desktop.run('range_library', {'action':'range_save','name':'grid','text':norm})['created']
            row = desktop.run('strategy_lab', {'action':'range_library_get','id':put})
            got = desktop.run('strategy_lab', {'action':'parse','mode':'percent','text':row['text']})
            self.assertEqual(got, expected)
            self.assertEqual(desktop.run('range_library', {'action':'get','id':put})['text'], norm)
            self.assertEqual(parse(norm), parse(source))

    def test_real_high_precision_never_silently_coerced_to_strategy_units(self):
        original = 'AKs:29,AcKc:0,AdKd:0.123456789,AhKh:0.0000001'
        normalized = desktop.run('range_lab', {'action':'normalize','range':original})
        self.assertEqual(parse(original), parse(normalized))
        with TemporaryDirectory() as d, patch('store.db_path', return_value=Path(d)/'archive.db'), self.assertRaises(ValueError):
            desktop.run('strategy_lab', {'action':'parse','mode':'percent','text':normalized})

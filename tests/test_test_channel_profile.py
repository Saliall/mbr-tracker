import os
from pathlib import Path
import tempfile
import unittest

from test_channel_profile import configure, choose, INTEGRATED, USABILITY, PIN
from tools.test_channel_data_fixture import seed, check


class ProfileContinuity(unittest.TestCase):
    def test_existing_integrated_data_and_updater_children(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = seed(tmp, INTEGRATED, 75000)
            self.assertEqual(before['Main']['count'], 75000)
            env = dict(LOCALAPPDATA=tmp)
            expected = Path(tmp) / INTEGRATED
            self.assertEqual(configure(env), expected)
            self.assertEqual(configure(env), expected)
            self.assertEqual(configure(dict(LOCALAPPDATA=tmp)), expected)
            check(tmp, INTEGRATED, before)

    def test_usability_only_is_pinned_even_if_integrated_created_later(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = seed(tmp, USABILITY, 5)
            self.assertEqual(configure(dict(LOCALAPPDATA=tmp)), Path(tmp) / USABILITY)
            other = seed(tmp, INTEGRATED, 3)
            self.assertEqual(configure(dict(LOCALAPPDATA=tmp)), Path(tmp) / USABILITY)
            check(tmp, USABILITY, before)
            check(tmp, INTEGRATED, other)

    def test_never_merge_and_leave_stable_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = seed(tmp, INTEGRATED, 5)
            other = seed(tmp, USABILITY, 3)
            stable = Path(tmp) / 'MBRTracker'
            stable.mkdir()
            (stable/'sentinel').write_text('stable')
            self.assertEqual(configure(dict(LOCALAPPDATA=tmp)), Path(tmp) / INTEGRATED)
            check(tmp, INTEGRATED, before)
            check(tmp, USABILITY, other)
            self.assertEqual((stable/'sentinel').read_text(), 'stable')

    def test_fresh_profile_and_invalid_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(choose(Path(tmp)), Path(tmp) / INTEGRATED)
            self.assertEqual((Path(tmp)/PIN).read_text().strip(), INTEGRATED)
            self.assertFalse((Path(tmp)/'MBRTracker').exists())
            (Path(tmp)/PIN).write_text('unexpected')
            with self.assertRaises(RuntimeError):
                choose(Path(tmp))

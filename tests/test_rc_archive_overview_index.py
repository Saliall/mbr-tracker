import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import store
from desktop import overview
from performance_indexes import ensure


class ArchiveOverviewIndexTests(unittest.TestCase):
    def test_index_upgrade_preserves_shell_choices_and_unknown_stage_totals(self):
        with tempfile.TemporaryDirectory() as tmp, closing(store.connect(Path(tmp)/"scope.sqlite3")) as c:
            c.executemany(
                "INSERT INTO hands(id,tournament,stage,bb,buyin,raw,digest) VALUES(?,'t',?,?,?,'','')",
                [(str(i),stage,bb,buyin) for i,(stage,bb,buyin) in enumerate((
                    ("rush",50,"1"),("rush",100,"10.0"),("rush",50,"1"),
                    ("final",200,"1.00"),("final",50,"3"),("unknown",500,"0.1")
                ))],
            )
            c.commit()
            before=overview(c)
            self.assertEqual(before["blind_sizes"], {"rush":[50,100],"final":[50,200]})
            self.assertEqual(before["totals"], {"rush":3,"final":2,"unknown":1})
            self.assertEqual(before["choices"], ["1","3","10"])
            self.assertFalse(ensure(c, minimum=8192))
            self.assertTrue(ensure(c))
            # Existing databases may already have the two alpha.25 indexes.
            c.execute("DROP INDEX perf_stage_options")
            self.assertTrue(ensure(c))
            self.assertTrue(c.execute("SELECT 1 FROM sqlite_master WHERE name='perf_stage_options'").fetchone())
            self.assertEqual(overview(c), before)

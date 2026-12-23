"""Compatibility and query-cost regressions for the hot archive-read path."""
import sqlite3
from contextlib import closing

import unittest

from limit_key import limit_key
from store import normalize_limits


def check_keys(distinct):
    with closing(sqlite3.connect(":memory:")) as c:
        c.execute("CREATE TABLE hands(id INTEGER PRIMARY KEY, buyin TEXT, original TEXT)")
        c.execute("CREATE INDEX hands_buyin ON hands(buyin)")
        keys = [None, ""] if not distinct else [
            f"{i}.00" for i in range(1, distinct + 1)
        ] + ["", None, "invalid", "0.2500", "0.250", "0.25", "0.251"]
        rows = list(enumerate(keys * 3, 1))
        c.executemany("INSERT INTO hands VALUES(?,?,?)", [(i,v,v) for i,v in rows])
        def expected(v):
            if v in ("", None): return v
            try: return limit_key(v)
            except ValueError: return v
        normalize_limits(c)
        assert c.execute("SELECT id,buyin,original FROM hands ORDER BY id").fetchall() == [
            (i,expected(v),v) for i,v in rows
        ]
        changes = c.total_changes
        normalize_limits(c)
        assert c.total_changes == changes
        # A previous release may still write noncanonical keys after a read.
        c.execute("INSERT INTO hands(buyin) VALUES('3.000')")
        normalize_limits(c)
        assert c.execute("SELECT buyin FROM hands ORDER BY id DESC LIMIT 1").fetchone()[0] == '3'


def check_cost():
    with closing(sqlite3.connect(":memory:")) as c:
        c.execute("CREATE TABLE hands(buyin TEXT)")
        c.execute("CREATE INDEX hands_buyin ON hands(buyin)")
        c.executemany("INSERT INTO hands VALUES(?)", [("1",), ("3",), ("10",)] * 10000)
        calls = 0
        def count():
            nonlocal calls
            calls += 1
            return 0
        c.set_progress_handler(count, 100)
        normalize_limits(c)
        # Upper bound, not an exact opcode count; an index scan per hand
        # exceeds this by orders of magnitude independently of CPU speed.
        assert calls < 50


class LimitNormalizationTests(unittest.TestCase):
    def test_all_raw_legacy_keys(self):
        for size in (0, 1, 63, 64, 65, 200):
            with self.subTest(distinct=size):
                check_keys(size)

    def test_repeated_read_cost_depends_on_limits_not_hands(self):
        check_cost()

"""Optional, additive SQLite indexes. An interrupted or low-space build is harmless."""
from pathlib import Path
import shutil
import sqlite3

INDEXES={
    "perf_hand_order":"CREATE INDEX IF NOT EXISTS perf_hand_order ON hands(stage,played,id)",
    "perf_hero_ledger":"CREATE INDEX IF NOT EXISTS perf_hero_ledger ON stats(hand_id,stat,hits,opps) WHERE name='Hero'",
    # Shell/status rebuilds available blind sizes and buy-ins. Cover both
    # without fetching full hand rows (which also contain the raw history).
    "perf_stage_options":"CREATE INDEX IF NOT EXISTS perf_stage_options ON hands(stage,bb,buyin)",
}
SAFE_FAILURES={sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED,sqlite3.SQLITE_FULL,sqlite3.SQLITE_READONLY,sqlite3.SQLITE_INTERRUPT}


def ensure(c, *, minimum=0):
    slots=','.join('?' for _ in INDEXES)
    exists={r[0] for r in c.execute(f"SELECT name FROM sqlite_master WHERE type='index' AND name IN ({slots})",tuple(INDEXES))}
    if len(exists)==len(INDEXES):
        return True
    # Do not burden an empty or small database with maintained index copies
    # before its first substantial import. Direct benchmarks may opt in at n=0.
    if minimum and not c.execute("SELECT 1 FROM hands LIMIT 1 OFFSET ?",(minimum-1,)).fetchone():
        return False
    filename=c.execute("PRAGMA database_list").fetchone()[2]
    if not filename or c.in_transaction:
        return False
    try:
        # Keep a generous reserve for the indexes, WAL and SQLite's temporary sort.
        path=Path(filename)
        if shutil.disk_usage(path.parent).free<128*1024**2+path.stat().st_size//6:
            return False
    except OSError:
        return False
    try:
        with c:
            c.execute("BEGIN IMMEDIATE")
            for name,sql in INDEXES.items():
                if name not in exists:
                    c.execute(sql)
    except sqlite3.Error as error:
        if (getattr(error,"sqlite_errorcode",0)&255) in SAFE_FAILURES:
            return False
        raise
    return True


def hero_ledger(c):
    """SQLite may prefer stats_filter(name,...) and read every Hero row.

    Only hint the optional partial index inside queries with s.name='Hero'.
    Check the current database, not a process-wide flag: rollback, low disk
    space and switching archives can all mean the index is absent.
    """
    row = c.execute("SELECT sql FROM sqlite_master WHERE type='index' AND name='perf_hero_ledger'").fetchone()
    expected = INDEXES['perf_hero_ledger'].replace(' IF NOT EXISTS', '')
    return ' INDEXED BY perf_hero_ledger' if row and row[0] == expected else ''

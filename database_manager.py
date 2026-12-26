"""Local database catalogue. No UI, parser or valuation policy here."""
import os
import re
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path
from functools import lru_cache

import store
import financial


def uri(path, mode='ro'):
    return Path(path).absolute().as_uri() + '?mode=' + mode


@lru_cache(maxsize=1)
def expected_schema():
    with closing(sqlite3.connect(':memory:')) as model:
        model.executescript(store.SCHEMA)
        return {name: (list(model.execute(f'PRAGMA table_info({name})')),
                       list(model.execute(f'PRAGMA foreign_key_list({name})')))
                for name, in model.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def inspect_db(c, full=False):
    version = c.execute('PRAGMA user_version').fetchone()[0]
    if not 0 <= version <= store.ANALYSIS_VERSION:
        raise ValueError('Unsupported database version')
    objects = dict(c.execute("SELECT name,type FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'"))
    if any(kind not in ('table', 'index') for kind in objects.values()):
        raise ValueError('Unexpected database objects')
    # final_context arrived in analysis v4; pokercraft_finishes in v5.
    # Later additive tables used the same analysis version, so only their
    # absence is optional. Every present table still needs its exact shape.
    for name, (columns, references) in expected_schema().items():
        if name not in objects and (name in ('partial_tournaments', 'tournament_finance', 'tournament_cash_guard', 'audit2_cash_guard_state', 'summary_diagnostics', 'audit24_state', 'audit241_state', 'audit_real_state', 'audit_stage_evidence_state', 'audit2_stage_order_state', 'audit2_ev_state', 'audit3_blind_roles_state', 'audit4_evidence_state', 'ev_diagnostics') or (name == 'final_context' and version < 4) or (name == 'pokercraft_finishes' and version < 5)):
            continue
        if (objects.get(name) != 'table' or
                list(map(tuple, c.execute(f'PRAGMA table_info({name})'))) != columns or
                list(map(tuple, c.execute(f'PRAGMA foreign_key_list({name})'))) != references):
            raise ValueError('Not a compatible MBR database: ' + name)
    if full:
        if c.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or c.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('SQLite integrity check failed')
    return version


def verify(path, full=True):
    with closing(sqlite3.connect(uri(path), uri=True)) as c:
        return inspect_db(c, full)


def snapshot(source, target):
    """Publish a standalone verified file, never overwrite even in a race."""
    tmp = target.with_name('.mbr-' + uuid.uuid4().hex)
    if target.name.lower().endswith(('-wal', '-shm', '-journal')):
        raise ValueError('Reserved SQLite sidecar name')
    if any(Path(str(target) + suffix).exists() for suffix in ('', '-wal', '-shm', '-journal')):
        raise FileExistsError(str(target))
    started = time.monotonic()

    def progress(status, left, total):
        if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) and time.monotonic() - started > 30:
            raise TimeoutError('Backup blocked')

    tmp.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(uri(source), uri=True)) as src, closing(sqlite3.connect(tmp)) as dst:
            src.execute('BEGIN')
            inspect_db(src)
            src.backup(dst, pages=512, progress=progress)
            if dst.execute('PRAGMA journal_mode=DELETE').fetchone()[0] != 'delete':
                raise RuntimeError('Cannot finalize backup')
            inspect_db(dst, True)
        if os.name == 'nt':
            tmp.rename(target)
        else:
            os.link(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def sync_directory(path):
    if os.name != 'nt':
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def retained_path(path):
    return path.with_name('.mbr-retained-' + path.name)


@contextmanager
def session(*, lease_timeout=0):
    """One writer lease shared by both hosts, including migration and import."""
    legacy = store.db_path().absolute()
    manager = None
    with closing(sqlite3.connect(legacy.parent / 'catalog.sqlite3', timeout=lease_timeout)) as db:
        db.row_factory = sqlite3.Row
        try:
            with db:
                try:
                    db.execute('BEGIN IMMEDIATE')
                except sqlite3.OperationalError as error:
                    raise RuntimeError('Database manager busy or unavailable') from error
                db.execute('''CREATE TABLE IF NOT EXISTS files(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE COLLATE NOCASE NOT NULL,
                  path TEXT UNIQUE NOT NULL, owned INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 0)''')
                if not db.execute('SELECT 1 FROM files').fetchone():
                    if not legacy.exists():
                        if any(Path(str(legacy) + suffix).exists() for suffix in ('-wal', '-shm', '-journal')):
                            raise RuntimeError('Main file missing with SQLite sidecars present. Recover before opening.')
                        with closing(store.connect(legacy, migrate=False)):
                            pass
                    db.execute("INSERT INTO files(name,path,owned,active) VALUES('Main',?,0,1)", (str(legacy),))
                manager = Manager(db, legacy.parent)
                try:
                    yield manager
                except BaseException:
                    manager.finish_removed(committed=False)
                    raise
        except BaseException:
            # sqlite's context has rolled the catalogue back, including failed
            # COMMIT. Never remove registered files even on ambiguous I/O errors.
            if manager is not None:
                manager.finish_removed(committed=False)
                try:
                    # An interrupted local copy can be recovered later. Only clean
                    # after successful exclusive re-admission, not on catalogue I/O errors.
                    with db:
                        db.execute('BEGIN IMMEDIATE')
                        manager.discard_unregistered_creations()
                except (sqlite3.Error, OSError):
                    pass
            raise
        if manager is not None:
            manager.finish_removed(committed=True)


def stamp(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


@lru_cache(maxsize=64)
def summary(path, file_stamp, wal_stamp):
    # Keys include both files; never retain connections, histories or report rows.
    with closing(sqlite3.connect(uri(path), uri=True)) as c:
        c.execute('BEGIN')
        version = inspect_db(c)
        counts = dict(c.execute('SELECT stage,count(*) FROM hands GROUP BY stage'))
        start, end = c.execute('SELECT min(played),max(played) FROM hands').fetchone()
        tournaments = c.execute("SELECT count(*) FROM (SELECT DISTINCT tournament FROM hands WHERE tournament!='')").fetchone()[0]
        return dict(size=file_stamp[2], rush=counts.get('rush', 0), final=counts.get('final', 0),
                    start=start, end=end, tournaments=tournaments, version=version)


class Manager:
    def __init__(self, db, root):
        self.db, self.root = db, root
        self.removed = []
        self.created = []

    def get(self, key=None):
        row = self.db.execute('SELECT * FROM files WHERE active=1' if key is None else
                              'SELECT * FROM files WHERE id=?', () if key is None else (key,)).fetchone()
        if row is None:
            raise ValueError('Database not registered')
        return dict(row)

    def connect(self, key=None, **options):
        path = self.get(key)['path']
        if options.get('migrate', True):
            summary.cache_clear()
        original = Path(path)
        safety = retained_path(original)
        if not original.exists() and safety.is_file():
            raise sqlite3.OperationalError('Managed archive missing after interrupted removal. Safety copy: ' + str(safety))
        verify(path, False)
        return store.connect(uri(path, 'rw'), **options)

    def register(self, name, path, owned):
        name = name.strip()
        if not name or len(name) > 100:
            raise ValueError('Name must contain 1–100 characters')
        return self.db.execute('INSERT INTO files(name,path,owned) VALUES(?,?,?)',
                               (name, str(path), owned)).lastrowid

    def create(self, name, source=None):
        folder = self.root / 'databases'
        folder.mkdir(exist_ok=True)
        path = folder / (uuid.uuid4().hex + '.sqlite3')
        key = self.register(name, path, True)
        if source is None:
            # Reserve exclusively before SQLite opens the path. Track only a file
            # this transaction actually created, never an attached or preexisting DB.
            path.touch(exist_ok=False)
            self.created.append((path, path.stat()))
            with closing(store.connect(path)):
                pass
        else:
            snapshot(source, path)
            self.created.append((path, path.stat()))
        return key

    def discard_unregistered_creations(self):
        if not self.created:
            return
        has_files = self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='files'").fetchone()
        for path, original in self.created:
            if has_files and self.db.execute('SELECT 1 FROM files WHERE path=?', (str(path),)).fetchone():
                continue
            # A different process/file, live sidecars or uncertain identity:
            # retain it. Recovery explicitly offers verified orphan copies.
            if not original.st_ino or not path.is_file() or path.is_symlink():
                continue
            if not os.path.samestat(original, path.stat()):
                continue
            if any(Path(str(path)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
                continue
            try:
                path.unlink()
            except OSError:
                # The file might be open in another process. Never force removal.
                continue

    def attach(self, name, path):
        path = Path(path).resolve(strict=True)
        if path.name.startswith('.mbr-retained-'):
            raise ValueError('Copy the retained archive to a separate SQLite filename before attaching')
        for item, in self.db.execute('SELECT path FROM files'):
            if Path(item).exists() and path.samefile(item):
                raise ValueError('Already registered')
        verify(path)
        return self.register(name, path, False)

    def switch(self, key):
        if not isinstance(key, int) or key < 1:
            raise ValueError('Invalid database')
        with closing(self.connect(key, migrate=False)):
            pass
        self.db.execute('UPDATE files SET active=(id=?)', (key,))
        summary.cache_clear()

    def rename(self, key, name):
        self.get(key)
        if not 1 <= len(name.strip()) <= 100:
            raise ValueError('Invalid name')
        self.db.execute('UPDATE files SET name=? WHERE id=?', (name.strip(), key))

    def remove(self, key, confirmation):
        item = self.get(key)
        if not key or item['active'] or key == 1 or confirmation != item['name']:
            raise ValueError('Switch away first and confirm the exact name. Main is protected.')
        path = Path(item['path'])
        if item['owned'] and path.exists():
            if path.resolve().parent != (self.root / 'databases').resolve() or path.is_symlink():
                raise ValueError('Unexpected file location')
            verify(path, False)
            with closing(sqlite3.connect(uri(path, 'rw'), uri=True, timeout=0)) as c:
                if c.execute('PRAGMA journal_mode=DELETE').fetchone()[0] != 'delete':
                    raise RuntimeError('Database in use')
                c.execute('BEGIN EXCLUSIVE')
            recovery = retained_path(path)
            # Retain the same finalized SQLite bytes until the catalogue
            # transaction commits. Hardlink failure leaves the original intact.
            os.link(path, recovery)
            self.removed.append((path, recovery))
            sync_directory(path.parent)
            path.unlink()
        self.db.execute('DELETE FROM files WHERE id=?', (key,))

    def finish_removed(self, *, committed):
        while self.removed:
            path,recovery = self.removed[0]
            if not committed:
                if not path.exists():
                    os.link(recovery, path)
                    sync_directory(path.parent)
                if not path.samefile(recovery):
                    raise RuntimeError('A different file appeared during rollback; safety copy retained: ' + str(recovery))
            try:
                recovery.unlink()
            except OSError as error:
                raise RuntimeError('Managed archive safety copy retained: ' + str(recovery)) from error
            self.removed.pop(0)
            sync_directory(path.parent)

    def _recovery_source(self, token):
        if not isinstance(token, str) or not re.fullmatch(r"(?:\.mbr-retained-)?[0-9a-f]{32}\.sqlite3", token):
            raise ValueError("Invalid safety copy identifier")
        folder = self.root / 'databases'
        source = folder / token
        if folder.is_symlink() or getattr(folder, "is_junction", lambda: False)() or source.is_symlink() or not source.is_file():
            raise ValueError("Safety copy is missing or not a managed file")
        if not token.startswith('.mbr-retained-'):
            if self.db.execute('SELECT 1 FROM files WHERE path=?', (str(source),)).fetchone():
                raise ValueError("Database is already registered")
            verify(source, False)
            return source, source
        if any(Path(str(source) + suffix).exists() for suffix in ('-wal', '-shm', '-journal')):
            raise ValueError("Safety copy has SQLite sidecars; do not open it automatically")
        original = folder / token.removeprefix('.mbr-retained-')
        if original.exists() and original.samefile(source):
            raise ValueError("Original archive already exists; no recovery copy is needed")
        return source, original

    def recovery_list(self):
        names = {path: name for path, name in self.db.execute('SELECT path,name FROM files WHERE owned=1')}
        return [
            dict(token=source.name, name=names.get(str(original), source.name if source == original else "Unregistered safety copy"),
                 catalogued=str(original) in names)
            for source, original in self._recoveries()
        ]

    def _recoveries(self):
        folder = self.root / 'databases'
        if folder.is_symlink() or getattr(folder, "is_junction", lambda: False)():
            return
        registered = {Path(p) for (p,) in self.db.execute('SELECT path FROM files')}
        candidates = sorted(folder.glob('.mbr-retained-*.sqlite3')) + sorted(folder.glob('*.sqlite3'))
        seen = set()
        for candidate in candidates:
            if candidate in registered or candidate in seen:
                continue
            seen.add(candidate)
            try:
                yield self._recovery_source(candidate.name)
            except (OSError, ValueError, sqlite3.Error):
                continue

    def recover_copy(self, token, name):
        source, _ = self._recovery_source(token)
        # Reuse the standalone SQLite snapshot with integrity/foreign-key validation
        # and a unique target. Never mutate the retained bytes or switch archives.
        return self.create(name, source)

    def backup(self, key, path):
        snapshot(self.get(key)['path'], Path(path))

    def listing(self):
        for row in self.db.execute('SELECT * FROM files ORDER BY active DESC,name'):
            item = dict(row)
            try:
                path = Path(item['path'])
                wal = Path(str(path) + '-wal')
                item.update(summary(path, stamp(path), stamp(wal) if wal.exists() else None))
            except (OSError, ValueError, sqlite3.Error) as error:
                item['error'] = str(error)
                recovery = retained_path(Path(item['path']))
                if recovery.is_file() and not Path(item['path']).exists():
                    item['error'] += ' · Interrupted removal; safety copy: ' + str(recovery)
            yield item

    def page(self, after='', query=''):
        with closing(self.connect(migrate=False)) as c:
            fields = 'SELECT id,tournament,stage,played FROM hands WHERE '
            if query:
                sql = fields + 'id=? AND id>? UNION ' + fields + 'tournament=? AND id>?'
                args = (query, after, query, after)
            else:
                sql, args = fields + 'id>?', (after,)
            return list(map(dict, c.execute(sql + ' ORDER BY id LIMIT 101', args)))

    def copy(self, target, ids, tournaments=False, progress=lambda event: None):
        source = self.get()
        if not target or target == source['id'] or not ids:
            raise ValueError('Select hands and a different destination')
        path = source['path']
        if Path(path).samefile(self.get(target)['path']):
            raise ValueError('Same file')
        # Materialized analysis is portable only between current schema versions.
        with closing(self.connect(progress=progress)):
            pass
        with closing(self.connect(target, progress=progress)) as c, c:
            c.execute('PRAGMA temp_store=FILE')
            c.execute('ATTACH DATABASE ? AS src', (uri(path),))
            c.execute('BEGIN')
            c.execute('CREATE TEMP TABLE picked(id TEXT PRIMARY KEY) WITHOUT ROWID')
            c.executemany('INSERT OR IGNORE INTO picked VALUES(?)', ((i,) for i in ids))
            if c.execute('SELECT id FROM picked p WHERE NOT EXISTS(SELECT 1 FROM src.hands h WHERE h.id=p.id) LIMIT 1').fetchone():
                raise ValueError('Missing source hand')
            c.execute('CREATE TEMP TABLE groups_to_copy(t TEXT PRIMARY KEY) WITHOUT ROWID')
            c.execute('''INSERT OR IGNORE INTO groups_to_copy SELECT h.tournament
                         FROM picked p CROSS JOIN src.hands h ON h.id=p.id''')
            if tournaments:
                if c.execute("SELECT 1 FROM groups_to_copy WHERE t='' ").fetchone():
                    raise ValueError('Missing tournament ID')
                c.execute('''INSERT OR IGNORE INTO picked SELECT h.id FROM groups_to_copy g
                             CROSS JOIN src.hands h ON h.tournament=g.t''')
            # A matching raw history is insufficient if stored analysis differs.
            # Compare only overlapping IDs, using the hand indexes on each side.
            for table in ('hands', 'players', 'stats', 'final_context', 'ev_diagnostics'):
                col = 'id' if table == 'hands' else 'hand_id'
                left = f'SELECT * FROM src.{table} WHERE {col}=p.id'
                right = f'SELECT * FROM main.{table} WHERE {col}=p.id'
                conflict = c.execute(f'''SELECT p.id FROM picked p
                    CROSS JOIN main.hands h ON h.id=p.id
                    WHERE EXISTS ({left} EXCEPT {right}) OR EXISTS ({right} EXCEPT {left})
                    LIMIT 1''').fetchone()
                if conflict:
                    raise ValueError('Conflicting duplicate: ' + conflict[0])
            total = c.execute('SELECT count(*) FROM picked').fetchone()[0]
            c.execute('DELETE FROM picked WHERE EXISTS(SELECT 1 FROM main.hands h WHERE h.id=picked.id)')
            copied = c.execute('SELECT count(*) FROM picked').fetchone()[0]
            for table in ('hands', 'players', 'stats', 'final_context', 'ev_diagnostics'):
                col = 'id' if table == 'hands' else 'hand_id'
                c.execute(f'''INSERT INTO main.{table} SELECT s.* FROM picked p
                             CROSS JOIN src.{table} s ON p.id=s.{col}''')
                progress(dict(copied=copied, table=table))
            if tournaments:
                financial.copy_whole(c)
                # Only a full source set can clear a previous partial marker.
                c.execute('''DELETE FROM partial_tournaments WHERE tournament IN (SELECT t FROM groups_to_copy)
                    AND NOT EXISTS (SELECT 1 FROM src.partial_tournaments x
                        WHERE x.tournament=main.partial_tournaments.tournament)
                    AND NOT EXISTS (SELECT 1 FROM main.hands d WHERE d.tournament=partial_tournaments.tournament
                        AND NOT EXISTS (SELECT 1 FROM src.hands s WHERE s.id=d.id))''')
                c.execute('''INSERT OR IGNORE INTO main.partial_tournaments
                             SELECT s.tournament FROM picked p CROSS JOIN src.hands s ON s.id=p.id
                             WHERE s.tournament IN (SELECT tournament FROM src.partial_tournaments)''')
            else:
                c.execute('''INSERT OR IGNORE INTO main.partial_tournaments SELECT s.tournament
                             FROM picked p CROSS JOIN src.hands s ON p.id=s.id''')
            return dict(copied=copied, duplicates=total-copied)


def instance_lock():
    """Keep the returned connection alive for the lifetime of the desktop process."""
    lock = sqlite3.connect(store.db_path().with_name('instance.sqlite3'), timeout=0)
    try:
        lock.execute('BEGIN EXCLUSIVE')
    except sqlite3.Error as error:
        lock.close()
        raise RuntimeError('Close the other MBR Tracker window first.') from error
    return lock


def command(request, report=lambda event: None, *, lease_timeout=0):
    action = request['action']
    key = request.get('key')
    name = request.get('name', '')
    with session(lease_timeout=lease_timeout) as manager:
        if action == 'list':
            return list(manager.listing())
        if action == 'recovery_list':
            return manager.recovery_list()
        if action == 'classify_copy':
            if request.get('confirm') is not True:
                raise ValueError('Explicit confirmation is required to classify a new copy')
            if type(key) is not int or key <= 0:
                raise ValueError('Select a database')
            summaries = request.get('summaries', [])
            if not isinstance(summaries, list) or not all(isinstance(s, str) for s in summaries):
                raise ValueError('Invalid PokerCraft summary selection')
            money = {}
            finishes = store.read_tournament_finishes(summaries,money) if summaries else None
            target = manager.create(name, manager.get(key)['path'])
            with closing(manager.connect(target, migrate=False)) as c:
                reasons=store.reclassify_unknown(c, progress=report, finishes=finishes)
                if finishes:
                    with c:
                        store.retain_finishes(c,finishes,explicit=True)
                        financial.retain(c,money)
                if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchone():
                    raise RuntimeError('Database integrity check failed')
            return dict(key=target,count=sum(reasons.values()),reasons=reasons)
        if action == 'recover_copy':
            return manager.recover_copy(request.get('token'), name)
        if action == 'page':
            return manager.page(request.get('after', ''), request.get('query', ''))
        if action == 'copy':
            return manager.copy(key, request['ids'], request['whole'], report)
        if action == 'create':
            return manager.create(name)
        if action == 'open':
            return manager.attach(name, request['path'])
        if action == 'restore':
            return manager.create(name, request['path'])
        if not isinstance(key, int) or key <= 0:
            raise ValueError('Select a database')
        if action == 'switch':
            return manager.switch(key)
        if action == 'rename':
            return manager.rename(key, name)
        if action == 'remove':
            return manager.remove(key, name)
        if action == 'backup':
            return manager.backup(key, request['path'])
        raise ValueError('Unknown database command')

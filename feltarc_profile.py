"""One-way opt-in copy from a closed test channel. Never reuse its catalogue."""
from contextlib import closing, ExitStack
from pathlib import Path
import os
import shutil
import sqlite3
import tempfile
import database_manager as db
from test_channel_profile import CHOICES, PIN, has_data

ROOT = 'FeltarcDesign'


def selected(base):
    pin = base / PIN
    if pin.exists():
        name = pin.read_text(encoding='ascii').strip()
        if name not in CHOICES:
            raise ValueError(f'Invalid test profile selection — {pin}')
        return base / name / 'MBRTracker'
    for name in CHOICES:
        if has_data(base / name):
            return base / name / 'MBRTracker'
    raise FileNotFoundError('Профиль Test не найден / Test profile not found')


def copy_sqlite(source, target):
    with closing(sqlite3.connect(db.uri(source), uri=True, timeout=1)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
        if dst.execute('PRAGMA quick_check').fetchone() != ('ok',):
            raise ValueError(f'Failed SQLite check — {source}')
        dst.execute('PRAGMA journal_mode=delete')


def clone(base, root):
    destination = root / 'MBRTracker'
    if destination.exists():
        raise FileExistsError('Профиль Feltarc уже создан. Используйте «База → Открыть копию». / Feltarc profile exists. Use Database → Open a copy.')
    source = selected(base)
    if not source.is_dir():
        raise FileNotFoundError(str(source))
    with ExitStack() as stack:
        # Keep a SHARED read lock on the instance sentinel. A running test
        # channel holds EXCLUSIVE; it cannot start during the copy, either.
        sentinel = source / 'instance.sqlite3'
        if sentinel.exists():
            guard = stack.enter_context(closing(sqlite3.connect(db.uri(sentinel), uri=True, timeout=.2)))
            guard.execute('begin')
            guard.execute('select * from sqlite_master').fetchall()
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=root))) / 'MBRTracker'
        tmp.mkdir()
        catalog = source / 'catalog.sqlite3'
        if catalog.exists():
            copy_sqlite(catalog, tmp / catalog.name)
            with closing(sqlite3.connect(tmp / catalog.name)) as conn, conn:
                rows = conn.execute('select id,path from files').fetchall()
                if not rows or conn.execute('select count(*) from files where active=1').fetchone()[0] != 1:
                    raise ValueError('Invalid catalogue')
                (tmp / 'databases').mkdir()
                for key, path in rows:
                    rel = Path('tracker.sqlite3') if Path(path).resolve()==(source/'tracker.sqlite3').resolve() else Path('databases')/f'archive-{key}.sqlite3'
                    db.snapshot(Path(path), tmp / rel)
                    conn.execute('update files set path=?,owned=? where id=?',
                                 (str(destination/rel), int(rel.parent != Path('.')), key))
        elif (source/'tracker.sqlite3').exists():
            db.snapshot(source/'tracker.sqlite3', tmp/'tracker.sqlite3')
        for name in ('range-library.sqlite3', 'strategy-library.sqlite3'):
            if (source/name).is_file():
                copy_sqlite(source/name, tmp/name)
        # Chromium preferences only. No shell, browser cache or lock files.
        rel = Path('qt-ui/storage/Local Storage/leveldb')
        if (source/rel).is_dir():
            (tmp/rel).mkdir(parents=True)
            for item in (source/rel).iterdir():
                if item.is_file() and not item.is_symlink() and (item.suffix in ('.ldb','.log') or item.name=='CURRENT' or item.name.startswith('MANIFEST-')):
                    shutil.copyfile(item,tmp/rel/item.name)
        tmp.rename(destination)


def configure(copy=False, environ=os.environ):
    base = Path(environ.get('LOCALAPPDATA',Path.home()/'.local/share')).absolute()
    root = base / ROOT
    root.mkdir(exist_ok=True,parents=True)
    if root.resolve() != base.resolve()/ROOT or (root/'MBRTracker').resolve()!=root.resolve()/'MBRTracker':
        raise ValueError('Feltarc profile must not be redirected')
    if copy:
        clone(base,root)
    environ['LOCALAPPDATA'] = str(root)
    return root

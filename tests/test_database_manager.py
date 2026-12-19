"""Synthetic histories only. Exercise the actual offline command bridge."""
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

import database_manager as dm
from desktop import run
import store
from tests.fixtures import walk


@pytest.fixture(autouse=True)
def home(monkeypatch, tmp_path):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    return tmp_path


def cmd(action, **args):
    return run('database', dict(action=action, **args))


def populate(tmp_path):
    file = tmp_path / 'import.txt'
    file.write_text('\n'.join([walk(1), walk(2).replace('5-max', '9-max'),
                               walk(3).replace('Tournament #1', 'Tournament #99')]), encoding='utf8')
    assert run('import', [file]) == ({'rush': 2, 'final': 1}, [])
    return file


def test_active_persisted_and_isolated(home):
    main = cmd('list')[0]
    key = cmd('create', name='Test')
    cmd('switch', key=key)
    file = populate(home)
    assert run('import', [file])[0]['duplicates'] == 3
    result = subprocess.check_output([sys.executable, '-c',
        "import desktop; print(desktop.run('status',None)['database'])"], text=True)
    assert result.strip() == 'Test'
    item = cmd('list')[0]
    assert (item['rush'], item['final'], item['tournaments']) == (2, 1, 2)
    assert item['size'] and item['start'] == item['end'] and item['version'] == store.ANALYSIS_VERSION
    assert cmd('page', query='99')[0]['id'] == 'BR3'
    cmd('rename', key=key, name='Math')
    assert run('report', {})['database'] == 'Math'
    cmd('switch', key=main['id'])
    assert run('status', None)['totals'] == {}
    with pytest.raises(ValueError):
        run('replay', 'BR1')


def test_legacy_and_migration_once(home, monkeypatch):
    history = home / 'one.txt'
    history.write_text(walk(11))
    path = store.db_path()
    with closing(store.connect()) as c:
        store.import_paths(c, [history])
        c.executescript('DROP TABLE partial_tournaments; DROP TABLE final_context; PRAGMA user_version=1')
    assert run('status', None)['needs']
    assert Path(run('status', None)['path']).samefile(path)
    assert run('report', {})['summary']['n'] == 1
    monkeypatch.setattr(store, 'rebuild_analysis', lambda *a, **kw: pytest.fail('unexpected rebuild'))
    cmd('switch', key=1)
    assert run('report', {})['rows'][0]['id'] == 'BR11'
    cmd('rename', key=1, name='Original')
    assert path.exists()


def test_copy_partial_whole_and_duplicates(home):
    populate(home)
    key = cmd('create', name='Study')
    assert cmd('copy', key=key, ids=['BR1', 'BR1'], whole=False)['copied'] == 1
    cmd('switch', key=key)
    assert run('explore', {'transitions': True})['items'][0]['reason'] == 'Partial database copy'
    nested = cmd('create', name='Nested')
    cmd('copy', key=nested, ids=['BR1'], whole=True)
    cmd('switch', key=nested)
    assert run('explore', {'transitions': True})['items'][0]['status'] == 'Incomplete'
    cmd('switch', key=1)
    assert cmd('copy', key=key, ids=['BR1'], whole=True) == dict(copied=1, duplicates=1)
    assert cmd('copy', key=key, ids=['BR2'], whole=True) == dict(copied=0, duplicates=2)
    with dm.session() as m, closing(m.connect()) as src, closing(m.connect(key)) as dst:
        for table in ('hands', 'players', 'stats', 'final_context'):
            col = 'id' if table == 'hands' else 'hand_id'
            sql = f"SELECT * FROM {table} WHERE {col} IN ('BR1','BR2') ORDER BY 1,2,3"
            assert dst.execute(sql).fetchall() == src.execute(sql).fetchall()
        assert dst.execute('SELECT count(*) FROM hands').fetchone()[0] == 2
        assert not dst.execute('SELECT * FROM partial_tournaments').fetchone()
        assert not dst.execute('PRAGMA foreign_key_check').fetchone()


def test_conflicts_are_atomic(home):
    populate(home)
    key = cmd('create', name='Test')
    cmd('copy', key=key, ids=['BR2'], whole=False)
    with dm.session() as m, closing(m.connect(key)) as c, c:
        c.execute("UPDATE hands SET raw='changed'")
    with pytest.raises(ValueError, match='BR2'):
        cmd('copy', key=key, ids=['BR1'], whole=True)
    assert cmd('list')[1]['rush'] == 0
    with pytest.raises(ValueError):
        cmd('copy', key=1, ids=['BR1'], whole=False)


def test_interrupt_mid_copy(home):
    populate(home)
    key = cmd('create', name='Test')

    def abort(event):
        if event.get('table') == 'players':
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt), dm.session() as m:
        m.copy(key, ['BR1'], True, abort)
    cmd('switch', key=key)
    assert run('status', None)['totals'] == {}


def test_hot_backup_and_restore(home):
    path = store.db_path()
    backup = home / 'copy.sqlite3'
    with closing(store.connect()) as c:
        c.execute('PRAGMA wal_autocheckpoint=0')
        populate(home)
        assert Path(str(path) + '-wal').stat().st_size > 0
        c.execute('DELETE FROM hands')  # uncommitted changes must not enter snapshot
        cmd('backup', key=1, path=backup)
        c.rollback()
    assert dm.verify(backup) == store.ANALYSIS_VERSION
    key = cmd('restore', name='Restored', path=backup)
    cmd('switch', key=key)
    assert run('status', None)['totals'] == {'rush': 2, 'final': 1}
    assert not Path(run('status', None)['path']).samefile(backup)
    with pytest.raises(FileExistsError):
        cmd('backup', key=1, path=backup)
    assert path.exists() and backup.exists()


def test_bad_files_and_missing_active(home):
    bad = home / 'damaged.db'
    bad.write_bytes(b'broken database')
    for action in ('open', 'restore'):
        with pytest.raises(sqlite3.DatabaseError):
            cmd(action, name='Bad', path=bad)
    assert bad.read_bytes() == b'broken database'
    with pytest.raises(OSError):
        cmd('backup', key=1, path=home / 'missing' / 'a.db')
    assert len(cmd('list')) == 1
    external = home / 'external.sqlite'
    store.connect(external).close()
    key = cmd('open', name='External', path=external)
    cmd('switch', key=key)
    external.unlink()
    with pytest.raises(sqlite3.Error):
        run('status', None)
    assert not external.exists() and cmd('list')[0]['error']
    cmd('switch', key=1)


def test_delete_requires_confirmation_and_protects_original(home):
    key = cmd('create', name='Study')
    path = Path(cmd('list')[1]['path'])
    with pytest.raises(ValueError):
        cmd('remove', key=key, name='')
    cmd('switch', key=key)
    for item, name in [(1, 'Main'), (key, 'Study')]:
        with pytest.raises(ValueError):
            cmd('remove', key=item, name=name)
    assert path.exists() and store.db_path().exists()
    cmd('switch', key=1)
    cmd('remove', key=key, name='Study')
    assert not path.exists()
    external = home / 'external.db'
    store.connect(external).close()
    key = cmd('open', name='Opened', path=external)
    cmd('remove', key=key, name='Opened')
    assert external.exists()


def test_write_lease_and_instance_guard(home):
    key = cmd('create', name='Other')
    with closing(dm.instance_lock()), pytest.raises(RuntimeError):
        dm.instance_lock()
    with dm.session(), pytest.raises(RuntimeError, match='busy'):
        cmd('switch', key=key)
    assert cmd('list')[0]['id'] == 1


def test_invalid_versions_and_duplicate_paths(home):
    cmd('list')
    with pytest.raises(ValueError):
        cmd('open', name='Alias', path=store.db_path())
    other = home / 'next.db'
    with closing(store.connect(other)) as c:
        c.execute('PRAGMA user_version=1000')
    with pytest.raises(ValueError):
        cmd('open', name='Future', path=other)
    assert len(cmd('list')) == 1


def test_failed_publish_does_not_leave_backup(home, monkeypatch):
    cmd('list')
    def fail(*args):
        raise OSError('disk full')
    if os.name == 'nt':
        monkeypatch.setattr(Path, 'rename', fail)
    else:
        monkeypatch.setattr(os, 'link', fail)
    with pytest.raises(OSError, match='disk full'):
        cmd('backup', key=1, path=home / 'output.db')
    assert not (home / 'output.db').exists()
    assert not list(home.glob('.mbr-*'))


def test_process_exit_mid_transfer(home):
    populate(home)
    key = cmd('create', name='Crash test')
    script = '''
import os, sys
import database_manager as dm
with dm.session() as manager:
    manager.copy(int(sys.argv[1]), ['BR1'], True,
                 lambda e: os._exit(42) if e.get('table') == 'stats' else None)
'''
    assert subprocess.run([sys.executable, '-c', script, str(key)], timeout=30).returncode == 42
    assert run('status', None)['totals'] == dict(rush=2, final=1)
    cmd('switch', key=key)
    with dm.session() as m, closing(m.connect()) as c:
        dm.inspect_db(c, full=True)
        for name in ('hands', 'players', 'stats', 'final_context', 'partial_tournaments'):
            assert c.execute(f'SELECT count(*) FROM {name}').fetchone()[0] == 0


def test_switch_rejected_during_import_and_reanalysis(home):
    key = cmd('create', name='Second')
    path = home / 'batch.txt'
    path.write_text('\n'.join(walk(i) for i in range(105)))
    assert cmd('list')[0]['rush'] == 0
    progress = []

    def attempt(event):
        with pytest.raises(RuntimeError, match='busy'):
            cmd('switch', key=key)
        progress.append(event)

    assert run('import', [path], attempt) == (dict(rush=105), [])
    assert progress and cmd('list')[0]['rush'] == 105
    first = cmd('page')
    second = cmd('page', after=first[99]['id'])
    assert len(first) == 101 and len(second) == 5
    assert len({h['id'] for h in first[:100] + second}) == 105
    assert cmd('page', query='BR103')[0]['id'] == 'BR103'
    with closing(store.connect()) as c:
        c.execute('PRAGMA user_version=1')
    progress.clear()
    assert run('report', {}, attempt)['summary']['n'] == 105
    assert progress[-1]['reanalyzed'] == 105 and cmd('list')[0]['id'] == 1


def test_filesystem_rejection_preserves_catalogue(home, monkeypatch):
    key = cmd('create', name='Protected')
    path = Path(cmd('list')[1]['path'])
    original = Path.unlink

    def reject(self, *a, **kw):
        if self == path:
            raise PermissionError('read-only')
        return original(self, *a, **kw)
    monkeypatch.setattr(Path, 'unlink', reject)
    with pytest.raises(PermissionError):
        cmd('remove', key=key, name='Protected')
    assert path.exists() and cmd('list')[1]['id'] == key
    cmd('switch', key=key)
    assert run('status', None)['database'] == 'Protected'


def test_partial_duplicates_do_not_downgrade_complete_target(home):
    populate(home)
    key = cmd('create', name='Subset')
    cmd('copy', key=key, ids=['BR1'], whole=False)
    cmd('switch', key=key)
    assert cmd('copy', key=1, ids=['BR1'], whole=True) == dict(copied=0, duplicates=1)
    with dm.session() as m, closing(m.connect(1)) as c:
        assert not c.execute('SELECT * FROM partial_tournaments').fetchone()


@pytest.mark.parametrize('change', [
    'UPDATE hands SET net=net+1',
    'UPDATE hands SET ev=ev+1',
    'DELETE FROM stats',
    'DELETE FROM final_context',
    "UPDATE players SET stack=stack+1 WHERE name='Hero'",
])
def test_duplicate_analysis_conflicts_abort_batch(home, change):
    populate(home)
    key = cmd('create', name='Conflict')
    cmd('copy', key=key, ids=['BR2'], whole=False)
    with dm.session() as m, closing(m.connect(key)) as c, c:
        assert c.execute(change).rowcount
    with pytest.raises(ValueError, match='BR2'):
        cmd('copy', key=key, ids=['BR1'], whole=True)
    assert cmd('list')[1]['rush'] == 0


def test_orphan_wal_not_overwritten(home):
    path = store.db_path()
    wal = Path(str(path) + '-wal')
    wal.write_bytes(b'preserve')
    with pytest.raises(RuntimeError, match='sidecars'):
        cmd('list')
    assert not path.exists() and wal.read_bytes() == b'preserve'

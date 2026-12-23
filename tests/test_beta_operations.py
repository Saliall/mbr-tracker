"""Operational acceptance against temporary archives; no user records."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

import database_manager as dm
import store
from tests.fixtures import walk


def command(action, **kw):
    return dm.command(dict(action=action, **kw))


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    command('list')
    text = tmp_path / 'hands.txt'
    text.write_text(walk(417), encoding='utf-8')
    with dm.session() as manager, closing(manager.connect()) as c:
        assert store.import_paths(c, [text]) == ({'rush': 1}, [])
    return store.db_path().parent


def test_failed_classification_rolls_back_copy_and_registration(home, monkeypatch):
    def fail(*a, **k):
        raise RuntimeError('interrupted work')
    monkeypatch.setattr(store, 'reclassify_unknown', fail)
    with pytest.raises(RuntimeError, match='interrupted work'):
        command('classify_copy', key=1, name='Copy', confirm=True)
    assert not list((home/'databases').iterdir())
    assert [r['rush'] for r in command('list')] == [1]


def test_crash_after_publication_orphan_is_recoverable_without_mutation(home):
    out = subprocess.run([sys.executable, '-c', """
import os, database_manager as d
with d.session() as m:
    m.create('Never committed', m.get()['path'])
    os._exit(47)
"""], cwd=Path(dm.__file__).parent, timeout=30)
    assert out.returncode == 47
    [source] = (home/'databases').glob('*.sqlite3')
    initial = source.read_bytes()
    [entry] = command('recovery_list')
    assert entry['token'] == source.name and not entry['catalogued']
    backup = command('recover_copy', token=entry['token'], name='Recovered copy')
    with dm.session() as manager, closing(manager.connect(backup)) as c:
        assert [r[0] for r in c.execute('SELECT id FROM hands')] == ['BR417']
        assert manager.get()['id'] == 1
        assert not source.samefile(manager.get(backup)['path'])
    assert source.read_bytes() == initial
    assert command('recovery_list') == [entry]


def test_recovery_refuses_registered_archives_foreign_files_and_sidecar_overwrite(home):
    key = command('create', name='Intact')
    with dm.session() as m:
        file = Path(m.get(key)['path'])
    wrong = file.with_name('1'*32+'.sqlite3')
    with closing(sqlite3.connect(wrong)) as c:
        c.execute('CREATE TABLE unrelated(n)')
    other = file.with_name('2'*32+'.sqlite3')
    other.write_bytes(b'Not a database')
    for token in [file.name, str(wrong), '../'+wrong.name, wrong.name, other.name]:
        with pytest.raises((ValueError, sqlite3.Error)):
            command('recover_copy', token=token, name='Bad')
    assert command('recovery_list') == []
    assert len(command('list')) == 2 and other.read_bytes() == b'Not a database'


def test_unavailable_attached_archive_never_recreated_can_switch_back(home):
    backup = home/'external.sqlite3'
    command('backup', key=1, path=backup)
    k = command('open', name='Portable', path=backup)
    command('switch', key=k)
    elsewhere = home/'elsewhere.db'
    backup.rename(elsewhere)
    with dm.session() as m:
        with pytest.raises((sqlite3.Error, OSError, ValueError)):
            m.connect()
    assert any(r.get('error') and r['id']==k for r in command('list'))
    command('switch', key=1)
    assert not backup.exists() and command('list')[0]['rush']==1
    elsewhere.rename(backup)
    command('switch', key=k)
    assert command('list')[0]['rush']==1


def test_private_candidate_does_not_contact_public_feed_or_offer_alpha_rollback(tmp_path, monkeypatch):
    import update_controller as ctl
    from ui_install import write_json
    exe = tmp_path/'MBRTrackerUI.exe'
    exe.write_bytes(b'local standalone test fixture')
    rc = ctl.Controller('0.3.0-beta.1-rc.1', exe)
    rc.directory.mkdir(exist_ok=True, parents=True)
    write_json(rc.directory/'previous.json', {'version': '0.3.0-alpha.25'})
    requests = []
    monkeypatch.setattr(ctl.updates, 'check', requests.append)
    snap = rc.snapshot()
    assert snap['channel'] == 'Manual' and snap['enabled'] is False
    assert snap['rollback'] is None
    for action in (rc.check, rc.download, lambda: rc.install(True, lambda ok: None)):
        with pytest.raises(ctl.updates.UpdateError, match='manual_channel'):
            action()
    assert not requests and rc.snapshot()['state'] == 'idle'
    alpha = ctl.Controller('0.3.0-alpha.25', exe).snapshot()
    assert alpha['enabled'] and alpha['channel'] == 'Alpha' and alpha['rollback']=='0.3.0-alpha.25'


def test_catalogue_commit_failure_keeps_original_and_drops_unpublished_copy(home):
    # Deny only the first COMMIT, leaving SQLite's rollback and recovery usable.
    denied = []
    def deny_first_commit(action, arg, *rest):
        if action == sqlite3.SQLITE_TRANSACTION and arg == 'COMMIT' and not denied:
            denied.append(arg)
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    with pytest.raises(sqlite3.DatabaseError):
        with dm.session() as m:
            m.create('Never published', m.get()['path'])
            m.db.set_authorizer(deny_first_commit)
    assert denied == ['COMMIT'] and [r['rush'] for r in command('list')] == [1]
    assert not list((home/'databases').iterdir())

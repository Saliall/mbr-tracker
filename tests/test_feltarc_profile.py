from contextlib import closing
from pathlib import Path
import sqlite3

import pytest

import database_manager as db
import desktop
import feltarc_profile as fp
import store


def test_whole_copy_isolated_and_live_channel_refused(tmp_path, monkeypatch):
    legacy = tmp_path / fp.CHOICES[0]
    monkeypatch.setenv('LOCALAPPDATA', str(legacy))
    with db.session() as manager:
        key = manager.create('Side')
        manager.switch(key)
        original = Path(manager.get()['path'])
    with closing(sqlite3.connect(legacy/'MBRTracker'/'strategy-library.sqlite3')) as con:
        con.execute('CREATE TABLE saved(id)')
    with closing(db.instance_lock()):
        with pytest.raises(sqlite3.OperationalError):
            fp.configure(True, {'LOCALAPPDATA':str(tmp_path)})
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    root = fp.configure(True)
    with db.session() as manager:
        path = Path(manager.get()['path'])
        assert path.is_relative_to(root) and not path.samefile(original)
        assert manager.get()['name']=='Side'
        with closing(manager.connect()) as conn:
            conn.execute('CREATE TABLE only_copy(x)')
    with closing(sqlite3.connect(original)) as con:
        assert not con.execute("SELECT 1 FROM sqlite_master WHERE name='only_copy'").fetchall()
    assert store.db_path().with_name('strategy-library.sqlite3').exists()
    with pytest.raises(FileExistsError):
        fp.configure(True, {'LOCALAPPDATA':str(tmp_path)})
    assert not (tmp_path/fp.PIN).exists()


def test_open_does_not_attach_original(tmp_path,monkeypatch):
    src = tmp_path/'standalone.db'
    with closing(store.connect(src)):
        pass
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path))
    root=fp.configure()
    key=desktop.run('database',dict(action='open',name='Test',path=str(src)))
    with db.session() as manager:
        file = Path(manager.get(key)['path'])
        assert file.is_relative_to(root) and not src.samefile(file)

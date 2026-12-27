"""A native replay must never resolve an identical hand ID in the newly active archive."""
from contextlib import closing
import desktop


def test_replay_can_read_pinned_archive(monkeypatch, tmp_path):
    import store
    import database_manager as db
    from tests.fixtures import walk
    monkeypatch.setattr(store, 'db_path', lambda: tmp_path / 'main.sqlite3')
    with db.session() as manager:
        old = manager.get()['id']
        with closing(manager.connect()) as c:
            store.import_paths(c, [write(tmp_path / 'old.txt', walk(831))])
    with db.session() as manager:
        new = manager.create('Second')
        manager.switch(new)
        with closing(manager.connect()) as c:
            store.import_paths(c, [write(tmp_path / 'new.txt', walk(831).replace('[As Ad]', '[Ks Kd]'))])
    assert '[Ks Kd]' in desktop.run('replay', 'BR831')['raw']
    assert '[As Ad]' in desktop.run('replay', 'BR831', archive_id=old)['raw']


def write(path, text):
    path.write_text(text, encoding='utf-8')
    return path

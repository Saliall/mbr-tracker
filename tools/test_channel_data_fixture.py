"""Synthetic fixture for Windows continuity tests from the previous profile."""
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from unittest.mock import patch

import database_manager as db
import range_library
import store
import strategy_lab
from tests.fixtures import walk

RANGE_TEXT = 'AsKs:33.333333333333333,QQ:10.000000000000001'


def _hash(c, query):
    h = hashlib.sha256()
    for row in c.execute(query):
        h.update(json.dumps(tuple(row), ensure_ascii=False, separators=(',', ':')).encode())
        h.update(b'\n')
    return h.hexdigest()


def snapshot(base, profile):
    root = Path(base) / profile / 'MBRTracker'
    result = {}
    with closing(sqlite3.connect(root / 'catalog.sqlite3')) as c:
        paths = c.execute('SELECT name,path,owned,active FROM files ORDER BY id').fetchall()
        result['catalog'] = [list(r) for r in paths]
        assert c.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
    for name, path, _, _ in paths:
        with closing(sqlite3.connect(path)) as c:
            assert c.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
            result[name] = dict(count=c.execute('SELECT count(*) FROM hands').fetchone()[0],
                version=c.execute('PRAGMA user_version').fetchone()[0],
                hands=_hash(c, 'SELECT * FROM hands ORDER BY id'),
                players=_hash(c, 'SELECT * FROM players ORDER BY hand_id,name'),
                stats=_hash(c, 'SELECT * FROM stats ORDER BY hand_id,name,stat'))
    for filename, command in (('range-library.sqlite3', range_library.command),
                                ('strategy-library.sqlite3', strategy_lab.command)):
        path = root / filename
        listing = command(path, {'action':'list'})
        result[filename] = dict(listing=listing, ranges=[command(path, {'action':'get','id':r['id']}) for r in listing['ranges']])
    path = root / 'strategy-library.sqlite3'
    index = strategy_lab.command(path, {'action':'study_index'})
    result['training'] = dict(index=index, history=[strategy_lab.command(path, {'action':'study_session','id':r['id']}) for r in index['history']])
    return result


def seed(base, profile='MBRTrackerRangeLab', count=75000):
    """Populate actual schema with one valid hand and explicit synthetic replicas."""
    scope = Path(base).absolute() / profile
    scope.mkdir(parents=True, exist_ok=True)
    with patch.dict('os.environ', LOCALAPPDATA=str(scope)):
        root = store.db_path().parent
        with db.session() as manager, closing(manager.connect()) as c:
            hand = root / 'fixture.txt'
            hand.write_text(walk(871), encoding='utf-8')
            assert store.import_paths(c, [hand]) == ({'rush':1}, [])
            c.execute('CREATE TEMP TABLE copies(id TEXT PRIMARY KEY)')
            c.executemany('INSERT INTO copies VALUES (?)', ((f'BR{1000+i}',) for i in range(count-1)))
            for table, field in [('hands','id'),('players','hand_id'),('stats','hand_id')]:
                # Synthetic replicas, preserving the original row facts. Raw
                # text is NOT an archive for import/reanalysis.
                cols = ','.join('x.id' if r[1]==field else 'z.'+r[1]
                                for r in c.execute('PRAGMA table_info('+table+')'))
                c.execute(f'INSERT INTO {table} SELECT {cols} FROM copies x JOIN {table} z ON z.{field}=\'BR871\'')
            c.commit()
            assert c.execute('SELECT count(*) FROM hands').fetchone()[0] == count
        db.command({'action':'create','name':'Second archive'})
        hand.unlink()
        rdb = root / 'range-library.sqlite3'
        sdb = root / 'strategy-library.sqlite3'
        folder = range_library.command(rdb, {'action':'folder_create','parent':'root','name':'Избранное'})['created']
        range_library.command(rdb, {'action':'range_save','folder':folder,'name':'Suit test','text':RANGE_TEXT})
        strategy = strategy_lab.blank()
        combo = strategy_lab.model()['AKs'][0]
        mix = {'raise': 75000000, 'call': 25000000}
        strategy['combos'][combo] = mix
        strategy['context'] = {'hero':'BTN','stack':'15'}
        sid = strategy_lab.command(sdb, {'action':'range_save','folder':'root','name':'Test strategy','text':json.dumps(strategy)})['created']
        strategy_lab.command(sdb, {'action':'study_set','name':'Saved setup','config':dict(weights={sid:1}, count=10,
            folds={}, hands=['AKs'], rng=True, skipFolds=False)})
        strategy_lab.command(sdb, {'action':'study_finish','name':'Test practice','data':dict(
            spots={sid:dict(actions=strategy['actions'],context=strategy['context'],name='Test strategy')},
            answers=[dict(id=sid,hand='AKs',combo=combo,mix=mix,roll=17,choice='call')])})
    return snapshot(base, profile)


def check(base, profile, expected):
    assert snapshot(base, profile) == expected, 'Existing profile data changed'

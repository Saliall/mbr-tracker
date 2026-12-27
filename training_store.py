"""Small versioned study records alongside, but independent of, strategy exports."""
from contextlib import closing
from hashlib import sha256
import re
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from range_library import name, one, prepare_archive

STUDY = """
CREATE TABLE IF NOT EXISTS training_sets_v1 (
 name TEXT PRIMARY KEY, config TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS training_log_v1 (
 id TEXT PRIMARY KEY, created INTEGER NOT NULL DEFAULT (unixepoch()),
 name TEXT NOT NULL, count INTEGER NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS training_links_v1 (
 scope TEXT PRIMARY KEY, strategy TEXT NOT NULL REFERENCES ranges(id) ON DELETE CASCADE,
 metadata TEXT NOT NULL, actions TEXT NOT NULL);
"""


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':'))


def signature(text):
    doc = json.loads(text)
    return encode([doc["actions"], doc["context"]])


# One candidate per immutable session, spot and RNG mode, only for mixed
# non-retry answers. rowid order in the existing log is the historical order.
CANDIDATES = """
CREATE TABLE training_candidates_v1(
 ord INTEGER PRIMARY KEY, session TEXT NOT NULL REFERENCES training_log_v1(id) ON DELETE CASCADE,
 spot TEXT NOT NULL, rng INTEGER NOT NULL, sig BLOB NOT NULL);
CREATE INDEX training_candidates_lookup_v1 ON training_candidates_v1(spot,rng,sig,ord DESC);
"""
DISTANCE_SQL = """
SELECT l.data FROM training_candidates_v1 k JOIN training_log_v1 l ON l.id=k.session
WHERE k.spot=? AND k.rng=? AND k.sig=? ORDER BY k.ord DESC
"""

def fingerprint(spot):
    return sha256(encode([spot['actions'], spot['context']]).encode('utf-8')).digest()

def add_candidates(c, session, data):
    if data.get('retry'):
        return
    eligible = {(a['id'], a['roll'] is not None) for a in data['answers'] if len(a['mix']) > 1}
    c.executemany('INSERT INTO training_candidates_v1(session,spot,rng,sig) VALUES(?,?,?,?)',
                  ((session,key,rng,fingerprint(data['spots'][key])) for key,rng in eligible))

def prepare_history(c):
    prepare_archive(c)
    def ready():
        return c.execute("SELECT 1 FROM sqlite_master WHERE name='training_candidates_v1' AND type='table'").fetchone()
    if ready():
        return
    # A legacy archive may be opened by two processes at once. Do not publish
    # a partially backfilled index or duplicate rows on the second opener.
    with c:
        c.execute('BEGIN IMMEDIATE')
        if ready():
            return
        for ddl in (STUDY+CANDIDATES).split(';'):
            if ddl.strip():
                c.execute(ddl)
        refresh_index(c)

def marker(c):
    return c.execute("SELECT value FROM meta WHERE key='training_index_last_id_v1'").fetchone()

def current(c):
    last=c.execute('SELECT id FROM training_log_v1 ORDER BY rowid DESC LIMIT 1').fetchone()
    m=marker(c)
    return m is not None and m[0]==(last[0] if last else '')

def mark(c,key):
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('training_index_last_id_v1',?)",(key,))

def refresh_index(c):
    # Old versions only append to the immutable log; keep their new sessions
    # visible too. Store the stable session ID, not SQLite rowid across VACUUM.
    m=marker(c)
    pos=(c.execute('SELECT rowid FROM training_log_v1 WHERE id=?',(m[0],)).fetchone()
         if m and m[0] else None)
    if pos is None:
        c.execute('DELETE FROM training_candidates_v1')
    key=m[0] if pos else ''
    for key,raw in c.execute('SELECT id,data FROM training_log_v1 WHERE rowid>? ORDER BY rowid',
                             (pos[0] if pos else 0,)):
        add_candidates(c,key,json.loads(raw))
    mark(c,key)


def stage(c,p):
    token = p['token']
    if not isinstance(token,str) or not re.fullmatch(r'[0-9a-f]{32}',token):
        raise ValueError('Invalid session transfer id')
    c.execute("""CREATE TABLE IF NOT EXISTS training_stage_v1(
                 token TEXT NOT NULL, part INTEGER NOT NULL, created INTEGER NOT NULL DEFAULT (unixepoch()),
                 data TEXT NOT NULL, PRIMARY KEY(token,part))""")
    if p['action'] == 'study_discard_stage':
        c.execute('DELETE FROM training_stage_v1 WHERE token=?',(token,))
        return
    if p['action'] == 'study_stage':
        part, spots = p['part'],p['spots']
        if type(part) is not int or not 0<=part<200 or not isinstance(spots,dict) or not 1<=len(spots)<=200:
            raise ValueError('Invalid session transfer part')
        c.execute('DELETE FROM training_stage_v1 WHERE created < unixepoch()-86400')
        c.execute('INSERT INTO training_stage_v1(token,part,data) VALUES(?,?,?)',(token,part,encode(spots)))
        return
    count, spots = 0, {}
    if type(p['parts']) is not int or not 1<=p['parts']<=200 or 'spots' in p['data']:
        raise ValueError('Invalid session transfer')
    for nr,raw in c.execute('SELECT part,data FROM training_stage_v1 WHERE token=? ORDER BY part',(token,)):
        group=json.loads(raw)
        if nr!=count or spots.keys() & group.keys() or len(spots)+len(group)>200:
            raise ValueError('Invalid session transfer parts')
        count+=1
        spots.update(group)
    if count!=p['parts']:
        raise ValueError('Incomplete session transfer')
    c.execute('DELETE FROM training_stage_v1 WHERE token=?',(token,))
    return dict(p['data'],spots=spots)


def check_config(cfg):
    from strategy_lab import model
    weights = cfg['weights']
    if (not isinstance(weights, dict) or not weights or len(weights) > 10000
            or any(type(w) is not int or not 1 <= w <= 1000 for w in weights.values())
            or type(cfg['count']) is not int or not 1 <= cfg['count'] <= 200
            or not isinstance(cfg['folds'], dict) or not isinstance(cfg['hands'], list)
            or not set(cfg['hands']).issubset(model())
            or any(type(cfg[k]) is not bool for k in ('rng', 'skipFolds'))):
        raise ValueError('Invalid training configuration')


def check_session(data):
    from strategy_lab import model, validate, UNIT
    spots, answers = data['spots'], data['answers']
    if not isinstance(spots, dict) or not isinstance(answers, list) or not 1 <= len(answers) <= 200:
        raise ValueError('Invalid session')
    actions = {}
    for key, spot in spots.items():
        name(spot['name'])
        validate(dict(version=1, actions=spot['actions'], context=spot['context'], combos={}, notes=''))
        actions[key] = {a['id'] for a in spot['actions']}
    for row in answers:
        ids = actions[row['id']]
        mix, roll = row['mix'], row['roll']
        if (row['choice'] not in ids or row['combo'] not in model().get(row['hand'], ())
                or not isinstance(mix, dict) or not set(mix).issubset(ids)
                or any(type(n) is not int or n <= 0 for n in mix.values()) or sum(mix.values()) != UNIT
                or roll is not None and (type(roll) is not int or not 0 <= roll < UNIT)):
            raise ValueError('Invalid training answer')


def execute(c, p):
    action = p['action']
    if action in ('study_stage','study_discard_stage'):
        return stage(c,p)
    if action == 'study_distance':
        # The stored mixes are the targets at the time of each answer. Never
        # rescore an old question with the current document or pool retries.
        key, spot = p['id'], p['spot']
        rows = []
        for (raw,) in c.execute(DISTANCE_SQL,(key,p['rng'],fingerprint(spot))):
            data = json.loads(raw)
            saved = data['spots'].get(key)
            if (data.get('retry') or not saved or saved['context'] != spot['context']
                    or saved['actions'] != spot['actions']):
                continue
            for answer in reversed(data['answers']):
                if (answer['id'] == key and len(answer['mix']) > 1
                        and (answer['roll'] is not None) == p['rng']):
                    rows.append(answer)
                    if len(rows) == 1000:
                        return rows
        return rows
    if action == 'study_set':
        cfg = p['config']
        check_config(cfg)
        c.execute('INSERT OR REPLACE INTO training_sets_v1 VALUES (?,?)', (name(p['name']), encode(cfg)))
    elif action == 'study_remove':
        c.execute('DELETE FROM training_sets_v1 WHERE name=?', (name(p['name']),))
    elif action == 'study_finish':
        data = stage(c,p) if 'token' in p else p['data']
        check_session(data)
        key = uuid4().hex
        c.execute('INSERT INTO training_log_v1(id,name,count,data) VALUES(?,?,?,?)',
                  (key, name(p['name']), len(data['answers']), encode(data)))
        add_candidates(c,key,data)
        mark(c,key)
        return key
    elif action == 'study_session':
        return json.loads(one(c, 'SELECT data FROM training_log_v1 WHERE id=?', (p['id'],))['data'])
    elif action in ('study_bind', 'study_link', 'study_unbind'):
        scope = p['scope']
        if not isinstance(scope, str) or not 1 <= len(scope) <= 65536:
            raise ValueError('Invalid scope')
        if action == 'study_unbind':
            c.execute('DELETE FROM training_links_v1 WHERE scope=?', (scope,))
            return None
        if action == 'study_bind':
            row = one(c, 'SELECT text FROM ranges WHERE id=?', (p['id'],))
            meta = signature(row['text'])
            ids = {a['id'] for a in json.loads(row['text'])['actions']}
            if (not p['actions'] or not isinstance(p['actions'], list)
                    or not set(p['actions']) <= ids or len(set(p['actions'])) != len(p['actions'])
                    or encode(p['metadata']) != meta):
                raise ValueError('Check strategy and actions')
            c.execute('INSERT OR REPLACE INTO training_links_v1 VALUES(?,?,?,?)',
                      (scope, p['id'], meta, encode(p['actions'])))
        r = c.execute('SELECT r.id,r.name,r.text,l.metadata,l.actions FROM training_links_v1 l '
                      'JOIN ranges r ON r.id=l.strategy WHERE l.scope=?', (scope,)).fetchone()
        return (dict(id=r['id'], name=r['name'], actions=json.loads(r['actions']),
                     context=json.loads(r['metadata'])[1], stale=signature(r['text']) != r['metadata']) if r else None)
    elif action != 'study_index':
        raise ValueError('Invalid training command')
    offset = int(p.get('offset', 0))
    return dict(sets=[dict(name=n, config=json.loads(v)) for n, v in
                      c.execute('SELECT name,config FROM training_sets_v1 ORDER BY name')],
                history=[dict(r) for r in c.execute('SELECT id,name,count,created FROM training_log_v1 '
                                                    'ORDER BY rowid DESC LIMIT 25 OFFSET ?', (offset,))],
                total=c.execute('SELECT COUNT(*) FROM training_log_v1').fetchone()[0])


def command(db, payload):
    Path(db).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db)) as c:
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        prepare_history(c)
        with c:
            c.execute('BEGIN' if payload['action'] in ('study_link','study_index','study_session','study_distance') else 'BEGIN IMMEDIATE')
            if payload['action'] in ('study_distance','study_finish') and not current(c):
                if payload['action']=='study_distance':
                    c.rollback()
                    c.execute('BEGIN IMMEDIATE')
                if not current(c):
                    refresh_index(c)
            return execute(c, payload)

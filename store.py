"""Local SQLite storage; imports are incremental and conflict-aware."""
import zipfile, sqlite3, json, hashlib, os
from pathlib import Path
from collections import Counter
from core import parse, texts, hands
from ev import adjusted

SCHEMA='''
CREATE TABLE IF NOT EXISTS hands(id TEXT PRIMARY KEY,tournament TEXT NOT NULL,stage TEXT NOT NULL,table_size INTEGER,played TEXT,buyin TEXT,level INTEGER,bb INTEGER,raw TEXT NOT NULL,digest TEXT NOT NULL,board TEXT,actions TEXT,net INTEGER,ev REAL,ev_status TEXT);
CREATE TABLE IF NOT EXISTS players(hand_id TEXT REFERENCES hands(id) ON DELETE CASCADE,name TEXT,seat INTEGER,position TEXT,stack INTEGER,effective_bb REAL,paid INTEGER,won INTEGER,cards TEXT,folded INTEGER,PRIMARY KEY(hand_id,name));
CREATE TABLE IF NOT EXISTS stats(hand_id TEXT,name TEXT,stat TEXT,hits INTEGER,opps INTEGER,PRIMARY KEY(hand_id,name,stat),FOREIGN KEY(hand_id,name) REFERENCES players(hand_id,name) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS final_context(
    hand_id TEXT PRIMARY KEY REFERENCES hands(id) ON DELETE CASCADE,
    participants INTEGER NOT NULL, prior TEXT, active INTEGER, facing_push INTEGER,
    effective_bb REAL NOT NULL, vs_bb REAL, decisions TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS partial_tournaments(tournament TEXT PRIMARY KEY);
CREATE INDEX IF NOT EXISTS final_filter ON final_context(participants,prior,effective_bb);
CREATE INDEX IF NOT EXISTS hands_filter ON hands(stage,played,buyin,level);
CREATE INDEX IF NOT EXISTS hands_by_tournament ON hands(tournament,played,id);
CREATE INDEX IF NOT EXISTS players_filter ON players(name,position,effective_bb,hand_id);
CREATE INDEX IF NOT EXISTS stats_filter ON stats(name,hand_id,stat);
'''
def db_path():
    p=Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))/'MBRTracker'; p.mkdir(parents=True,exist_ok=True); return p/'tracker.sqlite3'
ANALYSIS_VERSION=4


def save_analysis(c, h):
    if h.stage == 'final':
        first = next((d for d in h.decisions if d['street'] == 0), {})
        start = min(h.hero.stack, max(p.stack for p in h.players.values() if p is not h.hero)) / h.bb
        c.execute('INSERT OR REPLACE INTO final_context VALUES(?,?,?,?,?,?,?,?)',
                  (h.id, len(h.players), first.get('prior'), first.get('active'),
                   first.get('facing_push'), first.get('effective_bb', start), first.get('vs_bb'), json.dumps(h.decisions)))
    c.executemany('INSERT INTO stats VALUES(?,?,?,?,?)',
                  [(h.id,n,k,a,b) for n,p in h.players.items() for k,(a,b) in p.stats.items()])


def needs_reanalysis(c):
    return c.execute('PRAGMA user_version').fetchone()[0]<ANALYSIS_VERSION

def _saved_hands(c, stages):
    after = ''
    while True:
        batch = c.execute('SELECT id,raw,net,stage FROM hands WHERE stage IN '+stages+
                          ' AND id>? ORDER BY id LIMIT 512', (after,)).fetchall()
        if not batch:
            return
        yield from batch
        after = batch[-1]['id']


def rebuild_analysis(c, progress=lambda n:None):
    """Atomic recalculation from stored original hands; no deletion/reimport."""
    if not needs_reanalysis(c): return
    with c:
        c.execute('BEGIN IMMEDIATE')
        # Recheck after getting the writer lock (another instance might have migrated).
        if not needs_reanalysis(c): return
        previous=c.execute('PRAGMA user_version').fetchone()[0]
        stages="('rush','final')" if previous<3 else "('final')"
        total=c.execute('SELECT count(*) FROM hands WHERE stage IN '+stages).fetchone()[0]
        rows=_saved_hands(c,stages)
        for i,row in enumerate(rows,1):
            h=parse(row['raw'])
            if h.id!=row['id'] or h.stage!=row['stage'] or h.hero.won-h.hero.paid!=row['net']:
                raise ValueError('Stored hand failed reanalysis invariant: '+row['id'])
            value,status=adjusted(h)
            c.execute('UPDATE hands SET ev=?,ev_status=? WHERE id=?',(value,status,h.id))
            c.execute('DELETE FROM stats WHERE hand_id=?',(h.id,))
            if h.stage=='final':
                c.executemany('UPDATE players SET position=? WHERE hand_id=? AND name=?',
                              [(p.position,h.id,n) for n,p in h.players.items()])
            save_analysis(c,h)
            if i%100==0 or i==total: progress({'reanalyzed':i,'total':total})
        c.execute(f'PRAGMA user_version={ANALYSIS_VERSION}')

def connect(path=None, *, migrate=True, progress=lambda n:None):
    c=sqlite3.connect(path or db_path(),timeout=30,uri=isinstance(path,str) and path.startswith("file:"))
    try:
        c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA journal_mode=WAL'); c.executescript(SCHEMA)
        if migrate: rebuild_analysis(c,progress)
        return c
    except Exception:
        c.close(); raise

_FATAL_IMPORT_CODES = {
    sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR, sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB,
    sqlite3.SQLITE_READONLY, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED,
    sqlite3.SQLITE_NOMEM, sqlite3.SQLITE_PROTOCOL,
}


def import_paths(c,paths,progress=lambda n:None):
    rebuild_analysis(c,progress)
    counts=Counter(); errors=[]
    def fail(msg):
        counts['errors']+=1
        if len(errors)<500: errors.append(msg)
    for path in paths:
        try:
            for source,txt in texts(path,lambda name,error:fail(f'{name}: {error}')):
                found=False
                for raw in hands(txt):
                    found=True
                    try:
                        digest=hashlib.sha256(raw.encode()).hexdigest(); ident=raw.split(':',1)[0].split('#')[-1]
                        row=c.execute('SELECT digest FROM hands WHERE id=?',(ident,)).fetchone()
                        if row:
                            if row[0]!=digest: raise ValueError('conflicting duplicate')
                            counts['duplicates']+=1; continue
                        h=parse(raw); actual=h.hero.won-h.hero.paid
                        ev,status=adjusted(h) if h.stage in ('rush','final') else (None,'not analyzed')
                        with c:
                            c.execute('INSERT INTO hands VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(h.id,h.tournament,h.stage,h.table_size,h.date,h.buyin,h.level,h.bb,h.raw,digest,json.dumps(h.board),json.dumps(h.actions),actual,ev,status))
                            for n,p in h.players.items():
                                eff=min(p.stack,max((q.stack for m,q in h.players.items() if m!=n),default=0))/h.bb
                                c.execute('INSERT INTO players VALUES(?,?,?,?,?,?,?,?,?,?)',(h.id,n,p.seat,p.position,p.stack,eff,p.paid,p.won,json.dumps(p.cards),int(p.folded)))
                            if h.stage in ('rush','final'): save_analysis(c,h)
                        counts[h.stage]+=1
                        if sum(counts.values())%100==0: progress(dict(counts))
                    except (ValueError,OverflowError,KeyError,IndexError,sqlite3.Error) as e:
                        if isinstance(e,sqlite3.Error) and (getattr(e,'sqlite_errorcode',0)&0xff) in _FATAL_IMPORT_CODES:
                            counts['stopped']=1
                            fail(f'Import stopped; committed hands kept: {source}: {e}')
                            return dict(counts),errors
                        fail(f'{source}: {raw.splitlines()[0]}: {e}')
                if not found: fail(f'{source}: no compatible PokerCraft BR hands')
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile) as e: fail(f'{path}: {e}')
    return dict(counts),errors

def selection(position='',min_bb=None,max_bb=None,buyin='',date_from='',date_to='',level=None):
    where=["h.stage='rush'","p.name='Hero'"]; args=[]
    for cond,val in [('p.position=?',position),('p.effective_bb>=?',min_bb),('p.effective_bb<?',max_bb),('h.buyin=?',buyin),('h.played>=?',date_from),('h.played<?',date_to),('h.level=?',level)]:
        if val is not None and val!='': where.append(cond);args.append(val)
    return ' FROM hands h JOIN players p ON p.hand_id=h.id WHERE '+' AND '.join(where),args

def report(c,**filters):
    q,args=selection(**filters)
    row=c.execute('SELECT count(*) n,coalesce(sum(h.net),0) chips,coalesce(sum(h.ev),0) ev,coalesce(100*avg(1.0*h.net/h.bb),0) bb100,coalesce(100*avg(h.ev/h.bb),0) evbb100,sum(h.ev_status IN (\'unresolved\',\'partial\')) unresolved'+q,args).fetchone()
    st=c.execute('SELECT s.stat,sum(s.hits) hits,sum(s.opps) opps FROM stats s JOIN (SELECT h.id'+q+') x ON s.hand_id=x.id WHERE s.name=\'Hero\' GROUP BY s.stat ORDER BY s.stat',args).fetchall()
    return dict(row),[dict(r) for r in st]

def list_hands(c,**filters):
    q,args=selection(**filters)
    return c.execute('SELECT h.id,h.played,p.position,p.effective_bb,h.net,h.ev,h.ev_status'+q+' ORDER BY h.played DESC,h.id DESC LIMIT 1000',args).fetchall()

def graph(c,*,total=None,**filters):
    q,args=selection(**filters)
    if total is None: total=c.execute('SELECT count(*)'+q,args).fetchone()[0]
    rows=c.execute('SELECT h.net*1.0/h.bb actual,h.ev/h.bb ev'+q+' ORDER BY h.played,h.id',args)
    out=[(0,0)]; a=b=0; step=max(1,total//800)
    for i,r in enumerate(rows,1):
        a+=r[0]; b+=r[1]
        if i%step==0 or i==total: out.append((a,b))
    return out

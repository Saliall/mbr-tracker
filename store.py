"""Local SQLite storage; imports are incremental and conflict-aware."""
import zipfile, sqlite3, json, os, hashlib
from pathlib import Path
from collections import Counter
from core import TABLE, HAND_START, parse, texts, hands, tournament_finish, TournamentFinish
from decimal import Decimal, InvalidOperation
from ev import adjusted
import financial
from limit_key import limit_key
from ev_coverage import sql as coverage_sql

SCHEMA='''
CREATE TABLE IF NOT EXISTS hands(id TEXT PRIMARY KEY,tournament TEXT NOT NULL,stage TEXT NOT NULL,table_size INTEGER,played TEXT,buyin TEXT,level INTEGER,bb INTEGER,raw TEXT NOT NULL,digest TEXT NOT NULL,board TEXT,actions TEXT,net INTEGER,ev REAL,ev_status TEXT);
CREATE TABLE IF NOT EXISTS players(hand_id TEXT REFERENCES hands(id) ON DELETE CASCADE,name TEXT,seat INTEGER,position TEXT,stack INTEGER,effective_bb REAL,paid INTEGER,won INTEGER,cards TEXT,folded INTEGER,PRIMARY KEY(hand_id,name));
CREATE TABLE IF NOT EXISTS stats(hand_id TEXT,name TEXT,stat TEXT,hits INTEGER,opps INTEGER,PRIMARY KEY(hand_id,name,stat),FOREIGN KEY(hand_id,name) REFERENCES players(hand_id,name) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS final_context(
    hand_id TEXT PRIMARY KEY REFERENCES hands(id) ON DELETE CASCADE,
    participants INTEGER NOT NULL, prior TEXT, active INTEGER, facing_push INTEGER,
    effective_bb REAL NOT NULL, vs_bb REAL, decisions TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS partial_tournaments(tournament TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS pokercraft_finishes(tournament TEXT PRIMARY KEY, evidence TEXT);
CREATE INDEX IF NOT EXISTS final_filter ON final_context(participants,prior,effective_bb);
CREATE TABLE IF NOT EXISTS audit24_state(done INTEGER PRIMARY KEY CHECK(done=1));
CREATE TABLE IF NOT EXISTS audit241_state(done INTEGER PRIMARY KEY CHECK(done=1));
CREATE TABLE IF NOT EXISTS audit_real_state(done INTEGER PRIMARY KEY CHECK(done=1));
CREATE TABLE IF NOT EXISTS audit_stage_evidence_state(done INTEGER PRIMARY KEY CHECK(done=1));
CREATE TABLE IF NOT EXISTS audit2_stage_order_state(done INTEGER PRIMARY KEY CHECK(done=1));
CREATE TABLE IF NOT EXISTS audit2_ev_state(done INTEGER PRIMARY KEY CHECK(done=1));
CREATE TABLE IF NOT EXISTS audit4_evidence_state(done INTEGER PRIMARY KEY CHECK(done=1));
CREATE TABLE IF NOT EXISTS audit3_blind_roles_state(done INTEGER PRIMARY KEY CHECK(done=1));
CREATE TABLE IF NOT EXISTS ev_diagnostics(hand_id TEXT PRIMARY KEY REFERENCES hands(id) ON DELETE CASCADE,reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS summary_diagnostics(digest TEXT PRIMARY KEY,raw TEXT NOT NULL,reason TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS hands_buyin ON hands(buyin);
CREATE INDEX IF NOT EXISTS hands_filter ON hands(stage,played,buyin,level);
CREATE INDEX IF NOT EXISTS hands_by_tournament ON hands(tournament,played,id);
CREATE INDEX IF NOT EXISTS players_filter ON players(name,position,effective_bb,hand_id);
CREATE INDEX IF NOT EXISTS stats_filter ON stats(name,hand_id,stat);
''' + financial.SCHEMA
def db_path():
    p=Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))/'MBRTracker'; p.mkdir(parents=True,exist_ok=True); return p/'tracker.sqlite3'
ANALYSIS_VERSION=7


def save_analysis(c, h):
    # Unknown retains literal chips/raw, but no phase-specific opportunity ledger.
    if h.stage not in ('rush','final'):
        return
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
    # Prior to rebuilding any supported old ledger, create a verified
    # snapshot. Preserve the v6 rollback filename contract.
    previous=c.execute('PRAGMA user_version').fetchone()[0]
    filename=c.execute('PRAGMA database_list').fetchone()[2]
    if filename and c.execute('SELECT 1 FROM hands LIMIT 1').fetchone():
        from database_manager import snapshot
        from uuid import uuid4
        original=Path(filename)
        label='pre-alpha22-v6' if previous==6 else f'pre-alpha24.2-analysis-v{previous}'
        backup=original.with_name(original.name+'.'+label+'-'+uuid4().hex[:12]+'.sqlite3')
        snapshot(original,backup)
    with c:
        c.execute('BEGIN IMMEDIATE')
        # Recheck after getting the writer lock (another instance might have migrated).
        if not needs_reanalysis(c): return
        previous=c.execute('PRAGMA user_version').fetchone()[0]
        if previous>=4:
            total=c.execute("SELECT COUNT(*) FROM hands").fetchone()[0]
            for i,row in enumerate(_saved_hands(c,"('rush','final','unknown')"),1):
                h=parse(row["raw"])
                if h.stage=="unknown" and row["stage"]=="rush" and h.table_size in (2,3,4):
                    h.stage_evidence="rush"
                if h.id!=row['id'] or h.stage!=row['stage'] or h.hero.won-h.hero.paid!=row['net']:
                    raise ValueError('Stored hand failed reanalysis invariant: '+row['id'])
                c.execute('DELETE FROM stats WHERE hand_id=?',(h.id,))
                save_analysis(c,h)
                if i%100==0 or i==total:
                    progress({'reanalyzed':i,'total':total})
            c.execute(f'PRAGMA user_version={ANALYSIS_VERSION}')
            return
        stages="('rush','final')" if previous<3 else "('final')"
        total=c.execute('SELECT count(*) FROM hands WHERE stage IN '+stages).fetchone()[0]
        rows=_saved_hands(c,stages)
        for i,row in enumerate(rows,1):
            h=parse(row['raw'])
            if h.id!=row['id'] or h.stage!=row['stage'] or h.hero.won-h.hero.paid!=row['net']:
                raise ValueError('Stored hand failed reanalysis invariant: '+row['id'])
            notes=[]
            value,status=adjusted(h,notes)
            c.execute('UPDATE hands SET ev=?,ev_status=? WHERE id=?',(value,status,h.id))
            save_ev_diagnostics(c,h.id,notes)
            c.execute('DELETE FROM stats WHERE hand_id=?',(h.id,))
            if h.stage=='final':
                c.executemany('UPDATE players SET position=? WHERE hand_id=? AND name=?',
                              [(p.position,h.id,n) for n,p in h.players.items()])
            save_analysis(c,h)
            if i%100==0 or i==total: progress({'reanalyzed':i,'total':total})
        if previous==3:
            # v3 already has the legacy Rush ledger. Add the new rows without
            # recalculating chip results or counting the old opportunities twice.
            for row in _saved_hands(c,"('rush')"):
                h=parse(row["raw"])
                if h.stage=="unknown" and h.table_size in (2,3,4):
                    h.stage_evidence="rush"
                if h.id!=row['id'] or h.stage!='rush' or h.hero.won-h.hero.paid!=row['net']:
                    raise ValueError('Stored hand failed reanalysis invariant: '+row['id'])
                c.execute('DELETE FROM stats WHERE hand_id=?',(h.id,))
                save_analysis(c,h)
        c.execute(f'PRAGMA user_version={ANALYSIS_VERSION}')

def connect(path=None, *, migrate=True, progress=lambda n:None):
    c=sqlite3.connect(path or db_path(),timeout=30,uri=isinstance(path,str) and path.startswith("file:"))
    from line_filters import register
    from stack_analytics import register as register_stack
    register(c)
    register_stack(c)
    try:
        c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
        # Determine schema before any CREATE or journal-mode write. Manager
        # validation accepts only known legacy absences; direct callers must
        # pass that same validation before their old schema is altered.
        from database_manager import expected_schema, inspect_db, snapshot
        objects=dict(c.execute("SELECT name,type FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'"))
        existing={name for name,kind in objects.items() if kind=='table'}
        fresh=not objects
        missing=expected_schema().keys()-existing
        if not fresh and missing:
            version=inspect_db(c)
            filename=c.execute('PRAGMA database_list').fetchone()[2]
            if filename:
                from uuid import uuid4
                original=Path(filename)
                backup=original.with_name(original.name+f'.pre-alpha24.2-schema-v{version}-'+uuid4().hex[:12]+'.sqlite3')
                snapshot(original,backup)
        c.execute('PRAGMA journal_mode=WAL')
        # All additive table DDL commits together; current databases do not
        # take a new write transaction merely on report/status connections.
        if missing:
            version_sql=f'PRAGMA user_version={ANALYSIS_VERSION};' if fresh else ''
            c.executescript('BEGIN IMMEDIATE;\n'+SCHEMA+version_sql+'\nCOMMIT;')
        else:
            c.executescript(SCHEMA)
        if migrate:
            rebuild_analysis(c,progress)
            migrate_audit24(c)
            migrate_real_integrity(c,progress)
        return c
    except Exception:
        c.close(); raise

def normalize_limits(c):
    # Only update representations which actually differ. Old releases can
    # still read the same schema; preserved raw history and equity are untouched.
    # Called even on repeated interactive reads to detect legacy writers.
    # DISTINCT alone walks one index entry per hand. Seek to each next raw
    # key in the existing hands_buyin index instead. With unusually many
    # denominations, switch to a sequential DISTINCT for the remaining tail.
    # Both paths share a single SQLite snapshot; 64 is not a buy-in limit.
    values = c.execute("""
        WITH RECURSIVE levels(value,n) AS (
            SELECT (SELECT min(buyin) FROM hands WHERE buyin>''),1
            UNION ALL
            SELECT (SELECT min(buyin) FROM hands WHERE buyin>levels.value), n+1
              FROM levels WHERE value IS NOT NULL AND n<64
        )
        SELECT value FROM levels WHERE value IS NOT NULL
        UNION ALL
        SELECT DISTINCT buyin FROM hands WHERE buyin>(SELECT value FROM levels WHERE n=64)
    """).fetchall()
    changes = []
    for (old,) in values:
        try: new = limit_key(old)
        except ValueError: continue
        if new != old: changes.append((new, old))
    if changes:
        c.executemany("UPDATE hands SET buyin=? WHERE buyin=?", changes)


def save_ev_diagnostics(c, ident, notes):
    if notes:
        c.execute('INSERT OR REPLACE INTO ev_diagnostics VALUES(?,?)',(ident,notes[0]))
    else:
        c.execute('DELETE FROM ev_diagnostics WHERE hand_id=?',(ident,))


def ev_diagnostic_counts(c):
    return dict(c.execute('SELECT reason,count(*) FROM ev_diagnostics GROUP BY reason'))


def migrate_audit24(c):
    """Atomic legacy repair and alpha.24.1 recovery; no full equity replay."""
    if c.execute("SELECT 1 FROM audit24_state").fetchone() and c.execute("SELECT 1 FROM audit241_state").fetchone():
        with c: normalize_limits(c)
        return
    from ev import repair_stored_mixed, recover_stored_mixed
    with c:
        c.execute('BEGIN IMMEDIATE')
        legacy=not c.execute("SELECT 1 FROM audit24_state").fetchone()
        recover=not c.execute("SELECT 1 FROM audit241_state").fetchone()
        normalize_limits(c)
        if not (legacy or recover): return
        # Narrow by persisted EV/status and actual live contribution caps.
        predicate = "h.ev_status IN ('adjusted','partial')" if legacy else "h.ev_status='unresolved' AND h.ev=h.net"
        repair=repair_stored_mixed if legacy else recover_stored_mixed
        candidates=c.execute(f"""SELECT h.id,h.raw,h.ev,h.ev_status,h.net FROM hands h
            WHERE {predicate} AND h.ev IS NOT NULL
              AND (SELECT count(*) FROM players p WHERE p.hand_id=h.id AND NOT p.folded)>=3
              AND (SELECT min(paid)<max(paid) FROM players p WHERE p.hand_id=h.id AND NOT p.folded)""")
        for ident,raw,old,status,net in candidates:
            h=parse(raw)
            if h.id!=ident or h.hero.won-h.hero.paid!=net:
                raise ValueError('Stored hand failed mixed EV recovery invariant: '+ident)
            notes=[]
            value,state=repair(h,old,status,notes)
            if value!=old or state!=status:
                c.execute('UPDATE hands SET ev=?,ev_status=? WHERE id=?',(value,state,ident))
            save_ev_diagnostics(c,ident,notes)
        c.execute('INSERT OR IGNORE INTO audit24_state VALUES(1)')
        c.execute('INSERT OR IGNORE INTO audit241_state VALUES(1)')

_FATAL_IMPORT_CODES = {
    sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR, sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB,
    sqlite3.SQLITE_READONLY, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED,
    sqlite3.SQLITE_NOMEM, sqlite3.SQLITE_PROTOCOL,
}



def _add_finish(finishes, record):
    ident, finish = record
    if ident in finishes and finishes[ident] != finish:
        finishes[ident] = None  # Permanent veto for this operation.
        raise ValueError('Conflicting PokerCraft tournament summaries')
    finishes[ident] = finish


def read_tournament_finishes(paths, money=None):
    finishes = {}
    for path in paths:
        for _, text in texts(path):
            evidence = tournament_finish(text)
            if evidence:
                if money is not None: financial.collect(money,evidence[0],text)
                _add_finish(finishes, evidence)
    if not finishes:
        raise ValueError('No supported PokerCraft tournament summaries found')
    return finishes

def saved_tournament_finish(c, tournament):
    row=c.execute('SELECT evidence FROM pokercraft_finishes WHERE tournament=?',(tournament,)).fetchone()
    if row is None:
        return {}
    if row[0] is None:
        return {tournament:None}
    buyin,started,players,place=json.loads(row[0])
    return {tournament:TournamentFinish(Decimal(buyin),started,players,place)}


def retain_finishes(c, finishes, *, explicit=False):
    clashes=0
    for ident, value in finishes.items():
        saved=saved_tournament_finish(c,ident)
        if not explicit and saved and saved[ident]!=value:
            value=None
            clashes+=1
        encoded=json.dumps([limit_key(value.buyin),value.started,value.players,value.place]) if value is not None else None
        c.execute('INSERT INTO pokercraft_finishes VALUES(?,?) ON CONFLICT(tournament) DO UPDATE SET evidence=excluded.evidence WHERE evidence IS NOT excluded.evidence',
                  (ident,encoded))
    return clashes


def _neighbor(c,h,direction):
    order,op=('DESC','<') if direction=='previous' else ('ASC','>')
    return c.execute("SELECT h.stage,h.raw,h.buyin,h.played,h.net,h.level,p.stack,h.bb FROM hands h "
                     "JOIN players p ON p.hand_id=h.id AND p.name='Hero' "
                     f"WHERE h.tournament=? AND h.played{op}? ORDER BY h.played {order},h.id {order} LIMIT 2",
                     (h.tournament,h.date)).fetchall()


def classify_short_chain(c,h,finishes):
    """Short transition tables need chronological, stack and official finish evidence."""
    if h.table_size not in (2,3,4) or not finishes or not (evidence:=finishes.get(h.tournament)):
        return None
    if evidence.players!=18 or evidence.buyin!=Decimal(h.buyin):
        return None
    if c.execute("SELECT 1 FROM partial_tournaments WHERE tournament=?",(h.tournament,)).fetchone():
        return None
    rows=c.execute("""SELECT h.id,h.stage,h.table_size,h.buyin,h.played,h.net,h.level,h.raw,p.stack,h.bb,
                      (SELECT count(*) FROM players WHERE hand_id=h.id) AS seats
                      FROM hands h JOIN players p ON p.hand_id=h.id AND p.name='Hero'
                      WHERE h.tournament=? ORDER BY h.played,h.id""",(h.tournament,)).fetchall()
    i=next((i for i,r in enumerate(rows) if r['id']==h.id),None)
    if i is None: return None
    lo=hi=i
    while lo and rows[lo-1]['table_size'] in (2,3,4): lo-=1
    while hi+1<len(rows) and rows[hi+1]['table_size'] in (2,3,4): hi+=1
    if not lo or any(r['stage']=='final' for r in rows[:lo]): return None
    prev=rows[lo-1]; following=rows[hi+1] if hi+1<len(rows) else None
    if prev['stage']!='rush' or prev['table_size']!=5 or evidence.started>prev['played']: return None
    # A stable display tiebreak (hand ID as TEXT) is not chronological evidence.
    # Interior ties are caught by the strict chain below; these two neighbours
    # lie just OUTSIDE it, tying either candidate witness.
    if lo>=2 and rows[lo-2]['played']==prev['played']:
        return None
    if following and hi+2<len(rows) and rows[hi+2]['played']==following['played']:
        return None
    chain=rows[lo-1:hi+2]
    def label(r):
        m=TABLE.fullmatch(r['raw'].splitlines()[1])
        return m[1] if m else None
    if any(r['buyin']!=h.buyin for r in chain): return None
    if any(a['played']>=b['played'] or a['level']>b['level'] or a['bb']>b['bb']
           or a['stack']+a['net']!=b['stack'] for a,b in zip(chain,chain[1:])): return None
    group=rows[lo:hi+1]
    if any(not 2<=r['seats']<=r['table_size'] or r['stage'] not in ('unknown','rush')
           or label(r)!=h.table_label for r in group): return None
    if label(prev)==h.table_label: return None
    # Guard explicit in-hand finish evidence as well, including other run members.
    if any((p:=parse(r['raw']).finish_place) is not None and p!=evidence.place for r in group): return None
    if following is None:
        if rows[hi]['stack']+rows[hi]['net']==0 and 10<=evidence.place<=18:
            return 'rush_verified_by_tournament_summary'
    elif (following['stage']=='final' and following['table_size']==9
          and following['seats']>max(r['seats'] for r in group)
          and label(following)!=h.table_label
          and 1<=evidence.place<=min(r['seats'] for r in rows if r['stage']=='final')):
        return 'rush_short_chain_before_final'
    return None


def classify_boundary(c,h,finishes=None):
    """Infer only well-supported Rush continuity; absence of Final alone never proves it."""
    if h.stage!='unknown': return None
    # Final cannot precede a later Rush in this single-entry tournament.
    # Keep contradictory explicit headers intact; do not extend them by inference.
    if c.execute("SELECT 1 FROM hands WHERE tournament=? AND table_size=9 AND played<=? LIMIT 1",
                 (h.tournament,h.date)).fetchone():
        return None
    if chain:=classify_short_chain(c,h,finishes): return chain
    if h.table_size!=2 or len(h.players)!=2: return None
    if c.execute("SELECT 1 FROM partial_tournaments WHERE tournament=?",(h.tournament,)).fetchone():
        return None
    if c.execute("SELECT 1 FROM hands WHERE tournament=? AND played=? AND id!=? LIMIT 1",
                 (h.tournament,h.date,h.id)).fetchone():
        return None
    def certain(rows, same_table=True):
        if not rows or rows[0]['stage']!='rush' or rows[0]['buyin']!=h.buyin:
            return False
        if len(rows)>1 and rows[0]['played']==rows[1]['played']:
            return False
        header=rows[0]['raw'].splitlines()[1:2]
        table=TABLE.fullmatch(header[0]) if header else None
        return bool(table and int(table[2])==5 and (not same_table or table[1]==h.table_label))
    previous=_neighbor(c,h,'previous')
    if (not certain(previous, same_table=False) or previous[0]['level']>h.level or previous[0]['bb']>h.bb or
            previous[0]['stack']+previous[0]['net']!=h.hero.stack):
        return None
    next_=_neighbor(c,h,'next')
    after=h.hero.stack+h.hero.won-h.hero.paid
    evidence_present = finishes is not None and h.tournament in finishes
    evidence = finishes.get(h.tournament) if evidence_present else None
    if evidence_present:
        try:
            buyin = Decimal(h.buyin.replace(',', '.'))
        except InvalidOperation:
            return None
        if (evidence is None or evidence.buyin != buyin or evidence.started > previous[0]['played']
                or (h.finish_place is not None and evidence.place != h.finish_place)):
            return None
    if (certain(previous) and certain(next_) and next_[0]['level']>=h.level and next_[0]['bb']>=h.bb
            and after>0 and next_[0]['stack']==after and h.finish_place is None):
        return 'rush_between_confirmed_hands'
    if after==0 and not next_ and not c.execute(
            "SELECT 1 FROM hands WHERE tournament=? AND stage='final' LIMIT 1",(h.tournament,)).fetchone():
        if evidence is not None and evidence.players==18 and 10<=evidence.place<=18:
            # External official placing plus exact chip continuity allows a table move.
            return 'rush_verified_by_tournament_summary'
        if not evidence_present and certain(previous) and h.finish_place is not None and 10<=h.finish_place<=18:
            return 'rush_continuity_and_pre_final_finish'
    return None


def _revoke_stale_stage(c, *, touched=False, finishes=None):
    """Withdraw only inferred stages whose source evidence no longer proves Rush.

    Keep original history, bets, player facts and net. A 5/9-max header is
    direct evidence, never inferred. Stored stage of another ambiguous hand
    cannot prove this one. Mutation and derived facts belong to one write txn.
    """
    scope = "JOIN temp.ux_finishes f ON f.tournament=h.tournament" if touched else ""
    candidates=c.execute(f"""SELECT h.id,h.tournament FROM hands h {scope}
        WHERE h.stage='rush' AND h.table_size IN (2,3,4)""").fetchall()
    revoked=0
    for ident,tournament in candidates:
        evidence=(finishes if finishes is not None and tournament in finishes
                  else saved_tournament_finish(c,tournament))
        raw,net=c.execute("SELECT raw,net FROM hands WHERE id=?",(ident,)).fetchone()
        h=parse(raw)
        if h.id!=ident or h.stage!='unknown' or h.hero.won-h.hero.paid!=net:
            raise ValueError('Stored hand failed stage-evidence invariant')
        if classify_boundary(c,h,evidence):
            continue
        c.execute("UPDATE hands SET stage='unknown',ev=NULL,ev_status='not analyzed' WHERE id=?",(ident,))
        c.execute("DELETE FROM ev_diagnostics WHERE hand_id=?",(ident,))
        c.execute("DELETE FROM stats WHERE hand_id=?",(ident,))
        revoked+=1
    return revoked


def reclassify_unknown(c, progress=lambda event:None, *, new_only=False, finishes=None, prior=None, withdrawn=None):
    """Call on an explicit detached copy, or only on this import's touched tournaments."""
    with c:
        c.execute('BEGIN IMMEDIATE')
        revoked=_revoke_stale_stage(c,touched=new_only,finishes=finishes)
        promoted=_reclassify_unknown(c,progress,new_only=new_only,finishes=finishes,prior=prior)
        if withdrawn is not None and revoked:
            withdrawn['stage_evidence_withdrawn']+=revoked
        return promoted


def _reclassify_unknown(c, progress=lambda event:None, *, new_only=False, finishes=None, prior=None):
    counts=Counter()
    if new_only:
        rows=c.execute("SELECT h.id,h.raw,h.net,EXISTS(SELECT 1 FROM temp.ux_unknown p WHERE p.id=h.id) AS new "
                       "FROM temp.ux_finishes f JOIN hands h ON h.tournament=f.tournament WHERE h.stage='unknown'").fetchall()
    else:
        rows=_saved_hands(c,"('unknown')")
    for row in rows:
        h=parse(row['raw'])
        reason=classify_boundary(c,h,finishes if finishes is not None else saved_tournament_finish(c,h.tournament))
        if not reason: continue
        if h.id!=row['id'] or h.hero.won-h.hero.paid!=row['net']:
            raise ValueError('Stored hand failed classification invariant')
        h.stage_evidence='rush'
        notes=[]
        value,status=adjusted(h,notes)
        c.execute("UPDATE hands SET stage='rush',ev=?,ev_status=? WHERE id=?",(value,status,h.id))
        save_ev_diagnostics(c,h.id,notes)
        c.execute('DELETE FROM stats WHERE hand_id=?',(h.id,))
        save_analysis(c,h)
        counts[reason]+=1
        if prior is not None and not row["new"]: prior[reason]+=1
        if sum(counts.values())%25==0: progress({'classified':sum(counts.values())})
    return dict(counts)

def migrate_stage_order(c):
    """Withdraw only stale inferred phases. Preserve raw, player facts and net."""
    marker = 'SELECT 1 FROM audit2_stage_order_state'
    if c.execute(marker).fetchone():
        return
    with c:
        c.execute('BEGIN IMMEDIATE')
        if not c.execute(marker).fetchone():
            _revoke_stale_stage(c)
            # Some v4-v6 full reanalyses previously materialized Rush-like facts
            # even on still-unknown hands. Preserve all original input.
            c.execute("DELETE FROM stats WHERE hand_id IN (SELECT id FROM hands WHERE stage='unknown')")
            c.execute('INSERT INTO audit2_stage_order_state VALUES(1)')


def migrate_audit2_ev(c):
    """Repair the narrowly identified mixed-pot ambiguity after phase repair."""
    marker = "SELECT 1 FROM audit2_ev_state"
    if c.execute(marker).fetchone():
        return
    from ev import repair_dead_cap_awards
    with c:
        c.execute("BEGIN IMMEDIATE")
        if not c.execute(marker).fetchone():
            repair_dead_cap_awards(c)
            c.execute("INSERT INTO audit2_ev_state VALUES(1)")


def _finish_commercial_repair(c):
    # All three repairs share the writer transaction. The completion marker
    # must not survive failure of any component.
    from audit_cbet_repair import repair as repair_cbet
    from ev import repair_river_coverage
    repair_cbet(c)
    repair_river_coverage(c)
    c.execute('INSERT OR IGNORE INTO audit_stage_evidence_state VALUES(1)')


def migrate_audit3_blind_roles(c):
    """Repair source-supported ante-only blind assignments, not dead buttons."""
    marker='SELECT 1 FROM audit3_blind_roles_state'
    if c.execute(marker).fetchone(): return
    with c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute(marker).fetchone(): return
        # Missing BB could not be stored by earlier parsers. Missing SB could
        # be accepted in Final, with explicit ante-only SB promoted to CO.
        rows=c.execute("""SELECT id,raw,net FROM hands WHERE stage='final'
          AND instr(raw,'posts small blind ')=0 AND instr(raw,' (small blind)')>0""").fetchall()
        for ident,raw,net in rows:
            try: h=parse(raw)
            except (ValueError,KeyError):
                # Ambiguous legacy data is not a verified correction; retain
                # its original source and existing ledger, never fabricate.
                continue
            if h.id!=ident or h.stage!='final' or h.hero.won-h.hero.paid!=net:
                raise ValueError('Stored hand failed blind-role invariant: '+ident)
            prior={r['name']:tuple(r)[1:] for r in c.execute('SELECT name,seat,position,stack,paid,won,folded FROM players WHERE hand_id=?',(ident,))}
            if set(prior)!=set(h.players) or any((p.seat,p.stack,p.paid,p.won,int(p.folded))!=(prior[n][0],*prior[n][2:]) for n,p in h.players.items()):
                raise ValueError('Stored roster failed blind-role invariant: '+ident)
            if all(p.position==prior[n][1] for n,p in h.players.items()): continue
            c.executemany('UPDATE players SET position=? WHERE hand_id=? AND name=?',[(p.position,h.id,n) for n,p in h.players.items()])
            c.execute('DELETE FROM stats WHERE hand_id=?',(h.id,))
            save_analysis(c,h)
        c.execute('INSERT INTO audit3_blind_roles_state VALUES(1)')


def migrate_real_integrity(c,progress=lambda n:None):
    """One gateway shared by store.connect, desktop.prepare and import_paths."""
    _migrate_source_integrity(c,progress)
    migrate_stage_order(c)
    migrate_audit2_ev(c)
    migrate_audit3_blind_roles(c)
    migrate_evidence(c)


def migrate_evidence(c):
    """Recheck only existing constraints and inferred stages, once per archive."""
    marker = 'SELECT 1 FROM audit4_evidence_state'
    if c.execute(marker).fetchone():
        return
    with c:
        c.execute('BEGIN IMMEDIATE')
        if not c.execute(marker).fetchone():
            financial.replay_constraints(c)
            _revoke_stale_stage(c)
            c.execute('INSERT INTO audit4_evidence_state VALUES(1)')


def _migrate_source_integrity(c,progress):
    """Repair only source-supported gaps. The additive schema snapshot precedes this transaction."""
    financial.restore_cash_guards(c)
    if c.execute('SELECT 1 FROM audit_real_state').fetchone():
        if not c.execute('SELECT 1 FROM audit_stage_evidence_state').fetchone():
            with c:
                c.execute('BEGIN IMMEDIATE')
                if not c.execute('SELECT 1 FROM audit_stage_evidence_state').fetchone():
                    _revoke_stale_stage(c)
                    _finish_commercial_repair(c)
        return
    with c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM audit_real_state').fetchone(): return
        for raw,reason in c.execute("SELECT raw,reason FROM summary_diagnostics WHERE reason LIKE '%Missing or inconsistent buy-in components%'").fetchall():
            try: evidence=tournament_finish(raw)
            except ValueError: continue
            if evidence is None: continue
            ident,finish=evidence
            if saved_tournament_finish(c,ident).get(ident)!=finish: continue
            row=c.execute('SELECT cost,payout,conflict FROM tournament_finance WHERE tournament=?',(ident,)).fetchone()
            if row is None or row['cost'] is not None or row['conflict']: continue
            recovered={}
            financial.collect(recovered,ident,raw)
            cost,payout,conflict=recovered[ident][:3]
            if cost is not None and payout is not None and payout==row['payout'] and not conflict:
                financial.retain(c,recovered)
        _revoke_stale_stage(c)
        _reclassify_unknown(c,progress)
        _finish_commercial_repair(c)
        c.execute('INSERT INTO audit_real_state VALUES(1)')


def import_paths(c,paths,progress=lambda n:None,*,detailed=False,batch_size=1,workers=1,cancelled=lambda:False):
    from import_pipeline import parser_pool
    with parser_pool(workers) as pool:
        return _import_paths(c,paths,progress,detailed=detailed,batch_size=batch_size,pool=pool,cancelled=cancelled)


def _import_paths(c,paths,progress,*,detailed,batch_size,pool,cancelled):
    from import_pipeline import Batch, ordered
    rebuild_analysis(c,progress)
    migrate_audit24(c)
    migrate_real_integrity(c,progress)
    counts=Counter(); errors=[]; reason=Counter(); found_count=hand_errors=source_errors=0
    touched=set(); finishes={}; money={}; summary_count=0; prior=Counter(); summary_diagnostics={}
    c.execute('CREATE TEMP TABLE IF NOT EXISTS ux_unknown(id TEXT PRIMARY KEY) WITHOUT ROWID')
    c.execute('DELETE FROM temp.ux_unknown')
    c.execute('CREATE TEMP TABLE IF NOT EXISTS ux_finishes(tournament TEXT PRIMARY KEY) WITHOUT ROWID')
    c.execute('DELETE FROM temp.ux_finishes')
    c.commit()
    batch=Batch(c,batch_size,counts,reason)
    from time import monotonic
    started=monotonic(); last=0
    def publish(stage="hands",force=False):
        nonlocal last
        if batch_size==1:
            if stage=="hands" and found_count%100==0:progress(dict(counts))
            return
        now=monotonic()
        if force or now-last>=.25:
            last=now
            progress(dict(import_phase=stage,processed=found_count,imported=sum(counts[k] for k in ('rush','final','unknown')),
                          duplicates=counts['duplicates'],errors=counts['errors'],elapsed=now-started))

    def fail(msg,category=None):
        nonlocal hand_errors,source_errors
        counts['errors']+=1
        if category:
            hand_errors+=1
            reason[category]+=1
        else:
            source_errors+=1
        if len(errors)<500: errors.append(msg)

    def done():
        result=(dict(counts),errors)
        if not detailed: return result
        added=sum(counts[k] for k in ('rush','final','unknown'))
        audit=dict(found=found_count,imported=added,duplicates=counts['duplicates'],
                   rush=counts['rush'],final=counts['final'],unknown=counts['unknown'],
                   hand_errors=hand_errors,source_errors=source_errors,stopped=bool(counts['stopped']),
                   reasons=dict(reason))
        if summary_count: audit['tournament_summaries']=summary_count
        if prior: audit['reclassified_existing']=sum(prior.values())
        return (*result,audit)

    publish("reading",True)
    for path in paths:
        if cancelled(): counts['stopped']=1; break
        try:
            for source,txt in texts(path,lambda name,error:fail(f'{name}: {error}')):
                if cancelled(): counts['stopped']=1; break
                marker = HAND_START.search(txt)
                summary_text=txt[:marker.start()] if marker and txt.lstrip().startswith("Tournament #") else txt
                try:
                    evidence = tournament_finish(summary_text)
                    if evidence:
                        summary_count+=1
                        issue=financial.collect(money,evidence[0],summary_text)
                        if issue: summary_diagnostics[hashlib.sha256(summary_text.encode()).hexdigest()]=(summary_text,issue)
                        _add_finish(finishes,evidence)
                        if marker is None: continue
                except ValueError as e:
                    reason['conflicting_tournament_summary' if str(e).startswith('Conflicting') else 'invalid_tournament_summary']+=1
                    summary_diagnostics[hashlib.sha256(summary_text.encode()).hexdigest()]=(summary_text,str(e))
                    fail(f'{source}: {e}')
                    if marker is None: continue
                found=False
                for raw,ident,digest,prepared in ordered(c,hands(txt,include_other=True),pool):
                    if cancelled(): counts['stopped']=1; break
                    found=True; found_count+=1
                    if raw[:14].lower()!='poker hand #br':
                        fail(f'{source}: no compatible PokerCraft BR hand: {raw.splitlines()[0]}','unsupported_header')
                        continue
                    try:
                        row=c.execute('SELECT digest FROM hands WHERE id=?',(ident,)).fetchone()
                        if row:
                            if row[0]!=digest:
                                # Windows and Unix presentations of the same PokerCraft
                                # history are the same hand. Keep the original raw + digest;
                                # do not normalize nicknames, amounts, actions or any spaces.
                                stored=c.execute('SELECT raw FROM hands WHERE id=?',(ident,)).fetchone()[0]
                                if stored.replace('\r\n','\n')!=raw.replace('\r\n','\n'):
                                    raise ValueError('conflicting duplicate')
                            batch.duplicate()
                            publish()
                            continue
                        h,values,error=prepared
                        if error is not None: raise ValueError(error)
                        actual=h.hero.won-h.hero.paid
                        ev,status,notes=values
                        with batch.hand(h.stage):
                            c.execute('INSERT INTO hands VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(h.id,h.tournament,h.stage,h.table_size,h.date,h.buyin,h.level,h.bb,h.raw,digest,json.dumps(h.board),json.dumps(h.actions),actual,ev,status))
                            if notes: save_ev_diagnostics(c,h.id,notes)
                            top=sorted((p.stack for p in h.players.values()),reverse=True)[:2]
                            largest,runner=(top+[0,0])[:2]
                            c.executemany('INSERT INTO players VALUES(?,?,?,?,?,?,?,?,?,?)',
                                ((h.id,n,p.seat,p.position,p.stack,min(p.stack,runner if p.stack==largest else largest)/h.bb,
                                  p.paid,p.won,json.dumps(p.cards),int(p.folded)) for n,p in h.players.items()))
                            if h.stage in ('rush','final'): save_analysis(c,h)
                            else: c.execute('INSERT INTO temp.ux_unknown VALUES(?)',(h.id,))
                        touched.add(h.tournament)
                        publish(force=batch_size>1 and not batch.pending and found_count==batch_size)
                    except (ValueError,OverflowError,KeyError,IndexError,sqlite3.Error) as e:
                        if isinstance(e,sqlite3.Error) and (getattr(e,'sqlite_errorcode',0)&0xff) in _FATAL_IMPORT_CODES:
                            discarded=batch.abort()
                            if discarded: reason['discarded_batch']+=discarded
                            counts['stopped']=1
                            fail(f'Import stopped; committed hands kept: {source}: {e}','sqlite_stop')
                            return done()
                        msg=str(e)
                        category=('conflicting_duplicate' if msg=='conflicting duplicate' else
                                  'unsupported_header' if 'header/table' in msg else
                                  'incomplete_hand' if 'incomplete hand' in msg else
                                  'invalid_hand')
                        fail(f'{source}: {raw.splitlines()[0]}: {e}',category)
                batch.commit()
                if not found and not cancelled(): fail(f'{source}: no compatible PokerCraft BR hands')
                if cancelled(): counts['stopped']=1; break
        except sqlite3.Error as e:
            discarded=batch.abort()
            if discarded:reason['discarded_batch']+=discarded
            counts['stopped']=1
            fail(f'Import stopped; committed hands kept: {e}','sqlite_stop')
            return done()
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile) as e: fail(f'{path}: {e}')
    try:
        batch.commit()
    except sqlite3.Error as e:
        discarded=batch.abort()
        if discarded: reason['discarded_batch']+=discarded
        counts['stopped']=1
        fail(f'Import stopped; committed hands kept: {e}','sqlite_stop')
        return done()
    if summary_diagnostics:
        with c:
            c.executemany('INSERT OR IGNORE INTO summary_diagnostics VALUES(?,?,?)',
                          [(key,*value) for key,value in summary_diagnostics.items()])
    if touched or finishes:
        publish("classification",True)
        try:
            if finishes:
                with c:
                    clashes=retain_finishes(c,finishes)
                    financial.retain(c,money)
            with c:
                c.executemany('INSERT OR IGNORE INTO temp.ux_finishes VALUES(?)',[(ident,) for ident in touched|finishes.keys()])
            if finishes:
                for _ in range(clashes):
                    reason['conflicting_tournament_summary']+=1
                    fail('Conflicting PokerCraft tournament summaries across imports')
            resolved=reclassify_unknown(c,progress,new_only=True,prior=prior,withdrawn=reason)
            n=sum(resolved.values())-sum(prior.values())
            counts['rush']+=n
            counts['unknown']-=n
            if not counts['unknown']: del counts['unknown']
            if not counts['rush']: del counts['rush']
            reason['stage_unproven']-=n
            if not reason['stage_unproven']: del reason['stage_unproven']
            reason.update(resolved)
        except (sqlite3.Error,ValueError) as e:
            prior.clear()
            fail(f'Classification stopped; imported hands kept explicitly unknown: {e}')
    publish("done",True)
    return done()

def selection(position='',min_bb=None,max_bb=None,buyin='',date_from='',date_to='',level=None,bb_from=None,bb_to=None):
    where=["h.stage='rush'","p.name='Hero'"]; args=[]
    for cond,val in [('p.position=?',position),('p.effective_bb>=?',min_bb),('p.effective_bb<?',max_bb),('h.buyin=?',buyin),('h.played>=?',date_from),('h.played<?',date_to),('h.level=?',level)]:
        if val is not None and val!='': where.append(cond);args.append(limit_key(val) if cond=='h.buyin=?' else val)
    from blind_filter import posted_bounds
    for term,value in posted_bounds(bb_from,bb_to):where.append(term);args.append(value)
    return ' FROM hands h JOIN players p ON p.hand_id=h.id WHERE '+' AND '.join(where),args

def report(c,**filters):
    q,args=selection(**filters)
    row=c.execute(f"""SELECT count(*) n,coalesce(sum(h.net),0) chips,
        CASE WHEN count(h.ev)=count(*) THEN coalesce(sum(h.ev),0) END ev,
        CASE WHEN count(h.net)=count(*) AND min(coalesce(h.bb,0))>0 THEN 100*avg(1.0*h.net/h.bb) END bb100,
        CASE WHEN count(h.ev)=count(*) AND min(coalesce(h.bb,0))>0 THEN 100*avg(1.0*h.ev/h.bb) END evbb100,
        sum({coverage_sql("h.")[0]}) unresolved,
        sum({coverage_sql("h.")[1]}) missing_numeric,sum({coverage_sql("h.")[2]}) missing_status"""+q,args).fetchone()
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
        a+=r[0]; b=b+r[1] if b is not None and r[1] is not None else None
        if i%step==0 or i==total: out.append((a,b))
    return out

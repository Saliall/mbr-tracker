"""Small independent synthetic controls, not copied from the user's archive."""
from contextlib import closing
import sqlite3

import pytest

import store
import financial
from core import parse
from explorer import explore
from tests.fixtures import walk
from tests.test_decision_state import archive
from tests.test_ux_import import early, heads_up, finished_summary


def short(ident=31,size=3,label='S',stamp='00:00:30',stack=714):
    return archive({'Hero':stack,'V':100,'W':100},'Hero: folds\nV: folds',30,
                   winner='W',size=size,hero='[Ac Kd]').replace('Level 7(', 'Level1(').replace('#BR9:',f'#BR{ident}:').replace(
        'Tournament #77,','Tournament #1,').replace('Royale $2.50','Royale $1').replace(
        "Table '1'",f"Table '{label}'").replace('2026/01/01 00:00:00','2026/01/01 '+stamp)


def short_to_final():
    final=walk(33).replace('5-max','9-max').replace('Seat 3: Hero (2004','Seat 3: Hero (714').replace(
        "Table '1'","Table 'F'").replace('00:00:00','00:02:00')
    return early()+'\n'+short(size=4)+'\n'+short(32,size=3,stamp='00:01:00')+'\n'+final


def ante_refund_hand():
    # Synthetic stacks/ante/blinds. Only 3 chips each are ultimately at risk.
    return """Poker Hand #BR71: Tournament #71, Mystery Battle Royale $1 Hold'em No Limit - Level 9(50/100(20)) - 2026/01/01 01:00:00
Table 'Final' 9-max Seat #1 is the button
Seat 1: Hero (1997 in chips)
Seat 7: V (3 in chips)
V: posts the ante 3
Hero: posts the ante 20
Hero: posts small blind 50
V: posts big blind 0
*** HOLE CARDS ***
Dealt to Hero [Ac Kd]
Uncalled bet (17) returned to Hero
Hero: calls 50
V: folds
Uncalled bet (100) returned to Hero
*** SHOWDOWN ***
Hero collected 6 from pot
*** SUMMARY ***
Total pot 6 | Rake 0
"""


def fractional_summary():
    return finished_summary(buyin='0.25').replace('Tournament #1,','Tournament #25,').replace(
        '$0.5+$0.08+$0.42','$0.125+$0.02+$0.105')


def write(tmp_path,name,text):
    p=tmp_path/name;p.write_text(text,encoding='utf-8');return p


def test_exact_fractional_components():
    assert financial.parse_money(fractional_summary())==(25,0,0)
    # No rounding of a non-integral total, no conversion of invalid payout to zero.
    assert financial.parse_money(fractional_summary().replace('$0.105','$0.104'))==(None,0,0)
    assert financial.parse_money(fractional_summary().replace('total of $0.','total of $0.001.'))==(25,None,0)


def test_nominal_call_after_early_excess_ante_refund():
    from ev import adjusted
    from tests.test_hand_replay import replay
    h=parse(ante_refund_hand())
    assert h.hero.paid==3 and h.hero.won==6 and h.pot==6
    assert h.hero.stats=={} and not h.decisions
    assert adjusted(h)==(3.,'actual')
    frames=replay(ante_refund_hand())['frames']
    refunds=[f for f in frames if f['event']['kind']=='return']
    assert refunds[0]['players']['Hero']['bet']==50
    assert refunds[1]['players']['Hero']['bet']==0
    assert frames[-1]['players']['Hero']['stack']==2000
    assert all(f['pot']+sum(p['stack'] for p in f['players'].values())==2000 for f in frames)
    # An arbitrary small call is still invalid even where final settlement balances.
    with pytest.raises(ValueError,match='invalid call'):
        parse(ante_refund_hand().replace('calls 50','calls 51').replace('bet (100)','bet (101)'))


def test_chain_before_confirmed_final(tmp_path):
    p=write(tmp_path,'hands.txt',short_to_final())
    s=write(tmp_path,'summary.txt',finished_summary(place=5))
    with closing(store.connect(':memory:')) as c:
        assert store.import_paths(c,[p,s])==({'rush':3,'final':1},[])
        assert c.execute("SELECT COUNT(*) FROM hands WHERE stage='unknown'").fetchone()[0]==0
        assert c.execute("SELECT COUNT(*) FROM hands WHERE table_size IN (3,4) AND ev IS NOT NULL").fetchone()[0]==2
        assert explore(c,{'transitions':True})['metrics']['observed_finals']==1


def test_chain_terminal_bust_and_missing_evidence(tmp_path):
    p=write(tmp_path,'hands.txt',early()+'\n'+short()+'\n'+heads_up().replace("Table '1'","Table 'S'"))
    s=write(tmp_path,'summary.txt',finished_summary())
    with closing(store.connect(':memory:')) as c:
        assert store.import_paths(c,[p])[0]=={'rush':1,'unknown':2}
        # Enrich original archive, no repeat import of earlier hands required.
        counts,errors,audit=store.import_paths(c,[s],detailed=True)
        assert not errors and audit['reclassified_existing']==2
        assert c.execute("SELECT COUNT(*) FROM hands WHERE stage='rush'").fetchone()[0]==3
        assert explore(c,{'transitions':True})['metrics']['terminal']==1


@pytest.mark.parametrize('bad_summary, gap', [(True,False),(False,True)])
def test_conflicting_or_gapped_short_chain_stays_unknown(tmp_path,bad_summary,gap):
    raw=short_to_final().replace('Seat 3: Hero (714','Seat 3: Hero (715') if gap else short_to_final()
    p=write(tmp_path,'hands.txt',raw)
    s=write(tmp_path,'summary.txt',finished_summary(place=10 if bad_summary else 5))
    with closing(store.connect(':memory:')) as c:
        assert not store.import_paths(c,[p,s])[1]
        assert c.execute("SELECT COUNT(*) FROM hands WHERE stage='unknown'").fetchone()[0]==2


def test_existing_archive_migration_without_recomputing_other_equity(tmp_path,monkeypatch):
    p=write(tmp_path,'hands.txt',short_to_final())
    s=write(tmp_path,'summary.txt',finished_summary(place=5));f=write(tmp_path,'fractional.txt',fractional_summary())
    db=tmp_path/'legacy.sqlite'
    with closing(store.connect(db)) as c:
        assert not store.import_paths(c,[p,s,f])[1]
        before=[tuple(r) for r in c.execute('SELECT id,raw,digest,net FROM hands ORDER BY id')]
        with c:
            c.execute("UPDATE hands SET stage='unknown',ev=NULL,ev_status='not analyzed' WHERE table_size IN (3,4)")
            c.execute("DELETE FROM stats WHERE hand_id IN (SELECT id FROM hands WHERE stage='unknown')")
            c.execute("UPDATE tournament_finance SET cost=NULL WHERE tournament='25'")
            c.execute("INSERT OR REPLACE INTO summary_diagnostics VALUES('synthetic',?,'Missing or inconsistent buy-in components')",(fractional_summary(),))
            c.execute('DROP TABLE IF EXISTS audit_real_state')
    old=store.adjusted;called=[]
    def record(h,notes=None):
        called.append(h.id);return old(h,notes)
    monkeypatch.setattr(store,'adjusted',record)
    with closing(store.connect(db)) as c:
        assert [tuple(r) for r in c.execute('SELECT id,raw,digest,net FROM hands ORDER BY id')]==before
        assert set(called)=={'BR31','BR32'} and len(called)==2
        assert financial.report(c,{})['total']['cost']==125
        assert c.execute("SELECT count(*) FROM hands WHERE stage='unknown'").fetchone()[0]==0
        assert c.execute("PRAGMA integrity_check").fetchone()[0]=='ok'
    with closing(store.connect(db)) as c:
        assert len(called)==2
        assert c.execute("SELECT count(*) FROM audit_real_state").fetchone()[0]==1
    copies=list(tmp_path.glob('legacy.sqlite.pre-alpha24.2-schema-v7-*.sqlite3'))
    assert len(copies)==1
    with closing(sqlite3.connect(copies[0])) as c:
        assert c.execute("SELECT count(*) FROM hands WHERE stage='unknown'").fetchone()[0]==2
        assert c.execute("SELECT cost FROM tournament_finance WHERE tournament='25'").fetchone()[0] is None


def test_late_final_import_resolves_only_touched_tournament(tmp_path):
    raw=short_to_final()
    before=raw.rsplit('Poker Hand #BR33:',1)[0]
    later='Poker Hand #BR33:'+raw.rsplit('Poker Hand #BR33:',1)[1]
    p=write(tmp_path,'before.txt',before)
    f=write(tmp_path,'later.txt',later)
    s=write(tmp_path,'summary.txt',finished_summary(place=5))
    with closing(store.connect(':memory:')) as c:
        assert store.import_paths(c,[p,s])[0]=={'rush':1,'unknown':2}
        counts,errors,audit=store.import_paths(c,[f],detailed=True)
        assert not errors and counts=={'final':1} and audit['reclassified_existing']==2
        assert c.execute("SELECT COUNT(*) FROM hands WHERE stage='rush'").fetchone()[0]==3

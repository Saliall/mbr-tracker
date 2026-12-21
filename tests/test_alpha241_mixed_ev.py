"""Synthetic independent counted-outcome controls for mixed integer awards."""
from contextlib import closing
from fractions import Fraction

import pytest

from core import parse
from ev import adjusted
from explorer import explore
import store
from tests.test_decision_state import archive
from tests.test_alpha24_audit import odd_history


def ambiguous_history():
    # 205 main chips (51 x 4 + folded ante), 147 + 2 river side chips.
    # Hero and C tie every layer. Of 40 possible rivers, 2 K and 2 Q
    # beat both aces; the other 36 split the main pool between Hero/C.
    # Actual award 177, paid 101, observed fractional main 102.5.
    return archive({'Hero':101,'B':51,'C':101,'D':100,'E':100}, """D: calls 20
E: folds
Hero: calls 20
B: calls 10
C: checks
*** FLOP *** [2c 3d 4h]
B: checks
C: checks
D: checks
Hero: checks
*** TURN *** [2c 3d 4h] [7s]
B: bets 30 and is all-in
C: calls 30
D: calls 30
Hero: calls 30
*** RIVER *** [2c 3d 4h 7s] [9c]
C: bets 50 and is all-in
D: calls 49 and is all-in
Hero: calls 50 and is all-in
*** SHOWDOWN ***
B: shows [Ks Kd]
C: shows [Ah Ac]
D: shows [Qs Qd]""",354,ante=1).replace(
        'Hero collected 354 from pot','Hero collected 177 from pot\nC collected 177 from pot')


EXPECTED = float(Fraction(205*36,80)+Fraction(149,2)-101)


def test_ambiguous_mixed_keeps_fractional_delta():
    h=parse(ambiguous_history())
    assert h.hero.won-h.hero.paid == 76
    assert EXPECTED == 65.75
    value,status=adjusted(h)
    assert value == pytest.approx(EXPECTED)
    assert status == 'adjusted'


def test_ambiguous_mixed_with_genuinely_unresolved_side():
    h=parse(ambiguous_history())
    # Remove the river snapshots: side locks are now absent, but main lock
    # and final recorded board/award remain available.
    h.snapshots=[(board, state) for board,state in h.snapshots if len(board)<5]
    assert adjusted(h)==pytest.approx((EXPECTED,'partial'))


@pytest.mark.parametrize('previous', ['23.1', '24'])
def test_migration_preserves_ev_and_diagnostics(tmp_path,previous):
    p=tmp_path/'hands.txt'
    p.write_text(ambiguous_history()+'\n'+odd_history(77).replace('#BR9:', '#BR10:'))
    path=tmp_path/'archive.sqlite'
    with closing(store.connect(path)) as c:
        assert not store.import_paths(c,[p])[1]
        with c:
            if previous=='23.1':
                c.execute('DELETE FROM audit24_state')
                c.execute("UPDATE hands SET ev=?,ev_status='adjusted' WHERE id='BR9'",(EXPECTED,))
                c.execute("UPDATE hands SET ev=72.35714285714286 WHERE id='BR10'")
            else:
                c.execute("UPDATE hands SET ev=net,ev_status='unresolved' WHERE id='BR9'")
            # Simulate the predecessor schema, not a version tag alone.
            c.execute('DROP TABLE IF EXISTS audit241_state')
            c.execute('DROP TABLE IF EXISTS ev_diagnostics')
        before=c.execute('SELECT id,raw,digest,net FROM hands ORDER BY id').fetchall()
    for _ in range(2):
        with closing(store.connect(path)) as c:
            rows=c.execute('SELECT ev,ev_status FROM hands ORDER BY id DESC').fetchall()
            assert tuple(rows[0]) == (pytest.approx(EXPECTED),'adjusted')
            assert tuple(rows[1]) == (pytest.approx(71.85714285714286),'adjusted')
            assert c.execute('SELECT hand_id,reason FROM ev_diagnostics').fetchall()[0][:]==('BR9','ambiguous_odd_chip')
            assert c.execute('SELECT count(*) FROM ev_diagnostics').fetchone()[0]==1
            assert c.execute('SELECT id,raw,digest,net FROM hands ORDER BY id').fetchall()==before
            assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            r=explore(c,{'stage':'final','breakdown':True})
            assert r['summary']['ev']==pytest.approx(EXPECTED+71.85714285714286)
            assert r['summary']['evbb100']==pytest.approx((EXPECTED+71.85714285714286)/20*50)
            assert r['summary']['unresolved']==0
            assert r['graph'][-1][2] is not None


def test_import_diagnostics_separate_from_numeric_coverage(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(ambiguous_history())
    with closing(store.connect(':memory:')) as c:
        assert not store.import_paths(c,[p],workers=2)[1]
        assert store.ev_diagnostic_counts(c)=={'ambiguous_odd_chip':1}
        assert store.import_paths(c,[p])[0]['duplicates']==1
        assert store.ev_diagnostic_counts(c)=={'ambiguous_odd_chip':1}
        r=explore(c,{'stage':'final','breakdown':True,'chips':True})
        assert r['summary']['ev']==pytest.approx(EXPECTED)
        assert r['summary']['unresolved']==r['summary']['missing_status']==r['summary']['missing_numeric']==0
        assert r['graph'][-1][1:3]==pytest.approx([76,EXPECTED])


def test_recovery_is_selective_and_atomic(tmp_path,monkeypatch):
    import ev
    p=tmp_path/'hands.txt'
    unknown=ambiguous_history().replace('#BR9:','#BR11:').replace('D: shows [Qs Qd]\n','')
    p.write_text(ambiguous_history()+'\n'+unknown)
    path=tmp_path/'archive.sqlite'
    with closing(store.connect(path)) as c:
        assert not store.import_paths(c,[p])[1]
        with c:
            c.execute("UPDATE hands SET ev=net,ev_status='unresolved'")
            c.execute("DELETE FROM ev_diagnostics")
            c.execute("DELETE FROM audit241_state")
        before=c.execute('SELECT id,ev,ev_status FROM hands ORDER BY id').fetchall()
        original=ev.adjusted
        calls=[]
        def record(h,diagnostics=None):
            calls.append(h.id)
            return original(h,diagnostics)
        monkeypatch.setattr(ev,'adjusted',record)
        c.execute("CREATE TRIGGER stop_repair BEFORE UPDATE OF ev ON hands BEGIN SELECT RAISE(ABORT,'simulated failure'); END")
        with pytest.raises(Exception,match='simulated failure'):
            store.migrate_audit24(c)
        assert not c.execute('SELECT 1 FROM audit241_state').fetchone()
        assert c.execute('SELECT id,ev,ev_status FROM hands ORDER BY id').fetchall()==before
        assert store.ev_diagnostic_counts(c)=={}
        c.execute('DROP TRIGGER stop_repair')
        calls.clear()
        store.migrate_audit24(c)
        assert calls==['BR9']
        store.migrate_audit24(c)
        assert calls==['BR9']
        assert tuple(c.execute("SELECT ev,ev_status FROM hands WHERE id='BR11'").fetchone())==(76.0,'unresolved')
        assert store.ev_diagnostic_counts(c)=={'ambiguous_odd_chip':1}


def test_large_difference_is_not_discarded():
    h=parse(ambiguous_history())
    # Scale by an odd integer to preserve the fractional odd-chip ambiguity;
    # snapshots carry contributions, not stack sizes.
    factor=101
    for p in h.players.values():
        p.paid*=factor
        p.won*=factor
    h.snapshots=[(board,{name:(paid*factor,fold,allin) for name,(paid,fold,allin) in state.items()})
                 for board,state in h.snapshots]
    diagnostics=[]
    value,status=adjusted(h,diagnostics)
    assert value==pytest.approx(EXPECTED*factor)
    assert status=='adjusted'
    assert diagnostics==['ambiguous_odd_chip']
    assert h.hero.won-h.hero.paid-value==pytest.approx(1035.25)


def test_diagnostics_follow_copied_hands_and_local_export(tmp_path,monkeypatch):
    import json
    from desktop import run, export_diagnostics
    from diagnostics import Diagnostics
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path))
    p=tmp_path/'hands.txt'
    p.write_text(ambiguous_history())
    assert not run('import',[p])[1]
    key=run('database',{'action':'create','name':'Study'})
    assert run('database',{'action':'copy','key':key,'ids':['BR9'],'whole':False})['copied']==1
    run('database',{'action':'switch','key':key})
    logs=Diagnostics(tmp_path/'logs','0.3.0-alpha.24.1','test')
    try:
        out=tmp_path/'export.json'
        assert export_diagnostics(out,logs)
        data=json.loads(out.read_text())
        assert data['equity_award_diagnostics']=={'available':True,'ambiguous_odd_chip':1}
        assert 'BR9' not in out.read_text() and 'As' not in out.read_text()
    finally:
        logs.close()


def test_patch_selected_by_existing_alpha_updater():
    from ui_updates import select_release
    from tests.test_ui_updates import release
    assert select_release([release('0.3.0-alpha.24.1')],'0.3.0-alpha.24').version=='0.3.0-alpha.24.1'
    assert select_release([release('0.3.0-alpha.25')],'0.3.0-alpha.24.1').version=='0.3.0-alpha.25'

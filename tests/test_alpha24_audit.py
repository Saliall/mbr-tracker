from types import SimpleNamespace
from contextlib import closing
import pytest
import store
from ev import adjusted
from explorer import explore
from tests.fixtures import walk

@pytest.mark.parametrize("award", [76,77])
def test_mixed_odd_chip(award):
    board=('2c','3d','4h','7s','9c')
    players={
        'Hero':SimpleNamespace(cards=('As','Ad'), paid=101, won=100+award, folded=False, allin=True),
        'B':SimpleNamespace(cards=('Ah','Ac'), paid=51, won=153-award, folded=False, allin=True),
        'C':SimpleNamespace(cards=('Ks','Kd'), paid=101, won=0, folded=False, allin=True)}
    h=SimpleNamespace(players=players,hero=players['Hero'],board=board,rake=0,snapshots=[
        (board[:4],{'Hero':(51,False,False),'B':(51,False,True),'C':(51,False,False)}),
        (board,{'Hero':(101,False,True),'B':(51,False,True),'C':(101,False,True)})])
    assert adjusted(h)[0]==pytest.approx(153*40/84+100-101)

def test_missing_ev_keeps_actual_graph(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(walk(1))
    with closing(store.connect(':memory:')) as c:
        store.import_paths(c,[p])
        c.execute('UPDATE hands SET ev=NULL,ev_status=NULL')
        r=explore(c,{'stage':'rush','breakdown':True})
        assert r['graph'][-1][1]!=0
        assert r['summary']['ev'] is None and r['summary']['evbb100'] is None
        assert r['summary']['unresolved']==1
        assert store.report(c)[0]['ev'] is None

def test_equivalent_limits(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(walk(1).replace('Mystery Battle Royale $1 ', 'Mystery Battle Royale $1.00 '))
    with closing(store.connect(':memory:')) as c:
        store.import_paths(c,[p])
        assert explore(c,{'stage':'rush','buyin':'1.0'})['n']==1
        assert c.execute('SELECT buyin FROM hands').fetchone()[0]=='1'


def odd_history(award, full=False):
    from tests.test_decision_state import archive
    play = """Hero: calls 20
B: calls 10
C: checks
*** FLOP *** [2c 3d 4h]
B: checks
C: checks
Hero: checks
*** TURN *** [2c 3d 4h] [7s]
B: bets 31 and is all-in
C: calls 31
Hero: calls 31
*** RIVER *** [2c 3d 4h 7s] [9c]
C: bets 50 and is all-in
Hero: calls 50 and is all-in
*** SHOWDOWN ***
B: shows [Ah Ac]
C: shows [Ks Kd]"""
    if full:
        play=play.replace("C: calls 31\nHero: calls 31\n*** RIVER *** [2c 3d 4h 7s] [9c]\nC: bets 50 and is all-in\nHero: calls 50 and is all-in",
                          "C: raises 50 to 81 and is all-in\nHero: calls 81 and is all-in\n*** RIVER *** [2c 3d 4h 7s] [9c]")
    return archive({"Hero":101,"B":51,"C":101},play,253).replace(
        "Hero collected 253 from pot",f"Hero collected {100+award} from pot\nB collected {153-award} from pot")


@pytest.mark.parametrize("award",[76,77])
def test_full_odd_chip(award):
    from core import parse
    expected=153*40/84+100*40/42-101
    assert adjusted(parse(odd_history(award,True)))[0]==pytest.approx(expected)


def test_atomic_legacy_limit_and_mixed_repair(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(odd_history(77))
    path=tmp_path/'db.sqlite'
    with closing(store.connect(path)) as c:
        assert not store.import_paths(c,[p])[1]
        with c:
            c.execute("UPDATE hands SET buyin='2.500',ev=72.35714285714286")
            c.execute("DELETE FROM audit24_state")
        before=c.execute("SELECT id,raw,digest,net FROM hands").fetchone()
    with closing(store.connect(path)) as c:
        assert c.execute("SELECT buyin FROM hands").fetchone()[0]=='2.5'
        assert c.execute("SELECT ev FROM hands").fetchone()[0]==pytest.approx(71.85714285714286)
        assert before==c.execute("SELECT id,raw,digest,net FROM hands").fetchone()
        assert c.execute("PRAGMA integrity_check").fetchone()[0]=='ok'
    with closing(store.connect(path)) as c:
        assert c.execute("SELECT ev FROM hands").fetchone()[0]==pytest.approx(71.85714285714286)


def test_damaged_summary_never_discards_valid_hand(tmp_path):
    from tests.test_financial import summary
    p=tmp_path/'mixed.txt'
    p.write_text(summary(1,cost='$2',payout='$1.25')+'\n'+walk(1))
    with closing(store.connect(':memory:')) as c:
        assert store.import_paths(c,[p])[0]['rush']==1
        assert explore(c,{'financial':True})['total']['count']==0
        assert 'buy-in' in c.execute("SELECT reason FROM summary_diagnostics").fetchone()[0]
        assert c.execute("SELECT payout FROM tournament_finance").fetchone()[0]==125


def test_terminal_bust_with_missing_intermediate_hands(tmp_path):
    from tests.fixtures import allin
    from tests.test_alpha18_final_start import archive
    text,_=archive(8)
    bust=allin(5).replace("Tournament #1,", "Tournament #2,").replace("9h","Kh").replace("Hero collected 242","UTG collected 242")
    prior=walk(6).replace("Tournament #1,", "Tournament #2,").replace("2026/01/01 00:00:00","2025/12/31 23:59:30")
    p=tmp_path/'mixed.txt';p.write_text(text+"\n"+prior+"\n"+bust)
    with closing(store.connect(':memory:')) as c:
        assert not store.import_paths(c,[p])[1]
        m=explore(c,{'transitions':True})['metrics']
        assert m['rate']==50 and m['carry_n']==2 and m['carry']==513 and m['chips']==1026


def test_old_schema_checked_before_additive_migration(tmp_path):
    import database_manager
    path=tmp_path/'legacy.sqlite'
    with closing(store.connect(path)) as c:
        c.executescript('DROP TABLE audit24_state; DROP TABLE summary_diagnostics; DROP TABLE pokercraft_finishes; PRAGMA user_version=1;')
    assert database_manager.verify(path)==1
    with closing(store.connect(path)) as c:
        assert c.execute("SELECT 1 FROM audit24_state").fetchone()[0]==1
        assert c.execute("PRAGMA integrity_check").fetchone()[0]=='ok'


def test_missing_status_and_missing_value_are_distinct(tmp_path):
    p=tmp_path/'hands.txt'
    p.write_text(walk(1)+'\n'+walk(2)+'\n'+walk(3))
    with closing(store.connect(':memory:')) as c:
        store.import_paths(c,[p])
        c.execute("UPDATE hands SET ev_status=NULL WHERE id='BR1'")
        c.execute("UPDATE hands SET ev=NULL WHERE id='BR2'")
        r=explore(c,{'stage':'rush','breakdown':True})
        assert r['summary']['missing_numeric']==r['summary']['missing_status']==1
        assert r['summary']['unresolved']==2 and r['summary']['bb100']==pytest.approx(130)
        assert r['summary']['evbb100'] is None and r['graph'][-1][2] is None
        c.execute("UPDATE hands SET ev=26 WHERE id='BR2'")
        r=explore(c,{'stage':'rush'})
        assert r['summary']['evbb100']==pytest.approx(130) and r['summary']['unresolved']==1


def test_partial_copy_observed_final_not_tournament_start(tmp_path):
    from tests.test_alpha18_final_start import archive
    text,_=archive(8)
    p=tmp_path/'hands.txt';p.write_text(text)
    with closing(store.connect(':memory:')) as c:
        store.import_paths(c,[p])
        c.execute("DELETE FROM hands WHERE stage='rush'")
        c.execute("INSERT INTO partial_tournaments VALUES('1')")
        r=explore(c,{'transitions':True})
        assert r['metrics']['observed_finals']==1 and r['metrics']['partial_finals']==1
        assert r['metrics']['finals']==0 and r['metrics']['carry'] is None

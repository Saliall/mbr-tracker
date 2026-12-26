"""Reproductions of D6 and D7 from audit/astra-independent-review, synthetic only."""
from contextlib import closing

import pytest

import store
from tests.test_financial import financial, summary, write


@pytest.mark.parametrize('bad,accepted', [('$0.00',False),('$0.999',False),('$0.99',False),
                                         ('$0.905+$0.095',True),('unknown',True)])
@pytest.mark.parametrize('reverse',[False,True])
def test_complementary_cash_evidence(tmp_path,bad,accepted,reverse):
    inputs=[write(tmp_path,'first.txt',summary(1,cost='$0.90+$0.10',payout=None)),
            write(tmp_path,'second.txt',summary(1,cost=bad,payout='$2'))]
    with closing(store.connect(':memory:')) as db:
        for path in inputs[::-1] if reverse else inputs:
            store.import_paths(db,[path])
        total=financial(db)['total']
        assert total['count']==int(accepted)
        if accepted:
            assert total['profit']==100 and total['roi']==100
        else:
            assert total['roi'] is None
            assert db.execute('SELECT cost_conflict FROM tournament_cash_guard').fetchone()[0]==1


def fold(i, capacity, seats, stack, blind, label, level):
    sb=blind//2
    extra=''.join(f'Seat {s}: P{s} (600 in chips)\n' for s in range(3,seats+1))
    out=''.join(f'P{s}: folds\n' for s in range(3,seats+1))
    return f"""Poker Hand #BR500{i}: Tournament #1, Mystery Battle Royale $1 Hold'em No Limit - Level{level}({sb}/{blind}(0)) - 2026/01/01 10:0{i}:00
Table '{label}' {capacity}-max Seat #{seats if seats>2 else 1} is the button
Seat 1: Hero ({stack} in chips)
Seat 2: B (500 in chips)
{extra}Hero: posts small blind {sb}
B: posts big blind {blind}
*** HOLE CARDS ***
Dealt to Hero [3s 2d]
{out}Hero: folds
Uncalled bet ({sb}) returned to B
B collected {blind} from pot
*** SUMMARY ***
Total pot {blind} | Rake 0"""


def hand_chain(tmp_path,chain,bb,end):
    a=fold(1,5,3,200,20,'R',2)
    b=fold(2,3 if chain else 2,3 if chain else 2,190,bb,'T' if chain else 'R',3)
    z=fold(3,9 if chain else 5,4,190-bb//2,end,'F' if chain else 'R',4)
    inputs=[write(tmp_path,'hands.txt','\n'.join([a,b,z]))]
    if chain:
        inputs.append(write(tmp_path,'summary.txt',summary(1).replace('10th','3rd')))
    return inputs


@pytest.mark.parametrize('chain',[True,False])
@pytest.mark.parametrize('bb,end,allowed',[(20,40,True),(10,40,False),(40,20,False)])
def test_rush_requires_nondecreasing_blinds(tmp_path,chain,bb,end,allowed):
    with closing(store.connect(':memory:')) as db:
        assert not store.import_paths(db,hand_chain(tmp_path,chain,bb,end))[1]
        stages=list(db.execute('SELECT stage,ev_status FROM hands ORDER BY played'))
        assert stages[0][0]=='rush' and stages[2][0]==('final' if chain else 'rush')
        assert stages[1][0]==('rush' if allowed else 'unknown')
        assert bool(db.execute("SELECT 1 FROM stats WHERE hand_id='BR5002'").fetchone())==allowed
        if not allowed:
            assert stages[1][1]=='not analyzed'


def test_legacy_repair_is_atomic_backed_up_and_once_only(tmp_path,monkeypatch):
    import sqlite3
    path=tmp_path/'ux.sqlite'
    bad=summary(2,cost='$0.999',payout='$2')
    with closing(store.connect(path)) as db:
        store.import_paths(db,hand_chain(tmp_path,False,10,40))
        store.import_paths(db,[write(tmp_path,'paid.txt',summary(2,payout='$2'))])
        with db:
            db.execute("INSERT INTO summary_diagnostics VALUES('example',?,'Missing or inconsistent buy-in components')",(bad,))
            db.execute("UPDATE hands SET stage='rush',ev=net,ev_status='actual' WHERE id='BR5002'")
            db.execute('DROP TABLE audit4_evidence_state')
        originals=[tuple(r) for r in db.execute('SELECT id,raw,net FROM hands ORDER BY id')]
    def fail(*args):
        raise RuntimeError('interrupted')
    with monkeypatch.context() as m:
        m.setattr(store,'_revoke_stale_stage',fail)
        with pytest.raises(RuntimeError,match='interrupted'):
            store.connect(path)
    backups=list(tmp_path.glob('ux.sqlite.pre-alpha24.2-schema-v7-*.sqlite3'))
    assert len(backups)==1
    for candidate in (backups[0],path):
        with closing(sqlite3.connect(candidate)) as db:
            assert db.execute("SELECT conflict FROM tournament_finance WHERE tournament='2'").fetchone()==(0,)
            assert db.execute("SELECT stage FROM hands WHERE id='BR5002'").fetchone()==('rush',)
    with closing(store.connect(path)) as db:
        assert db.execute("SELECT conflict FROM tournament_finance WHERE tournament='2'").fetchone()[0]==1
        assert db.execute("SELECT stage FROM hands WHERE id='BR5002'").fetchone()[0]=='unknown'
        assert [tuple(r) for r in db.execute('SELECT id,raw,net FROM hands ORDER BY id')]==originals
    monkeypatch.setattr(store,'_revoke_stale_stage',fail)
    with closing(store.connect(path)) as db:
        assert db.execute("SELECT done FROM audit4_evidence_state").fetchone()[0]==1

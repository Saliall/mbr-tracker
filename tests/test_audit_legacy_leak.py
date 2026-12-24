"""Frozen v7 baselines predate corrected ledger/selection semantics."""
from contextlib import closing
from datetime import datetime
import sqlite3

from leak_tracker import command
from store import connect
from tests.test_leak_tracker import add


def test_old_frozen_goal_is_retained_but_not_compared_after_audit(tmp_path):
    with closing(connect(':memory:')) as c, closing(sqlite3.connect(':memory:')) as cat:
        cat.row_factory=sqlite3.Row
        db={'id':1,'path':'synthetic-local'}
        add(c,tmp_path,991,'2026/01/01 00:00:00',stage='rush')
        source={'stat':'VPIP','query':{'stage':'rush'},'expected':[1,1]}
        now=lambda:datetime(2026,1,2)
        preview=command(c,cat,db,{'action':'preview','database_id':1,'source':source},now=now)
        goal=command(c,cat,db,{'action':'create','database_id':1,'source':source,'preview':preview,'config':{'name':'Preserve original baseline','direction':'observe','pinned':True}},now=now)
        # Emulate goal saved by the prior UIUX.2 release. It has only the
        # aggregate baseline, not the original IDs/decision trace.
        cat.execute("UPDATE leak_goals SET semantic='alpha22-behavior-v7' WHERE id=?",(goal['id'],))
        row=command(c,cat,db,{'action':'detail','database_id':1,'id':goal['id']},now=now)
        assert row.get("incompatible") is True and not row["compatible"]
        assert row['baseline']==goal['baseline'] and 'current' not in row and 'delta' not in row
        listed=command(c,cat,db,{'action':'list','database_id':1})
        assert len(listed)==1 and listed[0]['baseline']==goal['baseline']
        new=command(c,cat,db,{'action':'create','database_id':1,'source':source,'preview':preview,'config':{'name':'New analysis baseline','direction':'observe'}},now=now)
        assert new['compatible'] and new['baseline']==goal['baseline']

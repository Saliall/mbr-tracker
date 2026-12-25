"""Before/after on a native v2 baseline copy with six genuinely misclassified legacy inputs."""
import argparse,hashlib,json,re,sqlite3,sys,subprocess,tempfile
from pathlib import Path
from contextlib import closing
def dig(c,sql):
 h=hashlib.sha256();n=0
 for row in c.execute(sql):h.update(json.dumps(tuple(row),ensure_ascii=True,separators=(',',':'),default=str).encode()+b'\n');n+=1
 return dict(sha=h.hexdigest(),rows=n)
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--baseline-db',type=Path,required=True);a.add_argument('--old-product',type=Path,required=True);a.add_argument('--candidate',type=Path,required=True);a.add_argument('--raw',type=Path,required=True);a.add_argument('--out',type=Path,required=True);arg=a.parse_args();base=Path(__file__).parent
 known=json.loads((base/'forced-position-counterexamples.json').read_text());want={h:n for h,n,_,_ in known};query='id in ('+','.join("'"+i+"'" for i in want)+')'
 with tempfile.TemporaryDirectory() as t:
    t=Path(t);db=t/'old.sqlite3';oldsrc=t/'previous-dialect.txt'
    with closing(sqlite3.connect(arg.baseline_db.resolve().as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(db)) as dst:src.backup(dst)
    hands=[]
    for b in re.split(r'(?m)(?=^Poker Hand #)',arg.raw.read_text()):
        if not b.strip():continue
        h=re.match(r'Poker Hand #(\w+):',b)[1]
        if h in want:
            b=re.sub(r'(?m)^([^:\n]+: posts (?:the ante|small blind|big blind) [\d,]+) and is all-in$',r'\1',b)
            b=re.sub(r'(?m)^[^:\n]+: mucks hand\n','',b);hands.append(b.strip())
    assert len(hands)==6;oldsrc.write_text('\n\n'.join(hands)+'\n')
    code="import sys;sys.path.insert(0,sys.argv[1]);import store;c=store.connect(sys.argv[2]);counts,errors=store.import_paths(c,[sys.argv[3]]);assert not errors and sum(counts.values())==6,(counts,errors);c.close()"
    subprocess.run([sys.executable,'-c',code,str(arg.old_product.resolve()),str(db),str(oldsrc)],check=True)
    def evidence(c):
        return {k:dig(c,sql) for k,sql in {
            'all_hands_columns':'select * from hands order by id',
            'all_player_nonposition':'select hand_id,name,seat,stack,effective_bb,paid,won,folded,cards from players order by hand_id,name',
            'all_tournaments':'select * from pokercraft_finishes order by tournament',
            'unaffected_stats':'select * from stats where not '+query.replace('id in','hand_id in')+' order by hand_id,name,stat',
            'unaffected_positions':'select hand_id,name,position from players where not '+query.replace('id in','hand_id in')+' order by hand_id,name',
            'unaffected_final_context':'select * from final_context where not '+query.replace('id in','hand_id in')+' order by hand_id'
         }.items()}
    def positions(c):return {h:c.execute('select position from players where hand_id=? and name=?',(h,n)).fetchone()[0] for h,n in want.items()}
    with closing(sqlite3.connect(db)) as c:
        # Discover actual column names rather than assuming old format.
        before=evidence(c);beforepos=positions(c);schemaold={r[0] for r in c.execute("select name from sqlite_master where type='table'")}
    assert set(beforepos.values())=={'CO'} and 'audit3_blind_roles_state' not in schemaold
    sys.path.insert(0,str(arg.candidate.resolve()));import store
    # Failure control: damage one old transfer in an isolated sibling copy.
    # Previous repairs in the same transaction must roll back, marker remain unset.
    fault=t/'damaged.sqlite3'
    with closing(sqlite3.connect(db)) as orig,closing(sqlite3.connect(fault)) as target:orig.backup(target)
    with closing(sqlite3.connect(fault)) as c:
        bad=list(want)[-1];c.execute('update players set paid=paid+1 where hand_id=? and name=?',(bad,want[bad]));c.commit();badbefore=evidence(c)
    caught=None
    try:
        with closing(store.connect(fault)):pass
    except ValueError as ex:caught=str(ex)
    with closing(sqlite3.connect(fault)) as c:
        badmarker=c.execute('select count(*) from audit3_blind_roles_state').fetchone()[0]
        unchanged_on_failure=(positions(c)==beforepos and evidence(c)==badbefore)
    assert caught and 'invariant' in caught and not badmarker and unchanged_on_failure
    with closing(store.connect(db)) as c:
        after=evidence(c);afterpos=positions(c);integrity=c.execute('pragma integrity_check').fetchone()[0];fk=list(c.execute('pragma foreign_key_check'));marker=tuple(c.execute('select done from audit3_blind_roles_state').fetchone())
    backups=list(t.glob('old.sqlite3.pre-*.sqlite3'));assert len(backups)==1,backups
    with closing(sqlite3.connect(backups[0])) as c:rollback=evidence(c);oldpos=positions(c)
    with closing(store.connect(db)) as c:second=c.total_changes
    out=dict(failed_migration={'reason':caught,'marker_rows':badmarker,'unchanged':unchanged_on_failure},legacy_hand_count=before['all_hands_columns']['rows'],legacy_source_hands_added=6,before_positions=beforepos,after_positions=afterpos,table_evidence=before,unchanged=(before==after),snapshot_matches=(rollback==before and oldpos==beforepos),snapshots=len(backups),marker=marker,second_open_writes=second,foreign_key_errors=len(fk),integrity=integrity)
    arg.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print({k:v for k,v in out.items() if k not in ('table_evidence','before_positions','after_positions')});assert before==after==rollback and set(afterpos.values())=={'SB'} and integrity=='ok' and not fk and marker==(1,) and second==0
if __name__=='__main__':main()

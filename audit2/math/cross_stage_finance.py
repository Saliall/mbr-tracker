"""Run from target checkout, e.g. PYTHONPATH=. python /path/to/this/file.py finance|stage .
Uses synthetic source only. Deliberately separate checks from the assigned authors' witnesses.
"""
from pathlib import Path
import tempfile
from contextlib import closing
import sys
import store
import financial
from tests.test_ux_import import finished_summary
from tests.test_real_integrity import short_to_final
from tests.fixtures import walk


def finance():
    for indent in ('',' ','\t','   \t '):
        for first_clash in (True,False):
            with tempfile.TemporaryDirectory() as td, closing(store.connect(':memory:')) as c:
                a=Path(td)/'a.txt';b=a.with_name('b.txt');ok=a.with_name('ok.txt')
                raw=finished_summary(place=3).replace('3th','3rd').replace('3rd : Hero, $0',indent+'3rd : Hero, $2,50')
                b.write_text(raw.replace('total of $0','total of $3.50'),encoding='utf-8')
                a.write_text(raw.replace('total of $0','total of $2.49'),encoding='utf-8')
                ok.write_text(finished_summary().replace('Tournament #1','Tournament #2'),encoding='utf-8')
                for file in ([a,b,a] if first_clash else [b,a,b])+[ok]:
                    store.import_paths(c,[file])
                r=financial.report(c,{})
                assert r['known']==2 and r['total']['count']==1 and r['total']['profit']==-100
    print('finance: 8/8 permutations; valid independent zero remains')


def stage():
    with tempfile.TemporaryDirectory() as td:
        a=Path(td)/'s.txt';b=a.with_name('w.txt');d=a.with_name('result.txt')
        a.write_text(short_to_final(),encoding='utf-8')
        b.write_text(walk(59),encoding='utf-8');d.write_text(finished_summary(place=8),encoding='utf-8')
        variants=[]
        for seq in ([a,d,b],[d,b,a],[b,a,d]):
            with closing(store.connect(':memory:')) as c:
                for p in seq:store.import_paths(c,[p])
                facts=[tuple(r) for r in c.execute('SELECT id,table_size,stage,net,ev,ev_status FROM hands ORDER BY id')]
                variants.append(facts)
                assert [r[2] for r in facts if r[1] in (3,4)]==['unknown','unknown']
                assert financial.report(c,{})['total']['profit']==-100
                assert not any(c.execute("SELECT COUNT(*) FROM stats JOIN hands ON hand_id=id WHERE stage='unknown'").fetchone())
        assert variants[0]==variants[1]==variants[2]
    print('stage: three incremental import orders; exact same IDs/net/ev/status; finances unchanged')
if __name__=='__main__': {'finance':finance,'stage':stage}[sys.argv[1]]()

"""Independent cross-record lower-bound witness. Run with candidate on PYTHONPATH."""
from contextlib import closing
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from explorer import explore
from store import connect,import_paths
from tests.test_financial import summary


def run():
    good=summary(11,payout='$8').replace('10th','1st');floor=good.replace('1st : Hero, $0','1st : Hero, $4');floor='\n'.join(x for x in floor.splitlines() if not x.startswith('You received'))
    low='\n'.join(l for l in good.replace('total of $8','total of $1').splitlines() if ': Hero,' not in l)
    bad=good.replace('$0.5+$0.08+$0.42','$0.25');only_cost='\n'.join(x for x in good.splitlines() if not x.startswith('You received'))
    trials=0
    for docs in ((floor,low),(bad,only_cost)):
        for order in permutations(docs):
            with TemporaryDirectory() as d:
                db=Path(d)/'app.db'
                for i,text in enumerate((*order,*order,good)):
                    p=Path(d)/f'{i}.txt';p.write_text(text)
                    with closing(connect(db)) as c:
                        import_paths(c,[p]);result=explore(c,{'financial':True});assert result['known']==1
                        if i>=1:assert result['total']['count']==0 and result['total']['roi'] is None
                trials+=1
    return trials

if __name__=='__main__':print('separate imports incl reopen, repeat and clean reimport:',run())

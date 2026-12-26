"""Денежный отчёт при дополнении сводки частично противоречивыми полями."""
from tempfile import TemporaryDirectory
from pathlib import Path
from independent.places import summary
import store
import financial


def load(c, raw):
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'summary.txt'
        path.write_text(raw,encoding='utf-8')
        counts,errors=store.import_paths(c,[path])
        assert not errors, (counts,errors)


if __name__ == '__main__':
    complete = summary(3).replace('You received a total of $2.00.','')
    for amount in ('$0.905 + $0.095','$0.99','$0.00','$0.999'):
        partial = summary(3,cost=amount)
        for texts in ((complete,partial),(partial,complete)):
            c=store.connect(':memory:')
            for text in texts:
                load(c,text)
            total=financial.report(c,{})['total']
            print(amount, 'cost first' if texts[0]==complete else 'payout first',
                  total, 'guards', [tuple(r) for r in c.execute('SELECT * FROM tournament_cash_guard')])
            assert total['count']==int(amount!='$0.99')
            c.close()
    c=store.connect(':memory:')
    load(c,summary(3, cost='$0.905 + $0.095'))
    load(c,summary(5,cost='$3.00',payout='$0.00',ident=105,buyin='3'))
    load(c,summary(5,cost='$3.00',payout='$0.00',ident=105,buyin='3'))
    total=financial.report(c,{})['total']
    print('weighted',total)
    assert total==dict(count=2,cost=400,payout=200,profit=-200,roi=-50,average=-100)
    c.close()

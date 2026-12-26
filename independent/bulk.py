"""Реальные команды desktop, изолированная база. Никаких пользовательских файлов."""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from independent.gap import shove
from desktop import run


def second():
    return (shove(9).replace('BR719','BR720').replace('#102,','#103,')
            .replace("Table '102'","Table '103'").replace('Level1(5/10','Level2(10/20')
            .replace('small blind 5','small blind 10').replace('big blind 10','big blind 20')
            .replace('raises 40','raises 30').replace('calls 40','calls 30')
            .replace('105','110').replace('As Ad','Qs Qd').replace('Ah Ac','Qh Qc'))


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        os.environ['LOCALAPPDATA']=tmp
        raw=Path(tmp)/'synthetic.txt'
        raw.write_text(shove(9)+'\n\n'+second(),encoding='utf-8')
        assert run('import',[raw])[0]=={'final':2}
        jobs=set()
        for filters, expected in [
            ({},['BR719','BR720']),
            ({'bb_from':'20'},['BR720']),
            ({'bb_to':'10'},['BR719']),
            ({'research':{'holding':['AA']}},['BR719']),
            ({'bb_from':'20','research':{'holding':['AA']}},[]),
        ]:
            payload = dict(filters=dict(stage='final',**filters),observed_action='call')
            preview=run('night_review',payload)
            bulk=run('night_bulk',payload)
            page=run('night_bulk_page',dict(job=bulk['job'],receipt=bulk['receipt']))
            a,b=(sorted(x['id'] for x in r['items']) for r in (preview,page))
            jobs.add(bulk['job'])
            print(filters,'preview',a,'bulk',b,'job',bulk['job'][:10])
            assert a==expected and b==['BR719','BR720']
        assert len(jobs)==1
        print('saved filters',run('night_bulk_list',{})[0]['config']['filters'])

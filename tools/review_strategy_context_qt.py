"""Native Qt: a manually admitted link is not reused for a contradictory RFI situation."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def main(directory):
    import desktop
    import store
    import strategy_lab as sl
    from tests.test_decision_state import archive
    from PySide6.QtCore import QEventLoop,QTimer
    from PySide6.QtTest import QTest

    fixture=directory/'synthetic.txt'
    fixture.write_text(archive(dict.fromkeys(['Hero','SB','BB','UTG','CO'],500),
                               'UTG: folds\nCO: folds\nHero: folds\nSB: folds',30,'BB',5),encoding='utf8')
    counts,errors=desktop.run('import',[fixture])
    assert not errors and counts['rush']==1,(counts,errors)
    db=store.db_path().parent/'strategy-library.sqlite3'
    good,bad=sl.blank(),sl.blank()
    good['context']={'hero':'BTN','players':'5','stage':'Rush','previous':'unopened'}
    bad['context']={**good['context'],'previous':'CO opens to 2 BB'}
    def save(doc,name):
        return sl.command(db,{'action':'range_save','name':name,'text':json.dumps(doc)})['created']
    good_id,bad_id=save(good,'OK'),save(bad,'facing raise')

    class Gate:
        language='ru'
        def response(self,*args): pass
        def serialize(self,*args): pass
        def start(self,app,window,page,*args):
            window.resize(1366,768)
            def js(expr):
                loop,values=QEventLoop(),[]
                def receive(value):
                    values.append(value);loop.quit()
                page.runJavaScript('JSON.stringify(('+expr+'))',receive)
                if not values:
                    QTimer.singleShot(5000,loop.quit);loop.exec()
                return json.loads(values[0]) if values and values[0] else None
            def until(expr):
                end=time.monotonic()+15
                while time.monotonic()<end:
                    if js(expr): return
                    QTest.qWait(40)
                raise AssertionError(expr)
            def el(s):return 'document.querySelector('+json.dumps(s)+')'
            def click(s):
                x=el(s);until('!!'+x+'&&!'+x+'.disabled');js(x+'.click()')
            def pick(sid):
                x=el('.uc-strategy');until('!!'+x)
                js('(()=>{const e='+x+';Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,"value").set.call(e,'+json.dumps(sid)+');e.dispatchEvent(new Event("change",{bubbles:true}))})()')
            def check():
                try:
                    click('[data-workspace="Player Profile"]')
                    click('[data-profile-cell="RFI"][data-profile-cell-position="BTN"]')
                    click('.profile-pinned-matrix .uc-open')
                    pick(bad_id)
                    until('Array.from(document.querySelectorAll(".ut-warn")).some(e=>e.textContent.includes("предыдущие действия"))')
                    assert js(el('.uc-confirm')+'.disabled') and js(el('.uc-bind')+'.disabled')
                    pick(good_id);click('[data-map="raise"]');click('.uc-confirm');click('.uc-bind')
                    until('!!'+el('.uc-direct'))
                    # Legacy signature matches the strategy, but the decision does not.
                    with closing(sqlite3.connect(db)) as conn:
                        scope=conn.execute('SELECT scope FROM training_links_v1').fetchone()[0]
                    sl.command(db,dict(action='study_bind',scope=scope,id=bad_id,actions=['raise'],
                                       metadata=[bad['actions'],bad['context']]))
                    click('.ut-back')
                    until('!'+el('.uc-strategy')+'&&!'+el('.uc-open')+'.disabled&&!'+el('.uc-direct'))
                    click('.profile-pinned-matrix .uc-open')
                    until('!!'+el('.uc-confirm')+'&&'+el('.uc-confirm')+'.disabled')
                    assert not js('!!'+el('[data-view="target"]'))
                    print('PASS native Qt: valid manual binding; incompatible RFI refused; stored invalid link not trainable from statistics.',flush=True)
                    app.exit(0)
                except Exception:
                    traceback.print_exc();app.exit(1)
            QTimer.singleShot(350,check)
    return desktop.main(soak=Gate())


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as isolated:
        os.environ['LOCALAPPDATA']=isolated
        raise SystemExit(main(Path(isolated)))

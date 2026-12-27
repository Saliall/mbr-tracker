"""Compare rendered Qt values to fixed independent 5-hand counts; isolated user data."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    import desktop
    import store
    import strategy_lab as sl
    from tests.test_unified_matrix_review import row
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtTest import QTest

    fixture = Path(os.environ['LOCALAPPDATA'])/'synthetic.txt'
    hands = [('Kh Ah',False), ('Kh Ah',False), ('Kd Ad',True), ('4d 4s',True), ('4s',False)]
    fixture.write_text('\n'.join(row(i,'['+cards+']',hit) for i,(cards,hit) in enumerate(hands)), encoding='utf8')
    counts, errors = desktop.run('import',[fixture])
    assert not errors and counts['rush'] == len(hands), (errors,counts)
    s = sl.blank()
    # Two matched misses for hearts and one uncovered hit for diamonds; no matched 44.
    s['combos'] = {'KhAh':{'raise':75_000_000,'fold':25_000_000}, 'KdAd':{'raise':37}}
    # All four QJs are defined, yet none dealt: reference-only mean is 1/4.
    for suit in 'cdhs':
        s['combos']['J'+suit+'Q'+suit] = {'raise' if suit=='s' else 'fold':100_000_000}
    sid = sl.command(store.db_path().parent/'strategy-library.sqlite3',
                     dict(action='range_save', name='cohort',text=json.dumps(s)))['created']

    class Gate:
        language = 'ru'
        def response(self, *args): pass
        def serialize(self, *args): pass
        def start(self, app, window, page, *args):
            window.resize(1366,768)
            def js(expr):
                loop, values = QEventLoop(), []
                def cb(v):
                    values.append(v); loop.quit()
                page.runJavaScript('JSON.stringify(('+expr+'))',cb)
                if not values:
                    QTimer.singleShot(5000, loop.quit); loop.exec()
                return json.loads(values[0]) if values and values[0] else None
            def until(expr):
                end=time.monotonic()+15
                while time.monotonic()<end:
                    if js(expr): return
                    QTest.qWait(40)
                raise AssertionError(expr)
            def q(sel): return 'document.querySelector('+json.dumps(sel)+')'
            def click(sel):
                e=q(sel); until('!!'+e+'&&!'+e+'.disabled')
                js(e+'.click()'); QTest.qWait(90)
            def grid(view,h):
                return f'[data-view="{view}"] [data-class="{h}"]'
            def value(view,h): return js(q(grid(view,h)+' small')+'.textContent')
            def check():
                try:
                    click('[data-workspace="Player Profile"]')
                    click('[data-profile-cell="RFI"][data-profile-cell-position="BTN"]')
                    click('.profile-pinned-matrix .uc-open')
                    until('!!'+q('.uc-strategy'))
                    assert value('actual','AKs')=='33'
                    assert value('actual','44')=='100'
                    js('(()=>{let e='+q('.uc-strategy')+';Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,"value").set.call(e,'+json.dumps(sid)+');e.dispatchEvent(new Event("change",{bubbles:true}))})()')
                    click('[data-map="raise"]'); click('.uc-confirm')
                    until('!!'+q('[data-view="target"]'))
                    assert value('actual','44')=='—', ('unmatched class substituted raw', value('actual','44'))
                    assert value('actual','AKs')=='0' and value('target','AKs')=='75'
                    assert js(q(grid('actual','AKs'))+'.title').count('0/2') == 1
                    assert value('actual','QJs')=='∅' and value('target','QJs')=='25'
                    click(grid('target','QJs'))
                    assert '25' in js(q('.uc-foot')+'.textContent')
                    click('.uc-diff')
                    assert value('delta','AKs')=='-75.0' and value('delta','44')=='—'
                    print('PASS native Qt raw / matched / zero / no data / partial / uniform reference / delta',flush=True)
                    app.exit(0)
                except Exception:
                    traceback.print_exc(); app.exit(1)
            QTimer.singleShot(350,check)
    return desktop.main(soak=Gate())


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as isolated:
        os.environ['LOCALAPPDATA'] = isolated
        raise SystemExit(main())

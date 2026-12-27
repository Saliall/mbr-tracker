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
            def fraction(view, hand, expected):
                # Check the rendered widths, not style attributes: the visual and
                # counters must describe the same cohort even on a partial target.
                e = q(grid(view, hand))
                widths = js("(()=>{const t="+e+".querySelector('.mx-fill');return t ? "
                            "[...t.children].map(c=>c.getBoundingClientRect().width/t.getBoundingClientRect().width):null})()")
                if expected is None:  # no comparable value: not a zero-width observation
                    assert widths is None, (view, hand, widths)
                elif expected == 0:
                    assert widths == [], (view, hand, widths)
                else:
                    assert len(widths) == 1 and abs(widths[0]-expected) < .002, (view, hand, expected, widths)
            def check():
                try:
                    click('[data-workspace="Player Profile"]')
                    click('[data-profile-cell="RFI"][data-profile-cell-position="BTN"]')
                    click('.profile-pinned-matrix .uc-open')
                    until('!!'+q('.uc-strategy'))
                    assert value('actual','AKs')=='33'
                    assert value('actual','44')=='100'
                    fraction('actual','AKs',1/3)
                    fraction('actual','44',1)
                    assert not js('!!'+q('[data-view="target"]'))
                    js('(()=>{let e='+q('.uc-strategy')+';Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,"value").set.call(e,'+json.dumps(sid)+');e.dispatchEvent(new Event("change",{bubbles:true}))})()')
                    click('[data-map="raise"]'); click('.uc-confirm')
                    until('!!'+q('[data-view="target"]'))
                    assert value('actual','44')=='—', ('unmatched class substituted raw', value('actual','44'))
                    assert value('actual','AKs')=='0' and value('target','AKs')=='75'
                    assert js(q(grid('actual','AKs'))+'.title').count('0/2') == 1
                    assert value('actual','QJs')=='∅' and value('target','QJs')=='25'
                    fraction('actual','AKs',0)
                    fraction('target','AKs',.75)
                    fraction('actual','QJs',None)
                    fraction('target','QJs',.25)
                    fraction('actual','44',None)
                    fraction('target','44',None)
                    click(grid('target','QJs'))
                    assert '25' in js(q('.uc-foot')+'.textContent')
                    click('.uc-diff')
                    assert value('delta','AKs')=='-75.0' and value('delta','44')=='—'
                    fraction('delta','AKs',.75)
                    fraction('delta','44',None)
                    # A fully specified QJs can be trained even though it has no raw observations.
                    click('.uc-bind')
                    click('.uc-train-one')
                    until('!!'+q('.ut-start')+'&&!'+q('.ut-start')+'.disabled')
                    assert js("Array.from(document.querySelectorAll('.ut-grid [data-lit=true]'),e=>e.textContent)") == ['QJs']
                    click('dialog:last-of-type .ut-back')
                    assert js(q('.uc-foot h2')+'.textContent') == 'QJs' and value('delta','AKs')=='-75.0'
                    click('.ut-back')
                    click('.profile-pinned-matrix .uc-direct')
                    until('!!'+q('.ut-start')+'&&!'+q('.ut-start')+'.disabled')
                    assert not js('!!'+q('.ut-grid [data-lit=true]'))
                    click('dialog:last-of-type .ut-back')
                    until('!!'+q('.profile-pinned-matrix .uc-direct'))
                    print('PASS native Qt raw / matched / zero / no data / partial / uniform reference / delta + rendered widths',flush=True)
                    app.exit(0)
                except Exception:
                    traceback.print_exc(); app.exit(1)
            QTimer.singleShot(350,check)
    return desktop.main(soak=Gate())


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as isolated:
        os.environ['LOCALAPPDATA'] = isolated
        raise SystemExit(main())

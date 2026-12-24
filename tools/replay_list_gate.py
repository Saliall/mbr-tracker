"""Targeted native Qt gate for the floating replay list.

Use a separate LOCALAPPDATA with a fixture imported into it, or --fixture.
Source and output must remain private if the archive is not fictional.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
import traceback


class Gate:
    language = "en"

    def __init__(self, args):
        self.args = args
        self.requests = []
        self.bytes = []
        self.facts = {}

    def response(self, kind, error, queued, elapsed):
        self.requests.append(kind)

    def serialize(self, ms, size):
        self.bytes.append(size)

    def start(self, app, window, page, bridge, normal, analysis):
        from PySide6.QtCore import QEventLoop, QPoint, QTimer, Qt
        from PySide6.QtTest import QTest
        from store import db_path
        window.resize(self.args.width, self.args.height)
        window.raise_()
        window.activateWindow()
        output = self.args.output
        output.mkdir(parents=True, exist_ok=True)
        visible = "e=>!!e&&!!e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'"
        def q(selector):
            return "([...document.querySelectorAll("+json.dumps(selector)+")].find("+visible+"))"
        def js(code):
            pending=QEventLoop()
            val=[]
            def finish(value):
                val.append(value)
                pending.quit()
            page.runJavaScript("JSON.stringify(("+code+"))",finish)
            timer=QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(pending.quit)
            timer.start(8000)
            if not val:
                pending.exec()
            timer.stop()
            if not val:
                raise TimeoutError("JS unresponsive")
            return json.loads(val[0]) if val[0] else None
        def wait(expr, seconds=30):
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                if value:=js(expr):
                    return value
                QTest.qWait(70)
            raise AssertionError("Timeout: "+expr[:200])
        def click(selector):
            expr="(()=>{const e="+q(selector)+"; if(!e||e.disabled)return null; e.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'}); const r=e.getBoundingClientRect();const x=Math.round(r.x+r.width/2),y=Math.round(r.y+r.height/2);return {x,y,hit:e.contains(document.elementFromPoint(x,y))};})()"
            pos=wait(expr)
            assert pos["hit"],f"Pointer intercepted: {selector}"
            QTest.mouseClick(window.focusProxy() or window,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(pos["x"],pos["y"]))
            QTest.qWait(100)
        def nav(name):
            click('[data-workspace='+json.dumps(name,ensure_ascii=False)+']')
            wait("document.querySelector('.workspace-page')?.dataset.page==="+json.dumps(name))
        def ids(selector):
            return js("[...document.querySelectorAll("+json.dumps(selector)+")].map(e=>e.getAttribute('data-hand-id'))")
        def select(index, ident):
            button=f'.ix-list-item[data-hand-index="{index}"]'
            wait(q(button)+"?.getAttribute('data-hand-id')==="+json.dumps(ident))
            click(button)
            wait(q('.hr-heading h2')+"?.textContent.trim()==="+json.dumps(ident)+"&&!!"+q('.hr-arena'))
            wait(q('.ix-list-item[aria-current=true]')+"?.getAttribute('data-hand-index')==="+json.dumps(str(index)))
        def bounds():
            return js("(()=>{const e="+q('.floating-replayer')+";return [e.offsetLeft,e.offsetTop,e.offsetWidth,e.offsetHeight]})()")
        def close():
            click('.floating-replay-title button:last-child')
            wait("!"+q('.floating-replayer'))
        def walk():
            try:
                wait("document.querySelector('.workspace-page')?.dataset.page==='Overview'")
                nav("Hands")
                click('.workspace-stages button:first-child')
                wait("!!"+q('.filter-position select'))
                control=window.focusProxy() or window
                steps=js("(()=>{const e="+q('.filter-position select')+";e.focus();return [...e.options].map(x=>x.value).indexOf('BTN');})()")
                assert steps>=0
                QTest.keyClick(control,Qt.Key.Key_Home)
                for _ in range(steps):
                    QTest.keyClick(control,Qt.Key.Key_Down)
                wait(q('.filter-position select')+".value==='BTN'")
                click('.filter-actions button[type=submit]')
                history='.tracker-hands .archive-history .history-grid'
                wait("!!"+q(history+' tbody tr'))
                # User selects an explicit ascending sort (not default date order).
                sortable=history+' thead th:nth-child(11)'
                click(sortable+' button')
                wait(q(sortable)+"?.getAttribute('aria-sort')==='descending'")
                click(sortable+' button')
                wait(q(sortable)+"?.getAttribute('aria-sort')==='ascending'")
                with closing(sqlite3.connect(db_path().resolve().as_uri()+'?mode=ro',uri=True)) as c:
                    expected=[r[0] for r in c.execute("""SELECT h.id FROM hands h JOIN players p ON p.hand_id=h.id
                        WHERE h.stage='rush' AND p.name='Hero' AND p.position='BTN'
                        ORDER BY h.net ASC NULLS LAST,h.id""")]
                assert len(expected)>100,"Use a fixture with over 100 Rush BTN hands"
                first=expected[:100]
                expression="[...document.querySelectorAll("+json.dumps(history+' tbody tr')+")].map(e=>e.cells[1].innerText.trim())"
                try:
                    wait("JSON.stringify("+expression+")==="+json.dumps(json.dumps(first,separators=(',',':'))))
                except AssertionError:
                    actual=js(expression)
                    self.facts.update(expected=len(first),actual=len(actual),match_prefix=sum(x==y for x,y in zip(actual,first)),
                        header=js(q(sortable)+"?.innerText"), unit=js(q(history+" th[aria-sort]")+"?.innerText"))
                    with closing(sqlite3.connect(db_path().resolve().as_uri()+'?mode=ro',uri=True)) as c:
                        self.facts["actual_position_counts"]=dict(c.execute("SELECT position,count(*) FROM players WHERE name='Hero' AND hand_id IN (SELECT value FROM json_each(?)) GROUP BY position",(json.dumps(actual),)))
                    raise
                click(history+' tbody tr:nth-child(4) .replay-shortcut')
                wait(q('.ix-list-item[aria-current=true]')+"?.getAttribute('data-hand-id')==="+json.dumps(expected[3]))
                wait("!!"+q('.hr-arena'))
                # Visible rows match independent SQL in source order.
                initial=js("[...document.querySelectorAll('.ix-list-item')].map(e=>[Number(e.dataset.handIndex),e.dataset.handId])")
                assert initial and all(expected[i]==ident for i,ident in initial)
                assert js(q('.ix-list-item[aria-current=true]')+"?.querySelector('.ix-list-primary .cards')?.textContent.length>0")
                select(5,expected[5])
                click('.hr-neighbor:last-of-type') if js("!!"+q('.hr-neighbor:last-of-type')) else click('.hr-neighbor:nth-last-of-type(1)')
                wait(q('.ix-list-item[aria-current=true]')+"?.getAttribute('data-hand-index')==='6'")
                initial_bounds=bounds()
                click('.ix-list-toggle')
                wait(q('.ix-list-toggle')+".getAttribute('aria-expanded')==='false'")
                assert not js("!!"+q('.ix-list-scroll'))
                click('.hr-neighbor:last-of-type') if js("!!"+q('.hr-neighbor:last-of-type')) else click('.hr-neighbor:nth-last-of-type(1)')
                wait(q('.hr-heading h2')+"?.textContent.trim()==="+json.dumps(expected[7]))
                click('.ix-list-toggle')
                wait(q('.ix-list-item[aria-current=true]')+"?.getAttribute('data-hand-index')==='7'")
                click('.floating-replay-title button:first-of-type')
                assert bounds()[2]>=initial_bounds[2]
                click('.floating-replay-title button:first-of-type')
                assert bounds()==initial_bounds
                # Jump to a distant point using the actual scrollable track; no
                # list pagination buttons or additional replay snapshots needed.
                index=len(expected)//2
                request_start=len(self.requests)
                js("(()=>{const el="+q('.ix-list-scroll')+";el.scrollTop="+str(index*46-80)+";return true})()")
                wait(q(f'.ix-list-item[data-hand-index="{index}"]')+"?.getAttribute('data-hand-id')==="+json.dumps(expected[index]))
                assert 'replay' not in self.requests[request_start:], 'Browsing the list fetched complete hands'
                count=js("document.querySelectorAll('.ix-list-item').length")
                assert count<80, 'All rows were mounted instead of virtualized'
                select(index,expected[index])
                assert len(ids('.ix-list-item[aria-current=true]'))==1
                QTest.qWait(450)
                wait("!!"+q('.hr-arena')+"&&!"+q('.ix-replay-main>.empty'))
                assert window.grab().save(str(output/'replay-list.png'))
                # An additional illustrative screenshot uses a row with an
                # actual board. If the scene has no board, keep the first one.
                with closing(sqlite3.connect(db_path().resolve().as_uri()+'?mode=ro',uri=True)) as c:
                    has_board={r[0] for r in c.execute("SELECT id FROM hands WHERE json_array_length(board)>0")}
                scene=next((i for i in range(len(expected)//2,len(expected)) if expected[i] in has_board),None)
                if scene is not None:
                    js("(()=>{const el="+q('.ix-list-scroll')+";el.scrollTop="+str(max(0,scene*46-80))+";return true})()")
                    select(scene,expected[scene])
                    wait("!!"+q('.hr-controls button:nth-last-of-type(1):not([disabled])'))
                    click('.hr-controls button:nth-last-of-type(1)')
                    QTest.qWait(450)
                    assert window.grab().save(str(output/'replay-list-board.png'))
                self.facts.update(filtered_count=len(expected),virtual_mounted=count,far_index=index+1,same_sort=True,collapse=True,maximize_restore=True)
                with closing(sqlite3.connect(db_path().resolve().as_uri()+'?mode=ro',uri=True)) as c:
                    foreign=c.execute("SELECT id FROM hands WHERE stage='final' LIMIT 1").fetchone()[0]
                click('#replay-id')
                QTest.keyClick(control,Qt.Key.Key_A,Qt.KeyboardModifier.ControlModifier)
                QTest.keyClicks(control,foreign)
                QTest.keyClick(control,Qt.Key.Key_Return)
                wait(q('.hr-heading h2')+"?.textContent.trim()==="+json.dumps(foreign)+"&&!"+q('.ix-hand-selection'))
                wait("!!"+q('.hr-arena'))
                self.facts["manual_lookup_detaches"]=True
                close()
                # Profile matrix also retains its exact holding and hit outcome.
                click('.filter-actions button[type=button]')
                nav("Player Profile")
                tag='[data-profile-cell="RFI"][data-profile-cell-position="BTN"]'
                click(tag)
                wait("!!"+q('.profile-detail-pane [data-holding]'))
                holding=wait("([...document.querySelectorAll('.profile-detail-pane [data-holding]')].find(e=>Number(e.dataset.frequency)>0)?.dataset.holding)")
                click('.profile-detail-pane [data-holding='+json.dumps(holding)+']')
                item='.profile-detail-pane .profile-replay-start'
                ident=wait(q(item)+"?.getAttribute('aria-label')?.split(' ').at(-1)")
                click(item)
                wait(q('.ix-list-item[aria-current=true]')+"?.getAttribute('data-hand-id')==="+json.dumps(ident))
                wait("!!"+q('.hr-arena'))
                close()
                self.facts["matrix_entry"]=True
                if self.args.extended:
                    nav("Rush → Final")
                    table='.flow-analysis .compact-grid'
                    wait("!!"+q(table+' tbody tr'))
                    tech=wait("([...document.querySelectorAll('.flow-analysis button')].find(e=>e.getClientRects().length&&e.textContent.trim()==='Technical columns')?.textContent.trim())")
                    assert tech
                    js("(()=>{const e=[...document.querySelectorAll('.flow-analysis button')].find(e=>e.textContent.trim()==='Technical columns');e.scrollIntoView({block:'center'});return true;})()")
                    # Locate by the existing visible button name.
                    toggle_expr="([...document.querySelectorAll('.flow-analysis button')].find(e=>e.textContent.trim()==='Technical columns'))"
                    js("(()=>{"+toggle_expr+".setAttribute('data-native-gate-tech','yes');return true;})()")
                    click('[data-native-gate-tech]')
                    first_final='.flow-analysis button[aria-label^="Replay first Final hand "]'
                    wait("!!"+q(first_final))
                    choices=js("[...document.querySelectorAll("+json.dumps(first_final)+")].map(e=>e.textContent.trim())")
                    click(first_final)
                    wait(q('.ix-list-item[aria-current=true]')+"?.getAttribute('data-hand-id')==="+json.dumps(choices[0]))
                    if len(choices)>1:select(1,choices[1])
                    close()
                    self.facts["ordered_tournament_entry"]=True
                    nav("Decision Review")
                    batch='.decision-review details.analysis-extra'
                    click(batch+' summary')
                    btn_expr="([...document.querySelectorAll('.decision-review details button')].find(e=>e.textContent.trim()==='Scan archive batch'))"
                    js("(()=>{"+btn_expr+".setAttribute('data-native-gate-review','yes');return true;})()")
                    click('[data-native-gate-review]')
                    candidate=batch+' .replay-shortcut'
                    wait("!!"+q(candidate),60)
                    review_ids=js("[...document.querySelectorAll("+json.dumps(candidate)+")].map(e=>e.textContent.match(/BR[0-9]+/)?.[0])")
                    click(candidate)
                    wait(q('.ix-list-item[aria-current=true]')+"?.getAttribute('data-hand-id')==="+json.dumps(review_ids[0]))
                    if len(review_ids)>1:select(1,review_ids[1])
                    close()
                    self.facts["ordered_review_batch_entry"]=True
                    scan='.decision-review section[aria-label="Resumable archive review"]'
                    click(scan+' button.primary')
                    wait("!!"+q(scan+' .replay-shortcut'),90)
                    bulk_ids=js("[...document.querySelectorAll("+json.dumps(scan+' .replay-shortcut')+")].map(e=>e.textContent.match(/BR[0-9]+/)?.[0])")
                    click(scan+' .replay-shortcut')
                    wait(q('.ix-list-item[aria-current=true]')+"?.getAttribute('data-hand-id')==="+json.dumps(bulk_ids[0]))
                    if len(bulk_ids)>1:select(1,bulk_ids[1])
                    close()
                    self.facts["ranked_review_entry"]=True
                self.facts["success"]=True
            except Exception:
                self.facts["failure"]=traceback.format_exc()
                window.grab().save(str(output/'failure.png'))
                print(self.facts["failure"],flush=True)
            finally:
                (output/'result.json').write_text(json.dumps(self.facts,indent=2),encoding='utf-8')
                print(self.facts,flush=True)
                app.exit(0 if self.facts.get("success") else 1)
        QTimer.singleShot(300,walk)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--fixture',type=Path)
    parser.add_argument('--extended',action='store_true',help='Also exercise tournament direct-first and both decision-review sources on a real archive.')
    parser.add_argument('--width',type=int,default=1366)
    parser.add_argument('--height',type=int,default=768)
    args=parser.parse_args()
    if not os.environ.get('LOCALAPPDATA'):
        parser.error('Set a separate isolated LOCALAPPDATA')
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    import desktop
    if args.fixture:
        desktop.run("import",[args.fixture.resolve()])
    return desktop.main(soak=Gate(args))


if __name__=="__main__":
    sys.exit(main())

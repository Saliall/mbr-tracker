"""Actual Qt WebEngine + desktop bridge, synthetic hand only."""
import argparse
import json
import os
from pathlib import Path
import tempfile
import time
import sys
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

class Gate:
    def __init__(self,args):self.args=args;self.language=args.language;self.started=time.monotonic()
    def response(self,*args):pass
    def serialize(self,*args):pass
    def start(self,app,window,page,*args):
        from PySide6.QtCore import QEventLoop,QTimer
        from PySide6.QtTest import QTest
        window.resize(self.args.width,self.args.height)
        def run(js):
            pending=QEventLoop();values=[]
            def finish(value):values.append(value);pending.quit()
            page.runJavaScript("JSON.stringify(("+js+"))",finish)
            if not values:QTimer.singleShot(5000,pending.quit);pending.exec()
            if not values:raise TimeoutError("WebEngine unresponsive")
            return json.loads(values[0]) if values[0] else None
        def wait(js):
            until=time.monotonic()+15
            while time.monotonic()<until:
                value=run(js)
                if value:return value
                QTest.qWait(40)
            raise AssertionError(js)
        def get(s):return "document.querySelector("+json.dumps(s)+")"
        def click(s):
            wait(get(s)+"&&!"+get(s)+".disabled")
            assert run(f"(()=>{{{get(s)}.click();return true}})()")
            QTest.qWait(90)
        def write(s,value,tag="HTMLInputElement"):
            wait("!!"+get(s))
            assert run(f"""(()=>{{const e={get(s)};Object.getOwnPropertyDescriptor({tag}.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('input',{{bubbles:true}}));return true}})()""")
            QTest.qWait(150)
        def check():
            try:
                wait("!!"+get('[data-workspace="Range Lab"]'))
                click('[data-workspace="Range Lab"]')
                wait("document.querySelectorAll('.rl-matrix button').length===169")
                assert run("document.documentElement.scrollWidth<=innerWidth")
                wait(get('.rl-board')+"?.textContent.includes("+json.dumps("Борд" if self.args.language=="ru" else "Board")+")")

                wait(get('.rl-totals')+"?.textContent.includes('0')")
                click('.rl-matrix button[aria-label="AA"]')
                wait(get('.rl-totals')+"?.textContent.includes('6')")
                click('.rl-combos div:first-child button')
                wait(get('.rl-totals')+"?.textContent.includes('5')")
                # Editing a precise suit combination must permit typing more than one digit.
                write('.rl-combos div:first-child input','25')
                run("(()=>{document.querySelector('.rl-combos div:first-child input').dispatchEvent(new FocusEvent('focusout',{bubbles:true}));return true})()")
                wait(get('.rl-input textarea')+"?.value.includes('AcAd:25')")
                run("""(()=>{const e=document.querySelector('select[aria-label="Ranking criterion"],select[aria-label="Критерий ранжирования"]');e.value='random';e.dispatchEvent(new Event('change',{bubbles:true}));return true})()""")
                run("""(()=>{const e=Array.from(document.querySelectorAll('.rl-editor button')).find(b=>['Apply','Применить'].includes(b.textContent));e.click();return true})()""")
                wait(get('.rl-totals')+"?.textContent.includes('198.90')")
                write('.rl-input textarea','random','HTMLTextAreaElement')
                click('.rl-playerbar span:nth-child(2) button')
                write('.rl-input textarea','random','HTMLTextAreaElement')
                wait(get('.rl-equity')+"?.textContent.includes('20000')")
                # Wait for the refined Monte Carlo result (not just the samples control).
                wait(get('.rl-equity p')+"?.textContent.includes('20000')")
                click('.rl-playerbar span:first-child button')
                write('.rl-input textarea','AsAd','HTMLTextAreaElement')
                wait(get('.rl-totals')+"?.textContent.includes('1')")
                click('.rl-playerbar span:nth-child(2) button')
                write('.rl-input textarea','KsKd:25,AcAh:75','HTMLTextAreaElement')
                write('.rl-board label:first-child input','2c 3d 7h 9s Qc')
                wait(get('.rl-category')+"?.isConnected")
                # Auto; no Calculate click.
                wait(get('.rl-eq-row strong')+"?.textContent==='62.50%'")
                click('.rl-category')
                wait(get('.rl-matrix')+"?.dataset.mode==='category'")
                click('.rl-view button:nth-child(2)')
                wait(get('.rl-matrix')+"?.dataset.mode==='equity'")
                assert run(get('.rl-matrix button[aria-label="AA"]')+".dataset.valueState==='value'")
                # Rapid successive input changes must not publish the prior equity.
                def fast_board(value):
                    run(f'''(()=>{{const e=document.querySelector('.rl-board label:first-child input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('input',{{bubbles:true}}));return true}})()''')
                    QTest.qWait(20)
                fast_board('2c 3d 7h 9s');fast_board('2c 3d 7h 9s Kh');fast_board('2c 3d 7h 9s Qc');fast_board('2c 3d 7h 9s Kh')
                wait(get('.rl-eq-row strong')+"?.textContent==='37.50%'")
                write('.rl-board label:first-child input','2c 3d 7h 9s Qc')
                wait(get('.rl-eq-row strong')+"?.textContent==='62.50%'")

                assert run("document.querySelectorAll('.rl-eq-row')[1].querySelector('strong').textContent==='37.50%'")
                if self.args.capture:
                    QTest.qWait(300);assert window.grab().save(str(self.args.capture))
                click('.rl-library>button')
                wait(get('.rl-lib-box')+"?.isConnected")
                write('.rl-lib-box input[aria-label="Library item name"],.rl-lib-box input[aria-label="Имя элемента"]','Training')
                click('.rl-lib-box .rl-controls:nth-child(3) button:first-of-type')
                wait(get('.rl-lib-box .rl-controls:first-child b')+"?.textContent.includes('Training')")
                write('.rl-lib-box input[aria-label="Library item name"],.rl-lib-box input[aria-label="Имя элемента"]','Saved')
                click('.rl-lib-box .rl-controls:nth-child(3) button:nth-of-type(2)')
                wait("Array.from(document.querySelectorAll('.rl-lib-list button')).some(b=>b.textContent.includes('Saved'))")
                # Save exact weighted range, clear editor, then load it back.
                write('.rl-input textarea','','HTMLTextAreaElement')
                click('.rl-lib-list button')
                click('.rl-lib-box .rl-controls:nth-child(3) button:nth-of-type(3)')
                wait(get('.rl-input textarea')+"?.value.includes('KsKd:25')")
                click('.rl-library>button')
                write('.rl-board label:first-child input','2c 3d 7h 9s')

                wait(get('.rl-eq-row strong')+"?.textContent!=='62.50%'")
                click('[data-workspace="Hands"]')
                click('.history-grid .replay-shortcut')
                wait(get('.hr-streets')+"?.isConnected")
                # The actual tested fixture has preflop, flop, turn, river buttons.
                click('.hr-streets button:nth-child(2)')
                before=run(get('.hr-controls input[type=range]')+".value")
                wait("Array.from(document.querySelectorAll('.hr-toolbar button')).some(b=>b.textContent==='Range Lab')")
                run("(()=>{Array.from(document.querySelectorAll('.hr-toolbar button')).find(b=>b.textContent==='Range Lab').click();return true})()")
                wait(get('.rl-overlay')+"?.isConnected")
                assert run(get('.rl-overlay .rl-board label:first-child input')+".value==='2c 3c 4d'")
                assert run(get('.rl-overlay .rl-input textarea')+".value==='AsAd'")
                assert run("!document.querySelector('.rl-overlay').innerText.includes('7s 9h')")
                click('.rl-overlay .rl-header button')
                wait("!document.querySelector('.rl-overlay')")
                assert run(get('.hr-controls input[type=range]')+".value==="+json.dumps(before))
                print("PASS Qt Range Lab",self.args.language,self.args.width,self.args.height,flush=True)
                app.exit(0)
            except Exception:
                traceback.print_exc()
                print(run("document.body.innerText.slice(0,2000)"),flush=True)
                app.exit(1)
        QTimer.singleShot(500,check)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument('--width',type=int,default=1366);p.add_argument('--height',type=int,default=768);p.add_argument('--language',choices=['ru','en'],default='ru');p.add_argument('--capture',type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as work:
        os.environ['LOCALAPPDATA']=work
        from test_core import HAND
        import desktop
        f=Path(work)/'fixture.txt';f.write_text(HAND,encoding='utf-8')
        assert desktop.run('import',[f])[0]=={'rush':1}
        raise SystemExit(desktop.main(soak=Gate(args)))

"""Native Qt audit: chart window -> hand list -> replayer (no private IDs output).
Set LOCALAPPDATA to an isolated copy/empty directory. An optional --shell points
to the built index.html from the same commit, never a fixture frontend.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shell',type=Path)
    parser.add_argument('--empty',action='store_true')
    args=parser.parse_args()
    if not os.environ.get('LOCALAPPDATA'):
        parser.error('isolated LOCALAPPDATA required')
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    import desktop
    from PySide6.QtCore import QEventLoop, QTimer, QPoint, Qt
    from PySide6.QtTest import QTest
    if args.shell:
        desktop.asset = lambda: args.shell.resolve()

    class Gate:
        language='en'

        def serialize(self,*_): pass
        def response(self,*_): pass

        def start(self,app,window,page,*_):
            window.resize(1366,768)
            def js(expr):
                loop=QEventLoop(); received=[]
                def cb(v):
                    received.append(v);loop.quit()
                page.runJavaScript('JSON.stringify(('+expr+'))',cb)
                timer=QTimer(); timer.setSingleShot(True);timer.timeout.connect(loop.quit);timer.start(5000)
                if not received: loop.exec()
                timer.stop()
                if not received: raise TimeoutError('no browser response')
                return json.loads(received[0]) if received[0] else None
            def until(expr):
                deadline=time.monotonic()+25
                while time.monotonic()<deadline:
                    v=js(expr)
                    if v:return v
                    loop=QEventLoop(); QTimer.singleShot(60,loop.quit);loop.exec()
                raise AssertionError('condition missing: '+expr[:170])
            vis="el=>el.getClientRects().length && getComputedStyle(el).visibility!=='hidden'"
            def q(sel): return '[...document.querySelectorAll('+json.dumps(sel)+')].find('+vis+')'
            def click(sel):
                e=q(sel)
                pos=until("(()=>{const e="+e+";if(!e)return; e.scrollIntoView({block:'center',behavior:'instant'});const r=e.getBoundingClientRect();const x=Math.round(r.x+r.width/2),y=Math.round(r.y+r.height/2);if(!e.contains(document.elementFromPoint(x,y)))return;return [x,y]})()")
                QTest.mouseClick(window.focusProxy() or window,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(*pos))
            def run():
                try:
                    ov='.workspace-page';until(q(ov)+"?.dataset.page==='Overview'")
                    if args.empty:
                        vals=until("(()=>{const es=[...document.querySelectorAll('.performance-strip .value')].filter("+vis+");return es.length>=6?es.map(e=>e.textContent.trim()):null})()")
                        print(json.dumps({'empty_overview':vals[:6]}),flush=True)
                        assert vals[0]=='0' and vals[3:5]==['—','—']
                    else:
                        click('[data-workspace="Graphs"]'); until(q(ov)+"?.dataset.page==='Graphs'")
                        control=window.focusProxy() or window
                        rg='.desktop-graph select[aria-label="Graph range"]'
                        until("(()=>{const e="+q(rg)+";if(!e)return false;e.focus();return true})()")
                        QTest.keyClick(control,Qt.Key.Key_Home)
                        QTest.keyClick(control,Qt.Key.Key_Down)
                        until(q(rg)+"?.value==='-25'")
                        gt='.desktop-graph .graph-workbench > span'
                        import sqlite3
                        from contextlib import closing
                        from store import db_path
                        with closing(sqlite3.connect(db_path().resolve().as_uri()+'?mode=ro',uri=True)) as c:
                            total = c.execute("SELECT COUNT(*) FROM hands WHERE stage='rush'").fetchone()[0]
                        expected=(total+3)//4
                        until("Number(("+q(gt)+"?.textContent||'').split(' hands')[0].replace(/[^0-9]/g,''))==="+str(expected))
                        # Wait for the accepted chart query; the previous selection is hidden while pending.
                        assert expected>0
                        summ='details.integrated-history:not([hidden]) > summary'
                        click(summ)
                        ht='details.integrated-history:not([hidden]) .archive-history .analysis-toolbar strong'
                        until(q(ht)+"?.textContent?.match(/[0-9]/)?.[0]")
                        history=int(re.sub(r'[^0-9]','',js(q(ht)+".textContent")))
                        rt='details.integrated-history:not([hidden]) .replay-shortcut'
                        first=until(q(rt)+"?.getAttribute('aria-label')")
                        click(rt)
                        button='.ix-list-item[aria-current="true"]'
                        selected=until(q(button)+"?.getAttribute('data-hand-id')")
                        counter=until(q('.ix-list-header span')+"?.textContent")
                        assert first.endswith(selected)
                        replay=int(re.sub(r'[^0-9]','',counter.split('/')[-1]))
                        print(json.dumps({'chart_last_quarter':expected,'history':history,'replay':replay,
                                          'selected_source_id_matches':True}),flush=True)
                        assert expected==history==replay, 'chart, drill-down and replay have different populations'
                    app.exit(0)
                except Exception:
                    traceback.print_exc()
                    app.exit(1)
            QTimer.singleShot(150,run)
    return desktop.main(soak=Gate())


if __name__=='__main__':
    sys.exit(main())

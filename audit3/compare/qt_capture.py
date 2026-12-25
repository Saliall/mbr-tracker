"""Read *rendered* app values after a gated capture (not a mock or adapter substitute)."""
import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path
from auditio import digest,freeze,writej


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',required=True,type=Path);p.add_argument('--gate',required=True,type=Path);p.add_argument('--actual',required=True,type=Path);p.add_argument('--product',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--language',choices=('ru','en'),default='ru');p.add_argument('--width',type=int,default=1366);p.add_argument('--height',type=int,default=768);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    freeze(a.gate,a.root)
    cap=json.loads((a.actual/'capture.json').read_text());assert cap['gate_sha256']==digest(a.gate)
    os.environ['LOCALAPPDATA']=str((a.actual/'isolated').resolve());sys.path.insert(0,str(a.product.resolve()));import desktop
    from PySide6.QtCore import QEventLoop,QTimer
    receipt={};out=a.out.resolve()
    if out.exists():raise FileExistsError(out)
    class Probe:
        language=a.language
        def serialize(self,*_):pass
        def response(self,*_):pass
        def start(self,app,window,page,*_):
            window.resize(a.width,a.height)
            def js(expr):
                values=[];loop=QEventLoop()
                def done(value):values.append(value);loop.quit()
                page.runJavaScript('JSON.stringify('+expr+')',done)
                if not values:QTimer.singleShot(10000,loop.quit);loop.exec()
                if not values:raise TimeoutError(expr)
                return json.loads(values[0]) if values[0] else None
            def wait(expr):
                t=time.monotonic()+80
                while time.monotonic()<t:
                    r=js(expr)
                    if r:return r
                    loop=QEventLoop();QTimer.singleShot(50,loop.quit);loop.exec()
                raise TimeoutError(expr+' | '+str(js('document.body.innerText.slice(0,600)')))
            def run():
                try:
                    wait("!!document.querySelector('.financial-results tfoot')")
                    receipt['finance']=js("Array.from(document.querySelectorAll('.financial-results tr')).map(r=>Array.from(r.cells,c=>c.innerText))")
                    receipt['metrics']=js("Array.from(document.querySelectorAll('.metric'),n=>n.innerText)")
                    js("document.querySelector('[data-workspace=Hands]').click()")
                    ids="Array.from(document.querySelectorAll('.history-grid tbody .history-link:not(.replay-shortcut)'),b=>b.innerText)"
                    for stage in ['Rush','Final']:
                        js("Array.from(document.querySelectorAll('button')).find(b=>b.innerText.trim()==="+json.dumps(stage)+"&&b.hasAttribute('aria-pressed')).click()")
                        wait("document.querySelector('.history-grid tbody tr td:nth-child(5)')?.innerText.toLowerCase().includes('"+('rush' if stage=='Rush' else 'final')+"') || document.querySelector('.history-grid tbody tr td:nth-child(5)')?.innerText.toLowerCase().includes('"+('раш' if stage=='Rush' else 'финал')+"')")
                        phase={'ids':[],'pages':[]};receipt[stage]=phase
                        while True:
                            pageids=js(ids);assert pageids and len(pageids)<=100
                            phase['ids'].extend(pageids);phase['pages'].append([len(pageids),pageids[0],pageids[-1]])
                            if len(phase['pages'])==1:
                                phase['first_row']=js("Array.from(document.querySelector('.history-grid tbody tr').cells,c=>c.innerText)")
                                js("document.querySelector('.history-grid tbody .replay-shortcut').click()")
                                wait("document.querySelector('.floating-replayer')?.innerText.includes("+json.dumps(pageids[0])+")")
                                phase['replay']=js("document.querySelector('.floating-replayer').innerText.slice(0,500)")
                                js("document.querySelector('.floating-replay-title button:last-child').click()")
                            nextbtn="document.querySelector('.archive-history > .analysis-toolbar button:last-child')"
                            if js(nextbtn+'.disabled'):break
                            js(nextbtn+'.click()');wait('('+ids+').length>0 && ('+ids+')[0]!=='+json.dumps(pageids[0]));assert len(phase['pages'])<=10000
                        phase['toolbar']=js("document.querySelector('.archive-history > .analysis-toolbar').innerText")
                    receipt['rendered']=True
                except Exception:receipt['rendered']=False;receipt['error']=traceback.format_exc()
                finally:writej(out,receipt);app.exit(int(not receipt['rendered']))
            QTimer.singleShot(200,run)
    return desktop.main(soak=Probe())

if __name__=='__main__':raise SystemExit(main())

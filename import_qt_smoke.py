"""Packaged Windows GUI test using only generated archive and temporary local data."""
import json
from pathlib import Path
from time import perf_counter

def exercise(destination,fixture):
    def hook(app,page,bridge,normal):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QFileDialog
        QFileDialog.getOpenFileNames=lambda *_:([fixture],"")
        begin=perf_counter(); phase=0; busy=False; read_sent=False; result={}
        events=[]
        def progress(message):
            e=json.loads(message)
            if e.get('import_phase'):events.append(e)
        bridge.progress.connect(progress)
        def response(message):
            row=json.loads(message)
            if row[0]==99999 and not row[2]:result['read_during_import']=True
            if row[0]==99998 and row[2]:result['database_switch_blocked']=True
        bridge.result.connect(response)
        scripts=[
            """(()=>{const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Импорт раздач');if(!b||b.disabled)return false;b.click();return true;})()""",
            """(()=>{if(!document.querySelector('[data-importing=true]')||document.querySelector('.overlay'))return false;document.querySelector('[data-workspace=Settings]').click();return true})()""",
            """Boolean(document.querySelector('[data-page=Settings]')&&document.querySelector('[data-importing=true]')&&!document.querySelector('.overlay'))""",
            """(()=>{const p=document.querySelector('[data-importing=true] button');if(!p||p.disabled)return false;p.click();return true;})()""",
            """(()=>{const b=document.querySelector('.modal .panelhead button');if(!b||document.querySelector('[data-importing=true]'))return false;b.click();return true;})()""",
            """(()=>{const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Импорт раздач');if(!b||b.disabled)return false;b.click();return true;})()""",
            """Boolean(document.querySelector('.modal pre')&&!document.querySelector('[data-importing=true]'))""",
        ]
        def stop(success):
            timer.stop()
            latest=[e for e in events if e.get('import_phase')=='done']
            result.update(success=success,phase=phase,seconds=round(perf_counter()-begin,3),completed=latest,
                          progress_events=len(events))
            Path(destination).write_text(json.dumps(result),encoding='utf-8')
            app.exit(0 if success else 2)
        def advance(v):
            nonlocal phase,busy
            busy=False
            if v:phase+=1
        def tick():
            nonlocal busy,read_sent
            if busy:return
            if phase==3:
                if not any(e.get('imported',0)>0 for e in events):return
                if not read_sent:
                    read_sent=True
                    bridge.send(json.dumps([99999,'status',{}]))
                    bridge.send(json.dumps([99998,'database',{'action':'switch','key':1}]))
                if not result.get('read_during_import') or not result.get('database_switch_blocked'):return
            if phase==5:
                # The first import must have stopped after saving a partial prefix.
                latest=[e for e in events if e.get('import_phase')=='done']
                if not latest or latest[-1].get('imported',0)<=0 or latest[-1].get('imported',0)>=20000:
                    stop(False);return
            if phase==len(scripts):
                latest=[e for e in events if e.get('import_phase')=='done']
                stop(len(latest)==2 and latest[0]['imported']+latest[1]['imported']==20000 and latest[1]['duplicates']==latest[0]['imported'] and latest[1]['errors']==0)
                return
            busy=True
            page.runJavaScript(scripts[phase],advance)
        timer=QTimer(page);timer.setInterval(100);timer.timeout.connect(tick);timer.start()
        QTimer.singleShot(260000,lambda:stop(False))
    return hook

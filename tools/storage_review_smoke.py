"""Large real wire roundtrip, using the shipped Qt bridge, persistence TS and a disposable SQLite DB."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

class Gate:
    language='en'
    def response(self,*args):pass
    def serialize(self,*args):pass
    def start(self,app,window,page,*args):
        from PySide6.QtCore import QTimer
        until=time.monotonic()+35
        started=False
        # The isolated check does not need to navigate the user interface.
        def poll():
            def inspect(value):
                nonlocal started
                if not value and time.monotonic()<until:
                    QTimer.singleShot(100,poll);return
                if not started and value=="ready":
                    started=True
                    page.runJavaScript(JS)
                    QTimer.singleShot(100,poll);return
                if value=="ready" or value=="pending":
                    if time.monotonic()<until:
                        QTimer.singleShot(100,poll);return
                print("Qt native large-session:",value,flush=True)
                app.exit(0 if isinstance(value,str) and value.startswith("PASS:") else 1)
            page.runJavaScript("window.storageTest||((typeof QWebChannel==='function')?'ready':'')",inspect)
        QTimer.singleShot(500,poll)

if __name__=="__main__":
    # Compile precisely the product helper without modifying the UI bundle.
    src=(ROOT/'src/studyPersistence.ts').read_text(encoding="utf-8")
    compiled=subprocess.check_output(["node","-e","const ts=require('typescript'); const src=JSON.parse(process.argv[1]);console.log(ts.transpileModule(src,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText)",json.dumps(src)],cwd=ROOT,text=True)
    js_fixture=r"""
    const data={spots:{},answers:[]},sizes=[];
    for(let i=0;i<200;i++){
      const id=String(i).padStart(32,"0");
      data.spots[id]={name:"BTN"+i,actions:[{id:"f",name:"Fold",color:"#123456"}],context:{a:"x".repeat(2000),b:"я".repeat(2000),c:"中".repeat(2000)}};
      data.answers.push({id,roll:0,combo:"AcAd",hand:"AA",choice:"f",mix:{f:100000000}});
    }
    const waiting=new Map();let seq=987000;
    t.result.connect((msg)=>{const [key,value,error]=JSON.parse(msg); const pending=waiting.get(key);
      if(!pending)return; waiting.delete(key); if(error) pending.reject(Error(error));else pending.resolve(value)});
    const send=(action,payload)=>new Promise((resolve,reject)=>{
      const key=++seq;const msg=JSON.stringify([key,"strategy_lab",{action,...payload}]);
      if(msg.length>1048576)throw Error("oversized packet "+msg.length);
      sizes.push(msg.length);waiting.set(key,{resolve,reject});t.send(msg);
    });
    const key=await exports.persistSession(send,"Training Review",data);
    const got=await send("study_session",{id:key}), index=await send("study_index",{});
    if(got.answers.length!==200 || Object.keys(got.spots).length!==200 || index.total!==1)throw Error("bad history");
    for(let i=0;i<200;i++){
      const id=data.answers[i].id;
      if(got.spots[id].context.c!==data.spots[id].context.c || got.answers[i].id!==id || got.answers[i].mix.f!==100000000)throw Error("roundtrip "+id);
    }
    window.storageTest="PASS: 200 spots/200 answers; wire lengths "+sizes.join(",");
    """
    JS='(()=>{window.storageTest="pending";new QWebChannel(qt.webChannelTransport,ch=>{const t=ch.objects.tracker;(async()=>{const exports={};'+compiled+'\n'+js_fixture+'})().catch(e=>{window.storageTest=String(e)})});})()'
    with tempfile.TemporaryDirectory() as work:
        os.environ['LOCALAPPDATA']=work
        os.environ['XDG_DATA_HOME']=work
        os.environ['XDG_CONFIG_HOME']=work
        import desktop
        sys.exit(desktop.main(soak=Gate()))

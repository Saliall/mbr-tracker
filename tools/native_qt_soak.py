"""Real Qt/WebEngine soak on isolated synthetic archives. Requires PySide6 and psutil."""
import argparse
from collections import defaultdict, deque
import json
import os
from pathlib import Path
from statistics import median, quantiles
from tempfile import TemporaryDirectory
from threading import Lock
from time import perf_counter

JS = r"""
(rounds=>{
window.mbrSoak={done:false,round:0,ops:0,jsErrors:0,times:{}};
const m=window.mbrSoak;
m.bridge=[];
window.mbrSoakBridge=ms=>{m.bridge.push(ms);if(m.bridge.length>800)m.bridge.shift();};
addEventListener('error',()=>m.jsErrors++);
addEventListener('unhandledrejection',()=>m.jsErrors++);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const q=s=>document.querySelector(s);
const button=(txt,root=document)=>[...root.querySelectorAll('button')].find(x=>x.textContent.trim()===txt && !x.disabled);
const wait=async(f,label)=>{
 const end=performance.now()+8000;
 while(performance.now()<end){const v=f();if(v)return v;await sleep(12);}
 throw Error('Timed out: '+label);
};
const click=async(f,label)=>{(await wait(f,label)).click(); m.ops++;};
const enter=(s,value)=>{const a=q(s);Object.getOwnPropertyDescriptor(a.tagName==='SELECT'?HTMLSelectElement.prototype: a.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype,'value').set.call(a,value);a.dispatchEvent(new Event(a.tagName==='SELECT'?'change':'input',{bubbles:true}));m.ops++;};
const mark=(label,t)=>{const d=m.times[label]??=[];d.push(performance.now()-t);if(d.length>400)d.shift();};
const nav=async(name,sel)=>{const t=performance.now();await click(()=>q('nav button[title="'+name+'"]'),name);await wait(()=>q(sel),name+' rendered');mark(name,t);};
const stage=async name=>click(()=>button(name,q('.workspace-stages')),name);
const modal=()=>q('[role="dialog"][aria-label="Databases"]');
const switchDb=async name=>{
 await click(()=>q('button[title="Manage databases"]:not(:disabled)'),'DB manager');
 const box=await wait(modal,'db dialog');
 await click(()=>button(name,box),name);await click(()=>button('Switch',box),'switch');
 await wait(()=>!modal()&&q('.workspace-database')?.title===name,'active '+name);
};
(async()=>{
 for(let i=0;i<rounds;i++){
  m.round=i;
  await stage('Rush');
  if(i%3===0){
   const b=q('select[aria-label="Buy-in"]');
   if(b&&[...b.options].some(o=>o.value==='1')) {
    enter('select[aria-label="Buy-in"]','1');
    await click(()=>button('Apply'),'apply buy-in');
    await click(()=>button('Clear'),'clear buy-in');
   }
  }
  await nav('Graphs','.desktop-graph .plotSvg');
  await click(()=>button('Chips'),'graph chips');
  await wait(()=>button('Chips')?.getAttribute('aria-pressed')==='true','chips graph');
  await nav('Player Profile','.pp-summary');
  if(i%3===0){enter('[aria-label="Profile position"]','');}
  await nav('Positions','.position-grid');
  await click(()=>button('Stats Explorer'),'stats explorer');
  await click(()=>q('button[aria-label="Stat detail VPIP"]'),'stat detail');
  await wait(()=>q('[aria-label="Stat matrix"]'),'stat matrix');
  await click(()=>button('Close detail'),'close matrix');
  await nav('Replayer','.replay .hr-felt');
  await click(()=>q('button[aria-label="Last step"]:not(:disabled)'),'last step');
  await click(()=>q('button[aria-label="First step"]:not(:disabled)'),'first step');
  if(i%2===0){
   await switchDb('Alternate soak');
   await wait(()=>q('.replay .hr-felt'),'alternate replay');
   await switchDb('Main');
  }
  await stage('Final');
  await nav('Decision Review','.decision-review');
  await click(()=>button('Scan full archive'),'review scan');
  await wait(()=>button('Open BR9900 in replay',q('.decision-review')),'review result');
  await wait(()=>button('Scan full archive'),'review finished');
  if(i%4===0){
   await nav('Decision Analysis','.night-workbench input');
   enter('[aria-label="Archived Final hand"]','BR9900');
   await click(()=>button('Load decision moments'),'decision context');
   await wait(()=>q('[aria-label="Opponent range text"]'),'range editor');
   enter('[aria-label="Opponent range text"]','KsKd,9h9d');
   await click(()=>button('Compute range equity (heads-up)'),'range analysis');
   await click(()=>button('Import hands'),'duplicate import during analysis');
   const cancel=button('Cancel calculation');
   if(cancel){cancel.click();m.ops++;m.cancelled=(m.cancelled??0)+1;}
   await wait(()=>!button('Cancel calculation'),'range analysis finished');
   await wait(()=>[...document.querySelectorAll('pre')].some(x=>x.textContent.includes('duplicates: 3')),'duplicate import verified');
   dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));
  }
  await stage('Rush');
 }
 m.done=true;
})().catch(e=>{m.error=String(e);m.done=true;});
})(ROUNDS);
"""


def stats(values):
    if not values:
        return None
    data = list(values)
    return dict(median_ms=round(median(data), 3),
                p95_ms=round(quantiles(data, n=20, method="inclusive")[-1], 3) if len(data)>1 else round(data[0],3))


class Soak:
    def __init__(self, path, fixture, rounds, idle_seconds=0, probe_trim=False):
        self.path, self.fixture, self.rounds = path, str(fixture), rounds
        self.idle_seconds=idle_seconds
        self.probe_trim=probe_trim
        self.probes=[]
        self.lock = Lock()
        self.requests = defaultdict(lambda: (deque(maxlen=400), deque(maxlen=400)))
        self.errors = defaultdict(int)
        self.samples = []
        self.serialization = deque(maxlen=800)
        self.payload_bytes = deque(maxlen=800)
        self.pending = False

    def response(self, command, error, wait, execution):
        with self.lock:
            a,b=self.requests[command]
            a.append(wait*1000)
            b.append(execution*1000)
            if error:
                message=str(error)
                tag=("cancelled" if "Cancelled" in message else "catalog_busy" if "busy or unavailable" in message else "other")
                self.errors[(command,tag)]+=1

    def serialize(self, millis, size_bytes):
        with self.lock:
            self.serialization.append(millis)
            self.payload_bytes.append(size_bytes)

    def start(self, app, window, page, bridge, lane, analysis):
        import psutil
        from PySide6.QtCore import QTimer

        process=psutil.Process(os.getpid())
        start=perf_counter()
        timer=QTimer(window)
        sample=QTimer(window)
        sample.setInterval(500)
        timer.setInterval(100)
        limits=dict(normal=0,analysis=0)
        python_errors=[]
        qt_errors=[]
        import sys
        import threading
        from PySide6.QtCore import qInstallMessageHandler
        previous=qInstallMessageHandler(lambda level, context, message:
            qt_errors.append("renderer-crash" if "crash" in message.lower() else "javascript") if ("uncaught" in message.lower() or "render process crashed" in message.lower()) else None)
        old_hook,old_thread=sys.excepthook,threading.excepthook
        sys.excepthook=lambda kind,value,trace: python_errors.append(kind.__name__)
        threading.excepthook=lambda a: python_errors.append(a.exc_type.__name__)

        def memory():
            procs=[process,*process.children(recursive=True)]
            rss=[0,0]
            resources=[0,0]
            threads=[0,0]
            for i,p in enumerate(procs):
                k=int(i>0)
                try:
                    rss[k]+=p.memory_info().rss
                    threads[k]+=p.num_threads()
                    resources[k]+=(p.num_handles() if os.name=="nt" else p.num_fds())
                except (psutil.Error,OSError):
                    continue
            queues=[lane.metrics(),analysis.metrics()]
            for key,metric in zip(limits,queues):
                limits[key]=max(limits[key],metric["queued"]+metric["running"])
            self.samples.append(dict(t=round(perf_counter()-start,3),parent_rss=rss[0],child_rss=rss[1],
                                     processes=len(procs),threads=threads,descriptors_or_handles=resources,
                                     queued=queues))

        def complete(payload):
            self.pending=False
            if payload:
                state=json.loads(payload)
                if state["done"]:
                    if self.idle_seconds and not state.get("error"):
                        timer.stop()
                        probe("before_idle")
                        QTimer.singleShot(self.idle_seconds*1000,lambda:idle_finished(state))
                    else:
                        finish(state)

        def probe(name):
            memory()
            processes=[process,*process.children(recursive=True)]
            private=[0,0]
            for i,current in enumerate(processes):
                try:
                    private[int(i>0)]+=current.memory_full_info().uss
                except (psutil.Error,OSError,AttributeError):
                    continue
            self.probes.append(dict(name=name,private_rss=private,**self.samples[-1]))

        def idle_finished(state):
            probe("after_idle")
            if self.probe_trim:
                import ctypes
                import gc
                gc.collect()
                try:
                    ctypes.CDLL(None).malloc_trim(0)
                except AttributeError:
                    pass
                probe("after_gc_and_allocator_trim")
            finish(state)

        def finish(state):
            timer.stop()
            sample.stop()
            memory()
            with self.lock:
                requests={k:dict(wait=stats(a),backend=stats(b)) for k,(a,b) in self.requests.items()}
                errors={k+":"+tag:v for (k,tag),v in self.errors.items()}
                serialization=stats(self.serialization)
                payload_max=max(self.payload_bytes,default=0)
            bridge_times=stats(state.pop("bridge",[]))
            state["frontend_dom_ready"]={k:stats(v) for k,v in state.pop("times",{}).items()}
            self.path.write_text(json.dumps(dict(**state,elapsed=round(perf_counter()-start,3),
                samples=self.samples,queue_peaks=limits,requests=requests,bridge_errors=errors,
                serialization=serialization,payload_max_bytes=payload_max,idle_probes=self.probes,
                bridge_delivery_including_js_parse=bridge_times,
                python_errors=python_errors,qt_errors=qt_errors)),encoding="utf-8")
            sys.excepthook,threading.excepthook=old_hook,old_thread
            qInstallMessageHandler(previous)
            if state.get("error") or python_errors or qt_errors or state.get("jsErrors"):
                app.exit(3)
            else:
                window.close()

        launched=False
        def tick():
            nonlocal launched
            if self.pending:
                return
            self.pending=True
            if not launched:
                page.runJavaScript("Boolean(document.querySelector('[data-page=Overview]'))", beginning)
            else:
                page.runJavaScript("window.mbrSoak ? JSON.stringify(window.mbrSoak) : ''", complete)

        def beginning(ready):
            nonlocal launched
            self.pending=False
            if ready:
                launched=True
                page.runJavaScript(JS.replace("ROUNDS",str(self.rounds)))
        def bounded_timeout():
            if timer.isActive():
                finish(dict(done=True,error="time budget exhausted"))
        memory()
        sample.timeout.connect(memory)
        timer.timeout.connect(tick)
        QTimer.singleShot(1000*min(900,max(50,self.rounds*4)),bounded_timeout)
        sample.start()
        timer.start()


def main():
    from desktop import main as launch, run
    from tests.fixtures import allin, walk
    from tests.test_night_analyzer import river

    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rounds",type=int,required=True)
    p.add_argument("--idle-seconds",type=int,default=0)
    p.add_argument("--probe-trim",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if not 1<=a.rounds<=800:
        p.error("Use 1–800 rounds")
    if not 0<=a.idle_seconds<=120 or (a.probe_trim and not a.idle_seconds):
        p.error("Idle probe is 0–120 seconds; trimming requires an idle phase")
    with TemporaryDirectory(prefix="mbr-native-soak-") as home:
        os.environ["LOCALAPPDATA"]=home
        primary=Path(home)/"primary.txt"
        alternate=Path(home)/"alternate.txt"
        primary.write_text(walk(1)+"\n"+allin(2)+"\n"+river().replace("#BR9:", "#BR9900:"), encoding="utf-8")
        alternate.write_text(walk(1).replace("As Ad","Kh Kd"),encoding="utf-8")
        run("import",[primary])
        key=run("database",dict(action="create",name="Alternate soak"))
        run("database",dict(action="switch",key=key))
        run("import",[alternate])
        run("database",dict(action="switch",key=1))
        raise SystemExit(launch(soak=Soak(a.output,primary,a.rounds,a.idle_seconds,a.probe_trim)))


if __name__=="__main__":
    main()

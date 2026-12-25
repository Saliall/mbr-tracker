"""Rendered desktop / production bridge regression. Supply isolated LOCALAPPDATA, raw ZIP and private output path.
This harness never prints IDs, cards, player names or screenshots."""
import argparse
import json
import os
import re
import sys
import time
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))


def raw_sample(path):
    # Positively proven 5 seats at a 5-max table; no tracker stage inference.
    keep={}
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            if not i.filename.lower().endswith(".txt"):
                continue
            text=z.read(i).decode("utf-8-sig",errors="replace")
            for h in re.split(r"(?m)(?=^Poker Hand #BR)",text):
                lines=h.splitlines()
                if len(lines)<3 or not re.match(r"^Poker Hand #BR\d+:",lines[0]) or "5-max" not in lines[1]:
                    continue
                pre=h.split("*** HOLE CARDS ***",1)[0]
                if len(re.findall(r"(?m)^Seat \d+: .+? \([\d,]+ in chips\)",pre))!=5:
                    continue
                hh=re.match(r"Poker Hand #(BR\d+):",lines[0])[1]
                stamp=re.search(r"\d{4}/\d\d/\d\d \d\d:\d\d:\d\d",lines[0])[0]
                keep[hh]=stamp
    seq=sorted(keep);seq.sort(key=keep.get,reverse=True)
    return seq


class Gate:
    language="en"
    def __init__(self,args,expected):
        self.args=args;self.expected=expected;self.requests=Counter()
    def response(self,kind,error,queued,elapsed):
        self.requests[kind]+=1
    def serialize(self,*_): pass
    def start(self,app,window,page,*_):
        from PySide6.QtCore import QEventLoop,QPoint,Qt,QTimer
        from PySide6.QtTest import QTest
        facts={}
        window.resize(1600,1000)
        def pause(ms):
            loop=QEventLoop();QTimer.singleShot(ms,loop.quit);loop.exec()
        def js(code):
            got=[];loop=QEventLoop()
            def done(value):got.append(value);loop.quit()
            timer=QTimer();timer.setSingleShot(True);timer.timeout.connect(loop.quit);timer.start(10000)
            page.runJavaScript("JSON.stringify(("+code+"))",done)
            if not got:loop.exec()
            timer.stop()
            if not got:raise AssertionError("renderer blocked")
            return json.loads(got[0]) if got[0] else None
        def wait(f,label,limit=35):
            end=time.monotonic()+limit
            while time.monotonic()<end:
                x=f()
                if x:return x
                pause(45)
            raise AssertionError(label)
        def q(selector):return f"document.querySelector({json.dumps(selector)})"
        def click(selector):
            xy=wait(lambda:js("""(()=>{const e=%s;if(!e||e.disabled)return null;e.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});
            const r=e.getBoundingClientRect(),x=Math.round(r.x+r.width/2),y=Math.round(r.y+r.height/2);
            return e.contains(document.elementFromPoint(x,y))?[x,y]:null})()"""%q(selector)),"control not clickable "+selector)
            QTest.mouseClick(window.focusProxy() or window,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(*xy))
            pause(55)
        def nav(name):click('[data-workspace="'+name+'"]')
        def field(selector,val):
            assert js("""(()=>{const e=%s;if(!e||e.disabled)return false;const p=e.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;
            Object.getOwnPropertyDescriptor(p,'value').set.call(e,%s);e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));return e.value=== %s})()"""%(q(selector),json.dumps(val),json.dumps(val))),"field unavailable"
        def check(name,fn):
            try:
                t=time.monotonic();details=fn() or {};facts[name]={"pass":True,**details,"seconds":round(time.monotonic()-t,3)}
            except Exception as e:
                facts[name]={"pass":False,"error":str(e) or type(e).__name__}
            print(name, json.dumps(facts[name]),flush=True)
        def walk():
            root='.tracker-hands .archive-history'
            rows=root+" tbody tr"
            def ids():return js("[...document.querySelectorAll("+json.dumps(rows)+")].map(r=>r.cells[1].innerText.trim())")
            def ready():wait(lambda:js("!!document.querySelector('.workspace-page')"),"no desktop shell")
            def history():
                nav("Hands")
                wait(lambda:bool(ids()),"empty starting list")
            def inverted(lo,hi):
                history();panel=".research-panel"
                if not js(q(panel)+".open"):click(panel+" summary")
                prefix=".research-popup input[aria-label="
                field(prefix+json.dumps(lo)+"]","25");field(prefix+json.dumps(hi)+"]","5")
                bad=js(q(".research-options button[type=submit]")+".disabled")
                # If enabled, actually submit; confirm misleading empty report (not just a stale enabled button).
                if not bad:
                    click(".research-options button[type=submit]")
                    wait(lambda:"0" in (js(q(root+" strong")+"?.textContent") or "") and ids()==[],"bad range did not render as zero")
                    click(".filter-actions button[type=button]")
                    raise AssertionError("impossible interval applied as a valid empty cohort")
                assert js("!!document.querySelector('.filter-error[role=alert]')"),"invalid draft not explained"
                field(prefix+json.dumps(hi)+"]","25")
                assert not js(q(".research-options button[type=submit]")+".disabled"),"inclusive equal endpoints rejected"
                field(prefix+json.dumps(lo)+"]","");field(prefix+json.dumps(hi)+"]","")
                click(panel+" summary")
                return {"inverted_rejected":True,"equal_allowed":True}
            def stack_sort():
                nav("Positions");click(".positions-stacks .workspace-stages button:last-child")
                target=".cross-grid";wait(lambda:bool(js(q(target+" tbody tr")+"?.children.length")),"no cross table")
                def vals():
                    return js("[...document.querySelectorAll('.cross-grid tbody tr')].map(r=>[r.cells[0].innerText.trim(),r.cells[1].innerText.trim()])")
                def numeric(label):return -1 if label.startswith('<') else float(re.match(r"\d+(?:[.,]\d+)?",label)[0].replace(',','.'))
                def bands():return [numeric(b) for _,b in vals() if b[0].isdigit() or b.startswith('<')]
                v=bands();assert len(set(v))>1 and len({p for p,_ in vals()})>1,"not a discriminating fixture"
                click(target+" th:nth-child(2) button")
                v=bands()
                assert v==sorted(v,reverse=True),"Stack band ↓ grouped by position rather than global depth"
                click(target+" th:nth-child(2) button")
                v=bands();assert v==sorted(v),"Stack band ↑ not ascending"
                click(target+" th:nth-child(1) button")
                order=["UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB","—"]
                p=[order.index(x) for x,_ in vals()]
                assert p==sorted(p),"Position ↑ not ascending"
                return {"rows":len(vals()),"distinct_bands":len(set(v))}
            def boundary():
                history()
                click(".hand-filters summary")
                field('.hand-filters select[aria-label="Hand filter seats"]',"5")
                click(".hand-filters summary")
                seq=self.expected
                assert len(seq)>102
                wait(lambda:ids()==seq[:100],"first page differs from original ZIP")
                click(root+" .analysis-toolbar:first-child > button:last-child")
                wait(lambda:ids()==seq[100:200],"page 2 differs from original ZIP")
                click(rows+" .replay-shortcut")
                wait(lambda:js(q(".ix-list-item[aria-current=true]")+"?.dataset.handId")==seq[100],"replay page 2 lost selection")
                click('.hr-neighbor[aria-label="Previous hand"]')
                wait(lambda:js(q(".hr-heading h2")+"?.textContent")==seq[99],"previous failed across page boundary")
                js("(()=>{window.__uxClicks=[];document.addEventListener('click',e=>window.__uxClicks.push([e.target.closest('button')?.getAttribute('aria-label')]));return true})()")
                click('.hr-neighbor[aria-label="Next hand"]')
                try:
                    wait(lambda:js(q(".hr-heading h2")+"?.textContent")==seq[100],"next failed across page boundary",5)
                except AssertionError:
                    cur=js(q(".hr-heading h2")+"?.textContent")
                    print("boundary diagnostic",seq.index(cur) if cur in seq else None, js("window.__uxClicks"),js("[...document.querySelectorAll('.hr-lookup [role=alert]')].map(e=>e.textContent)"),flush=True)
                    raise
                return {"raw_cohort":len(seq),"exact_page_ids":200,"two_boundary_neighbors":True}
            def back():
                history()
                click(rows+" .replay-shortcut")
                wait(lambda:bool(js(q(".hr-arena")+"?.offsetWidth")),"no arena")
                nav("Graphs")
                click('.hr-heading button[aria-label="Back to Hands"]')
                actual=js(q(".workspace-page")+".dataset.page")
                if actual!="Hands":raise AssertionError("Back to Hands left player on "+str(actual))
                wait(lambda:len(ids())>0,"origin list page lost")
                return {"origin_restored":True}
            def rapid():
                history()
                sel='.workspace-stages[aria-label="Game stage"] button'
                start=time.monotonic()
                for i in range(self.args.cycles):
                    for j in [1,0,1,0]:
                        assert js("(()=>{const b=document.querySelectorAll("+json.dumps(sel)+")["+str(j)+"];b.click();return true})()")
                        pause(38 if j==1 else 120)
                    wait(lambda:len(ids())==100,"final page did not settle")
                    # Strictly proved raw five-dealt scope after each burst.
                    click(".hand-filters summary");field('.hand-filters select[aria-label="Hand filter seats"]',"5")
                    click(".hand-filters summary")
                    wait(lambda:ids()==self.expected[:100],"superseded selection shown after burst")
                return {"bursts":self.args.cycles,"stage_switches":4*self.args.cycles,"exact_rank_comparisons":100*self.args.cycles,"elapsed_seconds":round(time.monotonic()-start,2)}
            try:
                ready()
                if not self.args.only_stress:
                    check("global_net_bounds",lambda:inverted("Net min","Net max"))
                    check("global_delta_bounds",lambda:inverted("Net minus EV min","Net minus EV max"))
                    check("stack_cross_sort",stack_sort)
                    check("paging",boundary)
                    if js("!!document.querySelector('.floating-replay-title')"):click('.floating-replay-title button:last-child')
                    check("back_to_origin",back)
                    if js("!!document.querySelector('.floating-replay-title')"):click('.floating-replay-title button:last-child')
                check("rapid_stage_and_selection",rapid)
            except Exception as e:facts["setup"]={"pass":False,"error":str(e)}
            result={"cases":facts,"bridge_requests":dict(self.requests)}
            self.args.output.write_text(json.dumps(result,indent=2)+"\n")
            app.exit(int(not all(x["pass"] for x in facts.values())))
        QTimer.singleShot(500,walk)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--archive",required=True,type=Path);p.add_argument("--output",required=True,type=Path)
    p.add_argument("--cycles",type=int,default=5);p.add_argument("--only-stress",action="store_true");args=p.parse_args()
    if not os.getenv("LOCALAPPDATA"):p.error("Use an isolated LOCALAPPDATA with the input archive imported")
    import desktop
    sys.exit(desktop.main(soak=Gate(args,raw_sample(args.archive))))

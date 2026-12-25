"""Rendered desktop / production bridge regression. Supply isolated LOCALAPPDATA, raw ZIP and private output path.
This harness never prints IDs, cards, player names or screenshots."""
import argparse
import io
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


def documents(path):
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            if i.filename.lower().endswith(".zip"):
                yield from documents(io.BytesIO(z.read(i)))
            elif i.filename.lower().endswith(".txt"):
                yield z.read(i).decode("utf-8-sig",errors="replace")


def raw_sample(path):
    # Positively proven 5 seats at a 5-max table; no tracker stage inference.
    keep={}
    for text in documents(path):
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
            assert js("""(()=>{const e=%s;if(!e||e.disabled)return false;const p=e.tagName==='SELECT'?HTMLSelectElement.prototype:e.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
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
                wait(lambda:bool(js(q(".hr-arena")+"?.offsetWidth")),"previous hand not yet rendered")
                click('.hr-neighbor[aria-label="Next hand"]')
                wait(lambda:js(q(".hr-heading h2")+"?.textContent")==seq[100],"next failed across page boundary")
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
            def imported(patch,valid=False):
                nav("Hands");panel=".research-panel"
                click(".filter-actions button[type=button]")
                field(".filter-buyin select","1")
                click(".filter-actions button[type=submit]")
                wait(lambda:js(q(".filter-buyin")+".dataset.applied")=="true" and bool(ids()),"sentinel $1 scope absent")
                before=ids()
                if not js(q(panel)+".open"):click(panel+" summary")
                trans=".research-options details:has(textarea)"
                if not js(q(trans)+".open"):click(trans+" > summary")
                basic={"position":"","min_bb":"","max_bb":"","buyin":"","date_from":"","date_to":"","level":"","bb_from":"","bb_to":"",**patch}
                field(trans+" textarea",json.dumps({"version":1,"stage":"rush","basic":basic,"research":{}}))
                click(trans+" button:last-child")
                flagged=js(q(".research-options [role=alert]")+"?.textContent")
                if valid:
                    assert not flagged,"valid complete preset rejected"
                    for key,value in patch.items():
                        ctl=".filter-"+key+" :is(select,input)"
                        # Nonstandard positive limit, typed exactly; keep digits after the 16th.
                        expected=value.replace(",",".") if key=="buyin" else value
                        assert js(q(ctl)+".value")==expected,"valid "+key+" not visible"
                    assert js(q(".wb-scope")+"?.textContent.trim().startsWith('2')"),"scope not updated"
                    click(".filter-actions button[type=button]")
                    return {"positive_controls_applied":len(patch)}
                now=js(q(".filter-buyin select")+".value")
                if not flagged:
                    raise AssertionError("invalid preset accepted; sentinel $1 "+("preserved" if now=="1" else "lost"))
                assert now=="1" and js(q(".filter-buyin")+".dataset.applied")=="true" and ids()==before,"invalid preset changed ranked scope"
                click(panel+" summary")
                return {"rejected_before_application":True,"active_limit_preserved":True,"ranked_page_preserved":True}
            def scaled(n):
                assert n>521739
                history()
                wait(lambda:ids()==[f"BR{10000000+i}" for i in range(100)],"fictional first page mismatch",90)
                click(rows+" .replay-shortcut")
                wait(lambda:js(q(".ix-list-item[aria-current=true]")+"?.dataset.handId")=="BR10000000","initial synthetic cursor")
                height=js(q(".ix-list-track")+".offsetHeight")
                assert height<n*46,"fixture did not activate scaled scrolling"
                mounted=[]; exact=0
                for frac in [1.0,0.5,0.0,1.0]:
                    js("(()=>{const e="+q(".ix-list-scroll")+";e.scrollTop=(e.scrollHeight-e.clientHeight)*"+str(frac)+";return true})()")
                    target=n-1 if frac==1 else 0 if frac==0 else n//2
                    sel=f'.ix-list-item[data-hand-index="{target}"]'
                    wait(lambda:js(q(sel)+"?.dataset.handId")==f"BR{10000000+target}","deep virtual row mismatch",90)
                    visible=js("[...document.querySelectorAll('.ix-list-item')].map(e=>[+e.dataset.handIndex,e.dataset.handId])")
                    assert visible and all(id_==f"BR{10000000+j}" for j,id_ in visible)
                    mounted.append(len(visible));exact+=len(visible)
                    click(sel)
                    wait(lambda:js(q(".hr-heading h2")+"?.textContent")==f"BR{10000000+target}" and bool(js(q(".hr-arena")+"?.offsetWidth")),"deep replay mismatch",90)
                assert max(mounted)<100
                assert js(q('.hr-neighbor[aria-label="Next hand"]')+".disabled"),"cursor continued beyond source"
                return {"rows":n,"logical_track_px":46*n,"rendered_track_px":height,"inspected_anchors":4,"exact_visible_index_id_comparisons":exact,"mounted_rows":mounted,"last_next_disabled":True}
            def late(error):
                nav("Hands")
                if js(q('.hand-filters')+".open"):click(".hand-filters summary")
                click(".hand-filters summary")
                field('.hand-filters select[aria-label="Hand filter seats"]',"5")
                click(".hand-filters summary")
                wait(lambda:ids()==self.expected[:100],"starting page mismatch")
                search=root+" input[type=search]"
                installed=js("""(()=>{const t=qt.webChannelTransport,prev=t.onmessage;
                if(typeof prev!=='function')return false;
                const g=window.__auditLate={held:null,used:false,release:err=>{
                  if(!g.held)return false;const msg=g.held;
                  if(err){const a=JSON.parse(msg.args[0]);a[1]=null;a[2]='Synthetic delayed read failure';msg.args[0]=JSON.stringify(a)}
                  prev.call(t,{data:JSON.stringify(msg)});t.onmessage=prev;return true}};
                t.onmessage=function(ev){const msg=typeof ev.data==='string'?JSON.parse(ev.data):ev.data;
                 if(!g.used&&msg.type===1&&typeof msg.args?.[0]==='string'){
                  let a;try{a=JSON.parse(msg.args[0])}catch{}
                  if(a?.[1]?.count===1&&Array.isArray(a[1].rows)){g.held=msg;g.used=true;return}}
                 return prev.call(t,ev)};return true})()""")
                assert installed,"transport timing harness unavailable"
                field(search,self.expected[21])
                wait(lambda:js("!!window.__auditLate.held"),"no matching original eligible payload")
                assert ids()==[],"old clickable rows under waiting state"
                field(search,self.expected[37])
                wait(lambda:ids()==[self.expected[37]],"new query did not beat held reply")
                assert js("window.__auditLate.release("+str(error).lower()+")")
                pause(160)
                assert ids()==[self.expected[37]],"obsolete query displaced settled response"
                assert not js("!!document.querySelector('.archive-history [role=alert]')"),"obsolete error surfaced"
                field(search,"");wait(lambda:ids()==self.expected[:100],"source restore failed")
                return {"held_real_reply":True,"late_error":error,"old_rows_clickable":False}
            def switch_archive():
                history()
                assert self.args.alternate_cards
                needle=self.expected[0]
                search=root+" input[type=search]"
                def opened():
                    field(search,needle)
                    wait(lambda:ids()==[needle],"same ID not found in active archive")
                    click(rows+" .replay-shortcut")
                    wait(lambda:js(q(".ix-list-item[aria-current=true]")+"?.dataset.handId")==needle,"same ID not selected")
                    click(".hr-heading .btn.ml-auto")
                    return wait(lambda:js(q(".ix-replay-main pre")+"?.textContent"),"no raw replay")
                def switch(name):
                    click(".db-launcher")
                    click('.db-entry[aria-label="'+name+'"]')
                    click(".db-inspector-title button")
                    wait(lambda:js(q(".workspace-database")+"?.textContent")==name,"catalogue switch not confirmed")
                    assert not js("!!document.querySelector('.floating-replayer')"),"previous archive replay remained"
                    wait(lambda:bool(js(q(search)+"?.getBoundingClientRect().width")),"source list not restored")
                original=opened();assert self.args.alternate_cards not in original.split("Dealt to Hero ",1)[1].splitlines()[0]
                switch("Audit two alternate");alt=opened()
                assert "Dealt to Hero "+self.args.alternate_cards in alt and original!=alt
                switch("Main");again=opened();assert again==original
                click('.floating-replay-title button:last-child')
                return {"same_id_two_distinct_raw_histories":True,"A_B_A_exact_raw_restoration":True}
            def rapid():
                assert len(self.expected)>=200,"empty/undersized oracle cannot qualify a rendered list"
                history()
                sel='.workspace-stages[aria-label="Game stage"] button'
                start=time.monotonic(); bursts=[]; rss=[]
                for i in range(self.args.cycles):
                    tick=time.monotonic()
                    for j in [1,0,1,0]:
                        assert js("(()=>{const b=document.querySelectorAll("+json.dumps(sel)+")["+str(j)+"];b.click();return true})()")
                        pause(38 if j==1 else 120)
                    wait(lambda:len(ids())==100,"final page did not settle")
                    # Strictly proved raw five-dealt scope after each burst.
                    click(".hand-filters summary");field('.hand-filters select[aria-label="Hand filter seats"]',"5")
                    click(".hand-filters summary")
                    wait(lambda:ids()==self.expected[:100],"superseded selection shown after burst")
                    bursts.append(time.monotonic()-tick)
                    if Path("/proc/self/status").is_file():
                        rss.append(int(re.search(r"VmRSS:\s+(\d+)",Path("/proc/self/status").read_text())[1]))
                return {"median_burst_s":round(sorted(bursts)[len(bursts)//2],3),"p95_burst_s":round(sorted(bursts)[int(.95*(len(bursts)-1))],3),"python_qt_host_rss_kib_first_last_peak":[rss[0],rss[-1],max(rss)] if rss else None,"bursts":self.args.cycles,"stage_switches":4*self.args.cycles,"exact_rank_comparisons":100*self.args.cycles,"elapsed_seconds":round(time.monotonic()-start,2)}
            try:
                ready()
                if self.args.preset_only:
                    for case,patch in [("nonexistent_date",{"date_from":"2026-02-31"}),("hex_stack",{"min_bb":"0x10"}),("dot_limit",{"buyin":"."}),("free_limit",{"buyin":"free"}),("zero_limit",{"buyin":"0"}),("unknown_position",{"position":"Moon"})]:
                        check(case,lambda p=patch:imported(p))
                    check("valid_leap_and_decimal",lambda:imported({"date_from":"2024-02-29","min_bb":"0.5"},True))
                    check("nonstandard_limit_position",lambda:imported({"buyin":"12,345678901234567891","position":"HJ"},True))
                    self.args.output.write_text(json.dumps({"cases":facts},indent=2)+"\n")
                    app.exit(int(not all(x["pass"] for x in facts.values())));return
                if self.args.scale_size:
                    check("scaled_virtual_replay",lambda:scaled(self.args.scale_size))
                    result={"cases":facts,"bridge_requests":dict(self.requests)}
                    self.args.output.write_text(json.dumps(result,indent=2)+"\n")
                    app.exit(int(not all(x["pass"] for x in facts.values())))
                    return
                if not self.args.only_stress:
                    check("global_net_bounds",lambda:inverted("Net min","Net max"))
                    check("global_delta_bounds",lambda:inverted("Net minus EV min","Net minus EV max"))
                    check("stack_cross_sort",stack_sort)
                    check("paging",boundary)
                    if js("!!document.querySelector('.floating-replay-title')"):click('.floating-replay-title button:last-child')
                    check("back_to_origin",back)
                    if js("!!document.querySelector('.floating-replay-title')"):click('.floating-replay-title button:last-child')
                check("late_success",lambda:late(False))
                check("late_failure",lambda:late(True))
                if self.args.alternate_cards:check("same_id_archives",switch_archive)
                check("rapid_stage_and_selection",rapid)
            except Exception as e:facts["setup"]={"pass":False,"error":str(e)}
            result={"cases":facts,"bridge_requests":dict(self.requests)}
            self.args.output.write_text(json.dumps(result,indent=2)+"\n")
            app.exit(int(not all(x["pass"] for x in facts.values())))
        QTimer.singleShot(500,walk)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path);p.add_argument("--scale-size",type=int);p.add_argument("--preset-only",action="store_true");p.add_argument("--output",required=True,type=Path)
    p.add_argument("--alternate-cards",help="Pass fixture hole cards after prepare_alt.py, isolated profile only")
    p.add_argument("--cycles",type=int,default=5);p.add_argument("--only-stress",action="store_true");args=p.parse_args()
    if not os.getenv("LOCALAPPDATA"):p.error("Use an isolated LOCALAPPDATA with the input archive imported")
    if not (args.archive or args.scale_size):p.error("Provide --archive or --scale-size")
    import desktop
    sys.exit(desktop.main(soak=Gate(args,raw_sample(args.archive) if args.archive else [])))

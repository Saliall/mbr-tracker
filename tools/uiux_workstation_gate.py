"""Inspect a running desktop WebEngine, not the browser demo.

Use only an isolated, pre-imported QA database (LOCALAPPDATA) and a private
output directory. Screen PNGs may contain hand IDs and private file paths.
Never publish captures taken against a user's original archive.
Usage: python tools/uiux_workstation_gate.py --output /tmp/qa --width 1366 --height 768
"""
import argparse
import json
import os
import re
import sqlite3
from contextlib import closing
import sys
import time
import traceback
from pathlib import Path

PAGES = ("Overview", "Graphs", "Sessions", "Positions", "Player Profile",
         "Tournaments", "Rush → Final", "Hands", "Decision Analysis",
         "Decision Review", "Leak Tracker", "Settings", "Compare & practice")
JS_VISIBLE = """e=>!!e&&!!e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'&&(!e.closest('details:not([open])')||!!e.closest('summary'))"""
QUERY = """(s)=>[...document.querySelectorAll(s)].find(%s)""" % JS_VISIBLE


class Gate:
    language = "ru"

    def __init__(self, args):
        self.args = args
        self.results = {"size": [args.width,args.height], "screens": [], "checks": []}

    def response(self, *args):
        pass

    def serialize(self, *args):
        pass

    def start(self, app, window, page, bridge, normal, analysis):
        from PySide6.QtCore import QEventLoop, QPoint, QTimer, Qt
        from PySide6.QtTest import QTest
        output = self.args.output
        output.mkdir(exist_ok=True, parents=True)
        window.resize(self.args.width, self.args.height)
        window.raise_()
        window.activateWindow()
        def js(code):
            # Keep JS data limited to the caller's explicit expression.
            pending=QEventLoop()
            val=[]
            def complete(x):
                val.append(x)
                pending.quit()
            page.runJavaScript("JSON.stringify(("+code+"))", complete)
            timer=QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(pending.quit)
            timer.start(8000)
            if not val:
                pending.exec()
            timer.stop()
            if not val:
                raise TimeoutError("JS page unresponsive")
            return json.loads(val[0]) if val[0] else None
        def wait(expr, seconds=10):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                val=js(expr)
                if val:
                    return val
                QTest.qWait(85)
            raise AssertionError("Timeout waiting for "+expr[:200])
        def q(selector):
            return "("+QUERY+")("+json.dumps(selector)+")"
        def click(selector, text=None, key=None, ensure=True):
            which=q(selector) if text is None else ("[...document.querySelectorAll("+json.dumps(selector)+")].find(e=>e.getClientRects().length&&e.textContent.trim()==="+json.dumps(text)+")")
            expr="(()=>{const e="+which+";if(!e||e.disabled)return null;e.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});const r=e.getBoundingClientRect();const x=Math.round(r.x+r.width/2),y=Math.round(r.y+r.height/2);const hit=document.elementFromPoint(x,y);return {x,y,hit:hit&&e.contains(hit),over:hit?.className.toString().slice(0,100)};})()"
            pos=wait(expr) if ensure else js(expr)
            if not pos:
                return False
            if not pos["hit"]:
                raise AssertionError(f"Pointer intercepted at {selector} {pos}")
            target=window.focusProxy() or window
            if key:
                QTest.keyClick(target,key)
            else:
                QTest.mouseClick(target, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,QPoint(pos["x"],pos["y"]))
            QTest.qWait(100)
            return True
        def step(name,f):
            try:
                result=f()
                self.results["checks"].append({"name":name,"ok":True,"facts":result})
                return result
            except Exception as exc:
                self.results["checks"].append({"name":name,"ok":False,"error":str(exc)})
                return None
        def shot(name):
            # Real requests are debounced and bridged to worker lanes. A rendered
            # title and empty page are not a finished screenshot.
            until=time.monotonic()+26
            settled=None
            while time.monotonic()<until:
                metrics=normal.metrics()
                pending=js(r"""(()=>{const dialog=[...document.querySelectorAll('[role=dialog]')].find(e=>e.getClientRects().length);
                    const root=dialog||document.querySelector('.workspace-page')||document.body, walk=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
                    const re=/(?:Загружаем|Загружаю|Загрузка|Выполняется|Loading|Working)[^\n…]{0,80}(?:…|\.\.\.)/i;
                    for(let n=walk.nextNode();n;n=walk.nextNode()){if(!re.test(n.textContent))continue;
                      const range=document.createRange();range.selectNodeContents(n);const r=range.getBoundingClientRect();
                      if(r.height&&r.width&&r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth){const x=Math.min(innerWidth-1,Math.max(1,r.left+1)), y=Math.min(innerHeight-1,Math.max(1,r.top+1));const hit=document.elementFromPoint(x,y);if(hit&&(n.parentElement.contains(hit)||hit.contains(n.parentElement)))return n.textContent.slice(0,120);}}
                    return false;})()""")
                if not pending and not metrics['running'] and not metrics['queued']:
                    if settled is None:
                        settled=time.monotonic()
                    if time.monotonic()-settled>0.42:
                        break
                else:
                    settled=None
                QTest.qWait(90)
            else:
                raise AssertionError(f"Page did not settle: {name}: {pending} {metrics}")
            QTest.qWait(120)
            assert window.grab().save(str(output/(name+".png")))
            data=js("""(()=>({width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,
                h1:document.querySelector('h1')?.innerText,alerts:[...document.querySelectorAll('[role=alert]')].filter(e=>e.getClientRects().length).map(e=>e.innerText.slice(0,180)),page:document.querySelector('[data-page]')?.dataset.page,
                activeNav:[...document.querySelectorAll('[data-workspace][aria-current=page]')].filter(e=>e.getClientRects().length).map(e=>e.dataset.workspace),
                mainTop:Math.round((document.querySelector('.workspace-page')?.getBoundingClientRect().top??0)),
                countChart:document.querySelectorAll('svg[role=img],.chart').length}))()""")
            self.results["screens"].append({"file":name+".png",**data})
            assert data["documentWidth"]<=data["width"]+2, (name,data)
            assert not data["alerts"],(name,data["alerts"])
        def nav(name):
            btn='[data-workspace='+json.dumps(name,ensure_ascii=False)+']'
            if not js("!!"+q(btn)):
                click('.workspace-more summary')
            click(btn)
            wait("document.querySelector('.workspace-page')?.dataset.page==="+json.dumps(name))
            QTest.qWait(320)
        def walk():
            try:
                wait("document.querySelector('.workspace-page')?.dataset.page==='Overview'",20)
                for i,name in enumerate(PAGES):
                    slug=re.sub("[^a-z]+","-",name.lower()).strip("-")
                    step("screen:"+name,lambda name=name,i=i,slug=slug: (nav(name),shot(f"{i+1:02d}-{slug}")) and True)
                def matrix():
                    nav("Player Profile")
                    tag='[data-profile-cell="RFI"][data-profile-cell-position="BTN"]'
                    wait("!!"+q(tag))
                    public=js(q(tag)+".innerText")
                    tip=js(q(tag)+".getAttribute('data-stat-tooltip')")
                    assert tip and not re.search(r'\b\d+\s*/\s*\d+\b',public), "Permanent or absent sample"
                    click(tag)
                    wait("!!"+q('.profile-detail-pane [data-holding]'))
                    size=js("document.querySelector('.profile-detail-pane .stat-matrix').querySelectorAll('[data-holding]').length")
                    assert size==169
                    valid=js("[...document.querySelectorAll('.profile-detail-pane [data-holding]')].filter(b=>Number(b.dataset.frequency)>0).sort((a,b)=>Number(Number(a.dataset.frequency)===100)-Number(Number(b.dataset.frequency)===100)||a.getBoundingClientRect().top-b.getBoundingClientRect().top).map(b=>b.dataset.holding)[0]")
                    assert valid
                    click('.profile-detail-pane [data-holding="'+valid+'"]')
                    hand='.profile-detail-pane .profile-hand-list .profile-replay-start'
                    wait("!!"+q(hand))
                    ident=js(q(hand)+".getAttribute('aria-label')")
                    # Compare the selected row to stored source stats, not to the
                    # same UI bridge method that populated this table.
                    from store import db_path
                    ranks="23456789TJQKA"
                    def holding_class(cards):
                        a,b=json.loads(cards)
                        if ranks.index(b[0])>ranks.index(a[0]):
                            a,b=b,a
                        return a[0]+b[0]+("" if a[0]==b[0] else "s" if a[1]==b[1] else "o")
                    with closing(sqlite3.connect(db_path().resolve().as_uri()+'?mode=ro',uri=True)) as connection:
                        rows=list(connection.execute("SELECT h.id,p.cards,s.hits,s.opps FROM hands h JOIN players p ON p.hand_id=h.id AND p.name='Hero' JOIN stats s ON s.hand_id=h.id AND s.name=p.name AND s.stat='RFI' WHERE h.stage='rush' AND p.position='BTN' AND s.opps>0 ORDER BY h.played DESC,h.id"))
                    counted=str(sum(z[2] for z in rows))+"/"+str(sum(z[3] for z in rows))
                    assert counted in str(js(q(tag)+".getAttribute('aria-label')")) or counted in tip.replace(' ',''), "Tooltip sample mismatch"
                    hand_rows=[z for z in rows if z[1] and len(json.loads(z[1]))==2 and holding_class(z[1])==valid]
                    sizes={}
                    for idx,mode in ((1,"hits"),(2,"opportunities"),(3,"missed")):
                        if mode!="hits":
                            click(f".profile-outcomes button:nth-of-type({idx})")
                        active='.profile-detail-pane .profile-hand-list[data-profile-outcome="'+mode+'"]'
                        wait("!!"+q(active))
                        wait("!"+q(active+' p[role="status"]')+"&&!"+q(active+' p[role="alert"]'))
                        # An empty mode has an explanatory status as a div with
                        # its own content; it is not an outstanding request.
                        expect=[z[0] for z in hand_rows if mode=='opportunities' or mode=='hits' and z[2]>0 or mode=='missed' and z[3]>z[2]][:100]
                        observed=js("[...document.querySelectorAll("+json.dumps(active+" .profile-hand-id")+")].map(x=>x.textContent.trim())")
                        assert observed==expect, f"Source selection mismatch in {mode}: {len(observed)} versus {len(expect)}"
                        sizes[mode]=len(expect)
                    click('.profile-outcomes button:nth-of-type(1)')
                    wait("!!"+q(hand))
                    shot("13-matrix")
                    click(hand)
                    wait("!!"+q('.floating-replayer .hr-arena'))
                    title=js(q('.floating-replayer')+".innerText")
                    assert ident.split()[-1] in title,"Replay hand differs"
                    click('.floating-replayer .hr-controls button:nth-last-of-type(2)')
                    wait("Number("+q('.floating-replayer input[type=range]')+".value)>0")
                    shot("14-replayer")
                    click('.floating-replay-title button:last-child')
                    wait("!"+q('.floating-replayer'))
                    assert js("!!"+q('.profile-detail-pane .profile-hand-list[data-profile-holding="'+valid+'"]'))
                    assert js(q(hand)+".getAttribute('aria-label')")==ident
                    return {"cells":size,"holding":valid,"sampleAvailable":bool(tip),"sameHand":True,"sample":counted,"verifiedCounts":sizes}
                step("physical pointer: stat to matrix to exact hand to replay and back",matrix)
                step("database manager",lambda: (click('button[title="Управление базами"],button[title="Manage databases"],button[title="Базы"],button[aria-label="Базы"],.workspace-actions .nav,.database-switcher,.db-button',ensure=False) or click('button','Базы'),wait("!!"+q('[role=dialog]')),shot("15-databases"),click('[role=dialog] button[aria-label="Закрыть"]')) and True)
                if self.args.extended:
                    from uiux_workstation_paths import exercise
                    exercise(js,wait,q,click,step,nav,window)
            except Exception:
                self.results["failure"]=traceback.format_exc()
            finally:
                (output/"geometry.json").write_text(json.dumps(self.results,indent=2,ensure_ascii=False),encoding="utf-8")
                failures=[x["name"] for x in self.results["checks"] if not x["ok"]]
                print("screens",len(self.results["screens"]),"checks",len(self.results["checks"]),"failed",failures,flush=True)
                app.exit(1 if failures or self.results.get("failure") else 0)
        QTimer.singleShot(300,walk)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--width",type=int,required=True)
    parser.add_argument("--height",type=int,required=True)
    parser.add_argument("--extended",action="store_true",help="Verify redesigned filter scope and Final replay→decision→return")
    args=parser.parse_args()
    if not os.environ.get("LOCALAPPDATA"):
        parser.error("Use an isolated LOCALAPPDATA, never the default player database")
    sys.path.insert(0,str(args.source.resolve()))
    import desktop
    return desktop.main(soak=Gate(args))


if __name__=="__main__":
    sys.exit(main())

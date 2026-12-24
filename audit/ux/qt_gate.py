"""Native Linux/Windows Qt/WebEngine commercial UX audit. No private IDs are printed.
Set LOCALAPPDATA to an isolated preimported database. Tests with recorded facts
parse raw histories, not product stats or a query produced by the UI.
"""
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def raw_button_sample(db,position="BTN",min_depth=10,max_depth=80):
    """Fixed 5-max full-table Button, decision before Hero and table-wide depth.
    Text parsing is deliberately limited to this cohort; no tracker imports.
    """
    rows = []
    with sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True) as conn:
        for (raw,) in conn.execute("SELECT raw FROM hands"):
            lines = raw.splitlines()
            table = re.search(r"5-max Seat #(\d+) is the button", lines[1])
            seats = re.findall(r"^Seat (\d+): (.+?) \(([\d,]+) in chips\)", raw, re.M)
            if not table or len(seats) != 5:
                continue
            hero = next(((s, int(v.replace(",", ""))) for s, n, v in seats if n == "Hero"), None)
            if not hero or (hero[0]!=table[1] if position=="BTN" else not re.search(r"^Hero: posts big blind ",raw,re.M)):
                continue
            bb = int(re.search(r"\([\d,]+/([\d,]+)\(", lines[0])[1].replace(",", ""))
            eff = min(hero[1], max(int(v.replace(",", "")) for _, n, v in seats if n != "Hero")) / bb
            if not min_depth <= eff < max_depth:
                continue
            ident = re.search(r"#(BR\d+):", lines[0])[1]
            stamp = re.search(r"\d{4}/\d\d/\d\d \d\d:\d\d:\d\d", lines[0])[0]
            seen = set()
            moves = []
            state={"raises":0,"called_one":False,"direct_call":False,"aggressor":None,"shove":False,"active":{n for _,n,_ in seats}}
            street = 0
            for line in raw.split("*** HOLE CARDS ***", 1)[1].split("*** SUMMARY ***")[0].splitlines():
                if line.startswith("*** FLOP"): street = 1
                if line.startswith("*** TURN"): street = 2
                if line.startswith("*** RIVER"): street = 3
                if m := re.match(r"^(.+?): (folds|checks|calls|bets|raises)\b", line):
                    actor, action = m.groups()
                    if actor == "Hero": seen.add((street, action))
                    if street == 0:
                        if actor=="Hero" and action=="calls":
                            if state["raises"]==1:state["called_one"]=True
                            if state["shove"] and len(state["active"])==2 and state["aggressor"] in state["active"] and state["aggressor"]!="Hero":state["direct_call"]=True
                        if action=="folds":state["active"].discard(actor)
                        if action=="raises":state.update(raises=state["raises"]+1,aggressor=actor,shove="and is all-in" in line)
                        moves.append((actor, action))
            first = next((i for i, (n, _) in enumerate(moves) if n == "Hero"), None)
            unopened = first is not None and all(a == "folds" for _, a in moves[:first])
            rows.append((ident, stamp, unopened and moves[first][1] == "raises", seen,unopened,state["called_one"],state["direct_call"]))
    # Stable ID tiebreaker ascending even for descending date.
    rows.sort(key=lambda r:r[0])
    rows.sort(key=lambda r:r[1],reverse=True)
    return rows


class Gate:
    language = "en"
    def serialize(self,*_): pass
    def response(self,*_): pass

    def start(self,app,window,page,*_):
        from PySide6.QtCore import QEventLoop,QPoint,Qt,QTimer
        from PySide6.QtTest import QTest
        facts = {}
        window.resize(1366,768)
        def pause(ms):
            loop=QEventLoop();QTimer.singleShot(ms,loop.quit);loop.exec()
        def js(s):
            got=[]
            loop=QEventLoop()
            def done(v): got.append(v);loop.quit()
            page.runJavaScript("JSON.stringify(("+s+"))",done)
            timer=QTimer();timer.setSingleShot(True);timer.timeout.connect(loop.quit);timer.start(5000)
            if not got:loop.exec()
            timer.stop()
            if not got:raise TimeoutError("no response from GUI")
            return json.loads(got[0]) if got[0] else None
        def wait(predicate, label):
            end=time.monotonic()+12
            while time.monotonic()<end:
                x=predicate()
                if x:return x
                pause(60)
            raise AssertionError(label)
        def q(selector):return f"document.querySelector({json.dumps(selector)})"
        def click(selector,right=False):
            sel=q(selector)
            def geometry():
                return js(f"(()=>{{const e={sel};if(!e||e.disabled)return null;e.scrollIntoView({{block:'nearest'}});const r=e.getBoundingClientRect(),x=Math.round(r.x+r.width/2),y=Math.round(r.y+r.height/2);return e.contains(document.elementFromPoint(x,y))?[x,y]:null}})()")
            xy=wait(geometry,"unreachable control "+selector)
            QTest.mouseClick(window.focusProxy() or window,Qt.MouseButton.RightButton if right else Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(*xy))
            pause(55)
        def field(selector,value,command=False):
            # Real browser form input/change, not injected application state or RPC.
            sel=q(selector); v=json.dumps(value)
            ok=js(f"""(()=>{{const e={sel};if(!e||!e.checkVisibility()||e.disabled)return false;
            const proto=e.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;
            Object.getOwnPropertyDescriptor(proto,'value').set.call(e,{v});e.dispatchEvent(new Event('input',{{bubbles:true}}));e.dispatchEvent(new Event('change',{{bubbles:true}}));return e.value==={v}||({str(command).lower()}&&[...e.options].some(o=>o.value==={v}))}})()""")
            if not ok:raise AssertionError("unavailable choice: "+selector)
        def nav(name):click('[data-workspace="'+name+'"]')
        def check(name,fn):
            try:facts[name]={"pass":True,**(fn() or {})}
            except Exception:
                err=traceback.format_exc()
                facts[name]={"pass":False,"failure":err.splitlines()[-1]}
                print(name,err,flush=True)
        def walk():
            try:
                from store import db_path
                cohort=raw_button_sample(db_path())
                assert len(cohort)>0
                nav("Hands")
                field('.filter-position select','BTN');click('.study-boundaries summary')
                field('#filter-min_bb','10');field('#filter-max_bb','80')
                click('.study-boundary-pop button[type=submit]')
                click('.research-panel summary')
                field('select[aria-label="Players dealt in"]','5')
                click('.research-options button[type=submit]')
                root='.tracker-hands .archive-history'
                rows=root+' .history-grid tbody tr'
                def visible_ids():return js(f"[...document.querySelectorAll({json.dumps(rows)})].map(r=>r.cells[1].innerText.trim())")
                def verify(label,expected):
                    expect=[r[0] for r in expected]; page_size=100; total=0
                    while True:
                        page_expected=expect[total:total+page_size]
                        wait(lambda:visible_ids()==page_expected,label+": ordered IDs differ")
                        total+=len(page_expected)
                        if total>=len(expect):break
                        click(root+' .analysis-toolbar:first-child > button:last-child')
                    return {"ordered_ids":total}
                # Assert the set (including exclusion at outer bounds) + chronology,
                # not just the observed page count or equality of two UI responses.
                check("global_BTN_effective10_to80_5seats",lambda:verify("BTN/depth/5",cohort))
                def rfi():
                    click('.research-panel summary');field('select[aria-label="Preflop event"]','open')
                    click('.research-options button[type=submit]')
                    e=[r for r in cohort if r[2]]
                    v=verify("raw RFI",e)
                    if e:
                        while visible_ids() and visible_ids()[0]!=e[0][0]:
                            click(root+' .analysis-toolbar:first-child > button:nth-last-child(2)')
                            wait(lambda:visible_ids() and visible_ids()[0]==e[0][0],'first source page not restored')
                        click(rows+" .replay-shortcut")
                        try:wait(lambda:js(q('.ix-list-item[aria-current=true]')+"?.dataset.handId")==e[0][0],"wrong opening replay")
                        except AssertionError:
                            row=js(q('.ix-list-item[aria-current=true]')+"?.dataset.handId")
                            head=js(q('.hr-heading h2')+"?.innerText.trim()")
                            raise AssertionError(f"source rank: {next((i for i,r in enumerate(e) if r[0]==head),None)}; sidebar rank: {next((i for i,r in enumerate(e) if r[0]==row),None)}; alert={bool(js(q('.ix-list-error')+'?.innerText'))}")
                        rendered=js("[...document.querySelectorAll('.ix-list-item')].map(e=>[+e.dataset.handIndex,e.dataset.handId])")
                        assert rendered and all(e[i][0]==ident for i,ident in rendered)
                        v["replay_viewport_rows"]=len(rendered)
                        if len(e)>1:
                            click('.ix-list-item[data-hand-index="1"]')
                            wait(lambda:js(q('.hr-heading h2')+"?.textContent.trim()")==e[1][0],"wrong next hand")
                        click('.floating-replay-title button:last-child')
                    click('.research-active .badge:last-child')
                    return v
                check("RFI_BTN_source_to_replay",rfi)
                def profile_and_defense():
                    nav("Player Profile")
                    tag='[data-profile-cell="RFI"][data-profile-cell-position="BTN"]'
                    h,o=sum(r[2] for r in cohort),sum(r[4] for r in cohort)
                    wait(lambda:(js(q(tag)+"?.getAttribute('aria-label')") or "").endswith(f"{h}/{o}"),"RFI numerator/denominator vs independent raw")
                    nav("Hands");field('.filter-position select','BB');click('.filter-actions button[type=submit]')
                    bb=raw_button_sample(db_path(),"BB");counts={}
                    for key,idx in [('call_open',5),('call_direct_push',6)]:
                        click('.research-panel summary');field('select[aria-label="Preflop event"]',key);click('.research-options button[type=submit]')
                        ref=[r for r in bb if r[idx]]
                        counts[key]=verify("BB defense "+key,ref)["ordered_ids"]
                    click('.research-active .badge:last-child');field('.filter-position select','BTN');click('.filter-actions button[type=submit]')
                    counts.update(rfi_hits=h,rfi_opps=o)
                    return counts
                check("RFI_opps_and_BB_defense",profile_and_defense)
                # Independent preflop/flop facts then clear parent street.
                def local_chain():
                    click('.hand-filters summary')
                    field('.hand-filters select[aria-label="Street"]','preflop')
                    field('.hand-filters select[aria-label="Hero action"]','folds')
                    e=[r for r in cohort if (0,'folds') in r[3]]
                    v=verify("preflop folds",e)
                    if not js(q('.hand-filters')+".open"):click('.hand-filters summary')
                    field('.hand-filters select[aria-label="Street"]','')
                    stale=js(q('.hand-filters select[aria-label="Hero action"]')+".value")
                    field('.hand-filters select[aria-label="Street"]','flop')
                    seen=[r for r in cohort if any(s==1 for s,_ in r[3])]
                    assert seen,"fixture must include flop decisions"
                    if stale:
                        folded=[r for r in cohort if (1,"folds") in r[3]]
                        verify("unexpected retained flop fold selection",folded)
                        raise AssertionError(f"prior street cleared; earlier action silently reapplied: {len(folded)} flop folds shown instead of {len(seen)} hands with a flop decision")

                    v["flop_all_actions"]=verify("flop decisions (not old preflop action)",seen)["ordered_ids"]
                    click('.hand-filters summary')
                    label=js(q('.hand-filters summary')+".innerText")
                    assert '1' in label,"collapsed list-only filter not identified"
                    return v
                check("local_street_reset_and_visibility",local_chain)
                def range_failure():
                    if not js(q('.hand-filters')+".open"):click('.hand-filters summary')
                    field('.hand-filters input[aria-label="Net min"]','90')
                    field('.hand-filters input[aria-label="Net max"]','40')
                    wait(lambda:js("!!document.querySelector('.archive-history [data-invalid-hand-range][role=alert]')"),"impossible interval reported as an empty sample")
                    return {"contradictory_bounds_rejected":True}
                check("impossible_chip_bounds",range_failure)
                def empty():
                    nav("Overview")
                    click('.study-boundaries summary');field('#filter-min_bb','999998');field('#filter-max_bb','999999')
                    click('.study-boundary-pop button[type=submit]')
                    vals=".performance-strip .metric .value"
                    wait(lambda:js(f"[...document.querySelectorAll('{vals}')].slice(0,6).map(e=>e.innerText.trim())")==['0','—','—','—','—','—'],"zero hands not separated from undefined metrics")
                    nav('Player Profile');wait(lambda:js("document.querySelector('.profile-summary-value b')?.textContent")=="0","empty profile missing")
                    assert js("[...document.querySelectorAll('.profile-summary-value b')].map(e=>e.textContent).slice(1)")==['—','—']
                    return {"zero_hands":True,"unknown_rates":"—"}
                check("undefined_vs_zero",empty)
                def conflicting_position():
                    nav("Player Profile");click('.filter-actions button[type=button]')
                    wait(lambda:js("Array.from("+q('select[aria-label="Profile position"]')+"?.options??[],x=>x.value).includes('CO')"),"local positions not populated")
                    field('select[aria-label="Profile position"]','CO')
                    field('.filter-position select','BTN');click('.filter-actions button[type=submit]')
                    n=len(raw_button_sample(db_path(),"BTN",0,float("inf")))
                    wait(lambda:js("document.querySelector('.profile-summary-value b')?.textContent?.replace(/[^0-9]/g,'')")==str(n),"explicit global BTN silently intersected stale local CO")
                    assert js(q('select[aria-label="Profile position"]')+".value")=="BTN","local position disagrees with global"
                    return {"explicit_global_position":True,"raw_BTN_n":n}
                check("global_position_after_local_CO",conflicting_position)
                def positions_conflict():
                    nav("Positions");click('.filter-actions button[type=button]')
                    query="[...document.querySelectorAll('.position-grid tbody th input')].find(e=>e.parentElement.textContent.trim()==='CO')"
                    wait(lambda:js("!!("+query+")"),"no CO in position rows")
                    js("(()=>{const e="+query+";e.dataset.uxControl='co';return true})()")
                    click('input[data-ux-control="co"]')
                    field('.filter-position select','BTN');click('.filter-actions button[type=submit]')
                    n=len(raw_button_sample(db_path(),"BTN",0,float("inf")))
                    wait(lambda:js("document.querySelector('.position-grid tfoot td')?.textContent?.replace(/[^0-9]/g,'')")==str(n),"position table retains hidden local CO against global BTN")
                    return {"selected_total_exact":n}
                check("positions_table_after_local_CO",positions_conflict)
                def semantic_labels():
                    nav("Hands");click('.research-panel summary')
                    options=js("[...document.querySelector('select[aria-label=\"Preflop event\"]').options].map(e=>e.textContent)")
                    assert "Call vs first raise" in options,"isolation raises mislabelled opens"
                    assert "Non-closing cold call" in options,"nonstandard cold call definition undisclosed"
                    return {"nonstandard_definitions_visible":True}
                check("stat_semantics",semantic_labels)
                def position_note():
                    nav("Player Profile")
                    cell='[data-profile-cell="Flop cbet"][data-profile-cell-position="total"]'
                    click(cell)
                    wait(lambda:js("!!document.querySelector('.profile-context')"),"profile detail controls")
                    field('.profile-context select[aria-label="Detail filter"]','relative')
                    field('.profile-context select[aria-label="Relative position"]','ip')
                    wait(lambda:"any Hero decision" in (js(q('.profile-context .local-scope-explanation')+"?.textContent") or ""),"hand-level IP incorrectly presented as the statistic-specific action")
                    return {"local_IP_scope_explicit":True}
                check("popup_position_scope",position_note)

                def money():
                    # Parse original summaries; no use of tracker financial tables.
                    import zipfile
                    from datetime import date,timedelta
                    from decimal import Decimal
                    from collections import Counter
                    by_id={}
                    with zipfile.ZipFile(os.environ["UX_SUMMARY_ZIP"]) as z:
                        for path in z.namelist():
                            if not path.endswith(".txt"): continue
                            for doc in re.split(r"(?m)(?=^Tournament #)",z.read(path).decode('utf-8-sig')):
                                key=re.match(r"^Tournament #(\d+),",doc);started=re.search(r"Tournament started (\d{4}/\d{2}/\d{2})",doc)
                                buy=re.search(r"Buy-in: ([^\r\n]+)",doc);paid=re.search(r"You received a total of \$([0-9.,]+)",doc)
                                if not all([key,started,buy,paid]):continue
                                cost=sum(Decimal(x.replace(',','')) for x in re.findall(r"\$([\d.,]+)",buy[1]))
                                payout=Decimal(paid[1].rstrip('.').replace(',',''))
                                by_id[key[1]]=(started[1].replace('/','-'),cost,payout)
                    counts=Counter(day for day,_,_ in by_id.values());day=max(counts,key=counts.get)
                    buy=Decimal('1')
                    scoped=[(c,p) for d,c,p in by_id.values() if d==day and c==buy]
                    n=len(scoped);out=sum(x[0] for x in scoped);returned=sum(x[1] for x in scoped)
                    nav("Overview");click('.filter-actions button[type=button]')
                    field('.filter-buyin select','1');field('.study-period select','custom',command=True)
                    field('#filter-date_from',day);field('#filter-date_to',(date.fromisoformat(day)+timedelta(days=1)).isoformat());click('.filter-actions button[type=submit]')
                    cells="[...document.querySelectorAll('.financial-results tfoot td')].map(e=>e.innerText.trim())"
                    def eq():
                        values=js(cells)
                        if len(values)<5:return False
                        def number(x):return Decimal(re.sub(r"[^0-9.\-]",'',x.replace('−','-')))
                        return [number(x) for x in values[:4]]==[n,out,returned,returned-out]
                    wait(eq,"native USD daily totals differ from original summaries")
                    # Adding a hand position cannot change whole-tournament financing.
                    field('.filter-position select','BB');click('.filter-actions button[type=submit]');wait(eq,"position silently alters USD")
                    nav("Tournaments");wait(lambda:js("!!document.querySelector('.wb-scope-qualifier')"),"cross-stage context not disclosed")
                    return {"source_summaries":len(by_id),"period_tournaments":n,"cost_USD":str(out),"payout_USD":str(returned),"profit_USD":str(returned-out)}
                if os.getenv("UX_SUMMARY_ZIP"):check("calendar_buyin_money_scope",money)
                def sessions():
                    import zipfile
                    from datetime import datetime
                    stamp=r"\d{4}/\d{2}/\d{2} \d\d:\d\d:\d\d"
                    starts={};seen={};hands={}
                    with zipfile.ZipFile(os.environ["UX_SUMMARY_ZIP"]) as z:
                        for file in z.namelist():
                            if not file.endswith('.txt'):continue
                            for doc in re.split(r"(?m)(?=^Tournament #)",z.read(file).decode('utf-8-sig')):
                                tid=re.match(r"^Tournament #(\d+),",doc);t=re.search(r"Tournament started ("+stamp+")",doc)
                                if tid and t:starts[tid[1]]=t[1]
                    with sqlite3.connect(f"{db_path().resolve().as_uri()}?mode=ro",uri=True) as db:
                        for (raw,) in db.execute("SELECT raw FROM hands"):
                            head,table,*_=raw.splitlines()
                            tid=re.search(r"Tournament #(\d+),",head)[1];t=re.search(stamp,head)[0]
                            seen[tid]=min(t,seen.get(tid,t))
                            ident=re.search(r"#(BR\d+):",head)[1]
                            hands.setdefault(tid,[]).append((ident,t,'9-max' in table))
                    for tid,t in seen.items():starts.setdefault(tid,t)
                    entries=sorted((datetime.strptime(t,'%Y/%m/%d %H:%M:%S'),tid) for tid,t in starts.items())
                    groups=[];prev=None
                    for t,tid in entries:
                        if prev is None or (t-prev).total_seconds()>60:groups.append([])
                        groups[-1].append(tid);prev=t
                    nav("Sessions");click('.session-group-settings summary');field('.session-settings input','1');click('.session-settings button')
                    side="[...document.querySelectorAll('.session-list [data-session-id]')].map(e=>e.dataset.sessionId)"
                    wait(lambda:js(side)==[g[0] for g in groups[::-1]],"session identities differ for 1-minute gap")
                    target=next(g for g in groups[::-1] if any(final for tid in g for _,_,final in hands.get(tid,[])))
                    click('.session-list [data-session-id="'+target[0]+'"]')
                    count=sum(len(hands.get(tid,[])) for tid in target)
                    wait(lambda:(js(q('[data-session-metric="Hands"] dd')+"?.textContent?.replace(/[^0-9]/g,'')") or '')==str(count),"session volume silently inherits outside filters")
                    click('.workspace-stages button:last-child');click('.session-history summary')
                    seq=sorted((ident,t) for tid in target for ident,t,final in hands.get(tid,[]) if final)
                    seq.sort(key=lambda i:i[1],reverse=True)
                    v=verify("session Final raw membership",seq)
                    return {**v,"session_groups":len(groups),"selected_tournaments":len(target),"all_stage_hands":count}
                if os.getenv("UX_SUMMARY_ZIP"):check("one_minute_sessions_to_final_hand_list",sessions)
                def leak():
                    # Writes one local disposable test goal only with explicit opt-in.
                    nav("Player Profile");click('.filter-actions button[type=button]')
                    tag='[data-profile-cell="RFI"][data-profile-cell-position="BTN"]'
                    w=wait(lambda:js(q(tag)+"?.getAttribute('aria-label')"),"RFI cell not found")
                    h,o=map(int,w.split(' · ')[-1].split('/'))
                    click(tag,right=True);click('.leak-menu [role=menuitem]')
                    wait(lambda:f"{h}/{o}" in (js(q('[data-leak-preview]')+"?.textContent?.replace(/,/g,'')") or ''),"saved target baseline differs from selected cell")
                    field('.leak-form input[aria-label="Goal name"]','QA RFI BTN');click('.leak-form button[type=submit]')
                    wait(lambda:not js("!!document.querySelector('.leak-dialog')"),"goal not saved")
                    nav("Leak Tracker");wait(lambda:js("!!document.querySelector('[data-leak-goal]')"),"saved goal not listed")
                    wait(lambda:js("!!document.querySelector('.leak-history summary')"),"saved goal monitoring scope unavailable");click('.leak-history summary')
                    wait(lambda:(js(q('.leak-history .archive-history .analysis-toolbar strong')+"?.textContent") or '').strip().endswith('0'),"historical baseline incorrectly presented as new hands")
                    return {"observed_baseline_hits":h,"opportunities":o,"post_cutoff_hands":0}
                if os.getenv("UX_CREATE_TEST_GOAL")=="1":check("frozen_scope_to_new_observation",leak)
            except Exception:
                facts["gate"]={"pass":False,"failure":traceback.format_exc().splitlines()[-1]}
            print(json.dumps(facts,ensure_ascii=False),flush=True)
            out=os.getenv("UX_RESULT")
            if out:Path(out).write_text(json.dumps(facts,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            app.exit(0 if facts and all(v["pass"] for v in facts.values()) else 1)
        QTimer.singleShot(500,walk)


if __name__=="__main__":
    if not os.environ.get("LOCALAPPDATA"):
        sys.exit("Set isolated LOCALAPPDATA first.")
    if os.getenv("UX_TEST_SOURCE"):sys.path.insert(0,str(Path(os.environ["UX_TEST_SOURCE"]).resolve()))
    import desktop
    sys.exit(desktop.main(soak=Gate()))

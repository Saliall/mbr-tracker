"""Focused native Windows QWebEngine acceptance for the interactive profile."""
import json
from pathlib import Path
from time import monotonic


def expression(code):
    return "(() => {"+code+"})()"


class Layout:
    language = "en"

    def __init__(self, output):
        self.output=Path(output)
        self.output.mkdir(parents=True,exist_ok=True)
        self.timings=[]
        self.sizes=[]

    def serialize(self,elapsed,size):
        self.sizes.append((elapsed,size))

    def response(self,kind,error,queued,elapsed):
        self.timings.append((kind,bool(error),queued,elapsed))

    def start(self,app,window,page,bridge,normal,analysis):
        from PySide6.QtCore import QTimer
        steps=[]
        screens=[]
        def js(code):
            steps.append((None,expression(code),None))
        def shot(name,code):
            steps.append((name,expression(code),None))
        def resize(w,h):
            steps.append((None,None,(w,h)))
        def click(selector):
            js(f"const b=document.querySelector({json.dumps(selector)});if(!b||b.disabled)return false;b.click();return true;")
        def text_button(selector,label):
            js(f"const b=[...document.querySelectorAll({json.dumps(selector)})].find(x=>x.textContent.trim()==={json.dumps(label)});if(!b||b.disabled)return false;b.click();return true;")
        def hover(selector):
            js(f"const b=document.querySelector({json.dumps(selector)});if(!b)return false;b.dispatchEvent(new PointerEvent('pointerover',{{bubbles:true,pointerType:'mouse'}}));return true;")
        def profile(name, extra="true"):
            shot(name,"const e=document.querySelector('.interactive-profile');if(!e||!("+extra+"))return false;const right=e.querySelector('.profile-detail-pane'),left=e.querySelector('.profile-stat-pane');if(right.clientWidth<290||right.getBoundingClientRect().right>innerWidth)return false;return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,leftWidth:left.clientWidth,rightWidth:right.clientWidth,groups:e.querySelectorAll('.profile-group-header').length,text:e.querySelector('.profile-summary')?.textContent};")
        def matrix(name,selector):
            shot(name,f"""const e=document.querySelector({json.dumps(selector)});if(!e)return false;
                const m=e.querySelector('.stat-matrix'),cells=['KK','AKs','AA','72o'].map(k=>m?.querySelector('[data-holding="'+k+'"]'));
                if(cells.some(x=>!x)||m.scrollWidth>m.clientWidth+2)return false;
                const values=cells.map(x=>x.dataset.frequency??null),colors=cells.map(x=>getComputedStyle(x).backgroundColor);
                if(JSON.stringify(values)!=='["0","50","100",null]'||new Set(colors).size!==4||!cells[1].dataset.statTooltip?.includes('1/2')||!cells[1].dataset.leakStat)return false;
                return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,values,colors,stat:e.querySelector('.profile-matrix-box')?.dataset.profileStat,position:e.querySelector('.profile-matrix-box')?.dataset.profilePosition,count:m.querySelectorAll('button').length}};""")
        def replay_check(name,extra="true"):
            shot(name,"""const e=document.querySelector('.floating-replayer'),r=e?.getBoundingClientRect(),table=e?.querySelector('.hr-arena');
                if(!r||!table||!("""+extra+"""))return false;
                return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,rect:{x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom},seats:e.querySelectorAll('[data-replay-seat]').length,blinds:e.querySelector('.hr-blinds')?.textContent,odds:e.querySelector('.hr-decision-center')?.dataset.odds??null,call:e.querySelector('.hr-decision-center')?.dataset.call??null,source:document.querySelector('.workspace-page')?.dataset.page};""")
        resize(1028,704)
        click('[data-workspace="Player Profile"]')
        profile("01-rush-profile","!document.querySelector('[data-workspace=Replayer]') && !e.querySelector('.popup-launcher') && e.querySelector('[data-profile-cell=RFI][data-profile-cell-position=UTG]')")
        # Rapid crossings below the debounce interval: only the last scope
        # can survive, and no pin is created.
        js("""if(window.a25Rapid)return true;
            const sels=['[data-profile-cell=PFR][data-profile-cell-position=UTG]','[data-profile-cell="3bet"][data-profile-cell-position=BTN]','[data-profile-cell=VPIP][data-profile-cell-position=UTG]','[data-profile-cell=RFI][data-profile-cell-position=UTG]'];
            if(!sels.every(s=>document.querySelector(s)))return false;
            window.a25Rapid=true;sels.forEach((s,i)=>setTimeout(()=>document.querySelector(s)?.dispatchEvent(new PointerEvent('pointerover',{bubbles:true,pointerType:'mouse'})),i*25));return true;""")
        matrix("02-hover-rfi-utg",".profile-hover")
        # A DOM click skips hit testing. Verify the source is physically reachable
        # while its hover preview is open before pinning the drilldown.
        js("""const b=document.querySelector('[data-profile-cell=RFI][data-profile-cell-position=UTG]'),r=b?.getBoundingClientRect();
            if(!r)return false;const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return !!hit&&b.contains(hit);""")
        hover('.profile-hover [data-holding="AKs"]')
        shot("03-hover-hand-preview","""const e=document.querySelector('.profile-hover-hands .profile-hand-list');
            if(!e||e.dataset.profileHolding!=='AKs'||e.querySelectorAll('.profile-hand').length!==1||!e.querySelector('[aria-label="Replay BR102"]')||e.querySelector('[aria-label="Replay BR103"]'))return false;
            return {hands:e.querySelectorAll('.profile-hand').length,holding:e.dataset.profileHolding,text:e.textContent.slice(0,200)};""")
        # Empty classes must immediately dismiss a previously observed hover list;
        # the matrix remains open and no lookup for the empty class is necessary.
        hover('.profile-hover [data-holding="72o"]')
        js("return !!document.querySelector('.profile-hover .stat-matrix')&&!document.querySelector('.profile-hover-hands');")
        hover('.profile-hover [data-holding="AKs"]')
        click('.profile-hover [data-holding="AKs"]')
        matrix("04-pinned-rfi-utg",".profile-detail-pane")
        shot("05-pinned-hands","""const e=document.querySelector('.profile-detail-pane .profile-hand-list');
            if(!e||e.dataset.profileHolding!=='AKs'||e.querySelectorAll('.profile-hand').length!==1||!e.querySelector('[aria-label="Replay BR102"]')||e.querySelector('.profile-hand').getBoundingClientRect().bottom>innerHeight)return false;return {holding:e.dataset.profileHolding,text:e.textContent.slice(0,200),actions:!!e.querySelector('.profile-action-line')};""")
        # Navigate a known 0% hand as distinct from a class without observations.
        click('.profile-detail-pane [data-holding="KK"]')
        text_button('.profile-hand-pane button','Show all opportunities')
        shot("05a-zero-opportunities-list","""const h=document.querySelector('.profile-hand-pane .profile-hand-list'),m=document.querySelector('.profile-pinned-matrix [data-holding="KK"]');
            if(h?.dataset.profileOutcome!=='opportunities'||h.dataset.profileHolding!=='KK'||!h.querySelector('.profile-hand')||m?.dataset.frequency!=='0')return false;
            return {holding:h.dataset.profileHolding,outcome:h.dataset.profileOutcome,hands:h.querySelectorAll('.profile-hand').length};""")
        hover('.profile-pinned-matrix [data-holding="AA"]')
        js("return !!document.querySelector('.profile-hand-popover .profile-hand-list[data-profile-holding=AA] .profile-hand');")
        hover('.profile-pinned-matrix [data-holding="72o"]')
        js("return !document.querySelector('.profile-hand-popover')&&!!document.querySelector('.profile-hand-pane [data-profile-holding=KK] .profile-hand');")
        text_button('.profile-detail-pane .profile-outcomes button','Event hands')
        click('.profile-detail-pane [data-holding="AKs"]')
        js("""const b=document.querySelector('.profile-detail-pane [data-holding="AKs"]');if(!b)return false;b.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,clientX:680,clientY:300}));return true;""")
        click('.leak-menu [role="menuitem"]')
        shot("05b-leak-context","""const e=document.querySelector('.leak-dialog [data-leak-preview]');if(!e||!e.textContent.includes('1/2'))return false;return {preview:e.textContent.slice(0,250)};""")
        text_button('.leak-dialog button','Cancel')
        text_button('.profile-detail-pane .profile-outcomes button','Missed opportunities')
        shot("06-missed-hand","""const e=document.querySelector('.profile-detail-pane .profile-hand-list');
            if(!e||e.dataset.profileOutcome!=='missed'||e.querySelectorAll('.profile-hand').length!==1||!e.querySelector('[aria-label="Replay BR103"]'))return false;return {holding:e.dataset.profileHolding,text:e.textContent.slice(0,200)};""")
        hover('[data-profile-cell=VPIP][data-profile-cell-position=UTG]')
        shot("07-pin-survives-hover","""const e=document.querySelector('.profile-hover .profile-matrix-box'),p=document.querySelector('.profile-detail-pane .profile-matrix-box');
            if(e?.dataset.profileStat!=='VPIP'||e.querySelectorAll('.stat-matrix button').length!==169||p?.dataset.profileStat!=='RFI'||!document.querySelector('.profile-detail-pane [aria-label="Replay BR103"]'))return false;return {preview:e.dataset.profileStat,pinned:p.dataset.profileStat};""")
        # A neighbouring statistic can still be previewed, but not over the pinned workspace.
        js("""const a=document.querySelector('.profile-hover')?.getBoundingClientRect(),b=document.querySelector('.profile-detail-pane')?.getBoundingClientRect();
            return !!a&&!!b&&(a.right<=b.left+1||a.bottom<=b.top+1);""")
        js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));return true;")
        text_button('.profile-detail-pane .profile-outcomes button','Event hands')
        click('.profile-detail-pane [aria-label="Replay BR102"]')
        replay_check("08-floating-replayer","document.querySelector('[data-page="+'"Player Profile"'+"]')&&document.querySelector('.profile-detail-pane [data-profile-holding="+'"AKs"'+"]')")
        # Move and resize the real mounted window using its pointer handlers.
        js("""const e=document.querySelector('[data-replay-drag]'),w=document.querySelector('.floating-replayer');
            if(!e||!w)return false;const r=w.getBoundingClientRect();window.a25Bounds=[r.x,r.y,r.width,r.height];
            for(const [type,x,y] of [['pointerdown',200,100],['pointermove',244,125],['pointerup',244,125]])e.dispatchEvent(new PointerEvent(type,{bubbles:true,button:0,pointerId:41,clientX:x,clientY:y}));return true;""")
        shot("09-dragged","""const r=document.querySelector('.floating-replayer')?.getBoundingClientRect();
            if(!r||!window.a25Bounds||r.x<=window.a25Bounds[0])return false;return {x:r.x,y:r.y,w:r.width,h:r.height};""")
        js("""const e=document.querySelector('[data-replay-resize]'),w=document.querySelector('.floating-replayer');
            if(!e||!w)return false;window.a25BeforeResize=w.getBoundingClientRect().width;
            for(const [type,x,y] of [['pointerdown',1000,600],['pointermove',860,540],['pointerup',860,540]])e.dispatchEvent(new PointerEvent(type,{bubbles:true,button:0,pointerId:42,clientX:x,clientY:y}));return true;""")
        shot("10-resized","""const r=document.querySelector('.floating-replayer')?.getBoundingClientRect();if(!r||r.width>=window.a25BeforeResize)return false;return {w:r.width,h:r.height};""")
        click('[data-workspace="Overview"]')
        replay_check("11-replay-over-other-workspace","document.querySelector('[data-page=Overview]')")
        click('[data-workspace="Player Profile"]')
        click('[aria-label="Close replayer"]')
        shot("12-context-intact","""const p=document.querySelector('.profile-detail-pane .profile-matrix-box'),h=document.querySelector('.profile-detail-pane .profile-hand-list');
            if(document.querySelector('.floating-replayer')||p?.dataset.profileStat!=='RFI'||p.dataset.profilePosition!=='UTG'||h?.dataset.profileHolding!=='AKs'||!h.querySelector('[aria-label="Replay BR102"]'))return false;return {stat:p.dataset.profileStat,position:p.dataset.profilePosition,holding:h.dataset.profileHolding};""")
        text_button('.workspace-stages button','Final')
        profile("13-final-profile","e.querySelector('[data-profile-cell=RFI][data-profile-cell-position=BTN]')")
        click('.profile-summary-value')
        shot("14-final-distribution","""const e=document.querySelector('.profile-detail-pane .stat-matrix[data-matrix-kind=distribution]');
            if(!e||e.querySelectorAll('button').length!==169||e.querySelector('[data-frequency]'))return false;return {count:e.querySelectorAll('button').length};""")
        click('.profile-detail-pane [aria-label="Replay BR9500"]')
        js("""const b=[...document.querySelectorAll('.floating-replayer .hr-event')].find(x=>x.textContent.includes('B')&&x.textContent.includes('Calls')&&x.textContent.includes('180'));
            if(!b)return false;b.click();return true;""")
        replay_check("15-multiway-pot-odds","Math.abs(Number(e.querySelector('.hr-decision-center')?.dataset.odds)-80/300)<1e-10&&e.querySelector('.hr-decision-center').dataset.call==='80'&&e.querySelector('.hr-decision-center').dataset.eligiblePot==='300'&&e.querySelector('.hr-pot').dataset.pot==='420'")
        text_button('.floating-replayer .hr-units button','BB')
        replay_check("16-blinds-in-chips","e.querySelector('.hr-blinds')?.textContent.includes('SB 10 / BB 20')&&e.querySelector('.hr-blinds').dataset.level==='7'&&e.querySelector('.hr-blinds').textContent.includes('chips')")
        resize(870,438)
        replay_check("17-small-laptop","r.right<=innerWidth+1&&r.bottom<=innerHeight+1")
        click('[aria-label="Close replayer"]')
        profile("18-small-final-profile","e.querySelector('[data-profile-cell=RFI][data-profile-cell-position=BTN]')")
        resize(1342,704)
        click('[data-workspace="Settings"]')
        js("""const e=document.querySelector('[aria-label="Language"]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'ru');e.dispatchEvent(new Event('change',{bubbles:true}));return true;""")
        click('[data-workspace="Player Profile"]')
        profile("19-final-profile-ru","document.documentElement.lang==='ru'&&e.querySelector('[data-profile-cell=RFI][data-profile-cell-position=BTN]')")
        # Supplement: database-derived posted BB scope, safe dismissal and
        # replay entry points in horizontally/vertically scrolled histories.
        shot("20-final-blind-choices","""const e=document.querySelector('.filter-bb_from select');if(!e||JSON.stringify([...e.options].map(x=>x.value))!=='["","20","60"]'||document.querySelector('.filter-level'))return false;return {choices:[...e.options].map(x=>x.value)};""")
        text_button('.workspace-stages button','Rush')
        shot("21-rush-blind-choices","""const e=document.querySelector('.filter-bb_from select');if(!e||JSON.stringify([...e.options].map(x=>x.value))!=='["","20","40"]')return false;return {choices:[...e.options].map(x=>x.value)};""")
        js("""for(const key of ['bb_from','bb_to']){const e=document.querySelector('.filter-'+key+' select');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'40');e.dispatchEvent(new Event('change',{bubbles:true}));}return true;""")
        # React draft changes must be committed independently.
        js("""const e=document.querySelector('.filter-bb_from select');if(!e)return false;
            if(e.value!=='40'){Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'40');e.dispatchEvent(new Event('change',{bubbles:true}));}return true;""")
        click('.filter-actions button[type="submit"]')
        click('[data-workspace="Hands"]')
        shot("22-inclusive-posted-bb","""const rows=document.querySelectorAll('.history-grid tbody tr');if(rows.length!==1||!rows[0].querySelector('td:first-child.replay-start [aria-label*="BR9601"]'))return false;return {hand:rows[0].textContent};""")
        js("""const row=document.querySelector('.history-grid tbody tr');if(!row)return false;row.dispatchEvent(new MouseEvent('dblclick',{bubbles:true}));return true;""")
        replay_check("23-double-click-replay","e.querySelector('.hr-blinds')?.textContent.includes('BB 40')&&document.querySelector('[data-page=Hands]')")
        js("""const e=document.querySelector('.floating-replayer');if(!e)return false;e.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));document.body.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));return true;""")
        replay_check("24-replay-not-dismissed","true")
        click('.floating-replayer [aria-label="Закрыть реплеер"]')
        click('.filter-actions button[type="button"]')
        click('.research-panel > summary')
        click('.research-matrix button[aria-pressed="false"]')
        js("""const e=document.querySelector('.research-panel');if(!e?.open||!e.querySelector('.research-matrix button[aria-pressed="true"]'))return false;document.querySelector('.workspace-title').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));return true;""")
        js("""const e=document.querySelector('.research-panel');if(e?.open)return false;e.querySelector('summary').click();return true;""")
        js("""const e=document.querySelector('.research-panel');if(!e?.open||!e.querySelector('.research-matrix button[aria-pressed="true"]'))return false;document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));return true;""")
        js("""const e=document.querySelector('.research-panel');if(e?.open)return false;e.querySelector('summary').click();return true;""")
        js("""const e=document.querySelector('.research-panel');if(!e?.open||!e.querySelector('.research-matrix button[aria-pressed="true"]'))return false;e.querySelector('summary').click();return true;""")
        shot("25-dismissed-preserved-draft","""const p=document.querySelector('.research-panel');if(p?.open||!p.querySelector('.research-matrix button[aria-pressed="true"]'))return false;return {closed:true,selected:p.querySelector('.research-matrix button[aria-pressed="true"]').textContent};""")
        click('.research-panel > summary')
        js("""const e=document.querySelector('.research-panel textarea[aria-label="JSON"]');if(!e)return false;e.closest('details').open=true;const item={version:1,stage:'rush',basic:{position:'',min_bb:'',max_bb:'',buyin:'',date_from:'',date_to:'',level:'7'},research:{}};
            Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(e,JSON.stringify(item));e.dispatchEvent(new Event('input',{bubbles:true}));return true;""")
        text_button('.research-panel button','Импортировать и применить')
        shot("26-legacy-level-preset","""const b=document.querySelector('.legacy-level');if(!b||!b.textContent.includes('7')||document.querySelector('.filter-bb_from select').value||document.querySelector('.filter-bb_to select').value)return false;return {legacy:b.textContent};""")
        click('.filter-actions button[type="button"]')
        js("document.querySelector('.research-panel').open=false;return true;")
        resize(870,438)
        js("""const wrap=document.querySelector('.archive-history .hand-table-wrap'),body=wrap?.querySelector('.hand-table-scroll'),top=wrap?.querySelector('.hand-scroll-track');
            if(!wrap||!body||!top||top.hidden||body.scrollWidth<=body.clientWidth||body.scrollHeight<=body.clientHeight)return false;wrap.scrollIntoView({block:'start'});body.scrollTop=body.scrollHeight-body.clientHeight;top.scrollLeft=top.scrollWidth-top.clientWidth;top.dispatchEvent(new Event('scroll'));return true;""")
        shot("27-sticky-replay-scroll","""const wrap=document.querySelector('.archive-history .hand-table-wrap'),body=wrap?.querySelector('.hand-table-scroll'),top=wrap?.querySelector('.hand-scroll-track');
            if(!body?.scrollLeft||!body.scrollTop||top.hidden)return false;const b=body.getBoundingClientRect();
            const row=[...body.querySelectorAll('tbody tr')].find(x=>{const r=x.getBoundingClientRect();return r.top>=b.top+20&&r.bottom<=b.bottom+1;});
            const first=row?.querySelector('td:first-child.replay-start');if(!first||Math.abs(first.getBoundingClientRect().left-b.left)>3||Math.abs(top.scrollLeft-body.scrollLeft)>2)return false;return {scrollLeft:body.scrollLeft,scrollTop:body.scrollTop,firstLeft:first.getBoundingClientRect().left,viewportLeft:b.left,trackLeft:top.scrollLeft};""")


        timer=QTimer(window)
        timer.setInterval(80)
        phase=0
        busy=False
        began=monotonic()
        rapid_count=None
        def end(error=None):
            timer.stop()
            if error:window.grab().save(str(self.output/"error.png"))
            (self.output/"layout.json").write_text(json.dumps(dict(error=error,screens=screens,requests=self.timings,serialization=self.sizes,rapid_matrix_requests=rapid_count,device_pixel_ratio=window.devicePixelRatioF()),indent=2),encoding="utf-8")
            app.exit(1 if error else 0)
        def advance(value):
            nonlocal phase,busy,began,rapid_count
            busy=False
            name,code,size=steps[phase]
            if name and isinstance(value,str):
                value=json.loads(value)
            if not value:
                if monotonic()-began>16:end(f"Timeout step {phase}: {name or code}")
                return
            if name:
                if value.get("documentWidth",0)>value.get("width",10000)+1:return end(f"Horizontal overflow {name}: {value}")
                if name=="02-hover-rfi-utg":
                    rapid_count=sum(k=="night_stat_detail" for k,*_ in self.timings)
                    if rapid_count!=1:return end(f"Rapid hover issued {rapid_count} matrix requests")
                    if value["position"]!="UTG" or value["stat"]!="RFI" or value["count"]!=169:return end(f"Wrong matrix scope {value}")
                if name.startswith(("08-","11-","15-","16-","17-")) and (value["rect"]["right"]>value["width"]+1 or value["rect"]["bottom"]>value["height"]+1):
                    return end(f"Floating window clipped {value}")
                value["name"]=name
                screens.append(value)
                busy=True
                def paint():
                    if not window.grab().save(str(self.output/(name+".png"))):return end(f"Screenshot failed {name}")
                    next_step()
                QTimer.singleShot(260,paint)
                return
            next_step()
        def next_step():
            nonlocal phase,busy,began
            phase+=1;busy=False;began=monotonic()
            if phase==len(steps):end()
        def tick():
            nonlocal busy
            if busy or phase>=len(steps):return
            name,code,size=steps[phase]
            if size:
                window.resize(*size);advance(True);return
            busy=True
            page.runJavaScript("JSON.stringify("+code+")" if name else code,advance)
        timer.timeout.connect(tick)
        timer.start()

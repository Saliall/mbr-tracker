"""Native Qt/React/SQLite layout test. Screenshots are from QWebEngineView."""
import json
import os
from pathlib import Path
from time import monotonic


def expression(code):
    return "(() => {" + code + "})()"


class Layout:
    language = "en"

    def __init__(self, output, baseline=False):
        self.output = Path(output)
        self.baseline = baseline
        self.output.mkdir(parents=True, exist_ok=True)
        self.timings = []
        self.sizes = []

    def serialize(self, elapsed, size):
        self.sizes.append((elapsed, size))

    def response(self, kind, error, queued, elapsed):
        self.timings.append((kind, bool(error), queued, elapsed))

    def start(self, app, window, page, bridge, normal, analysis):
        from PySide6.QtCore import QTimer

        results = []
        steps = []

        def nav(target):
            return expression(f"const b=document.querySelector('[data-workspace={json.dumps(target)}]'); if(!b)return false;b.click();return true;")

        def stage(name):
            return expression(f"const b=[...document.querySelectorAll('.workspace-stages button')].find(x=>x.textContent==={json.dumps(name)});if(!b)return false;b.click();return true;")

        def select_hand(ident):
            return expression(f"const el=document.querySelector('#replay-id');if(!el)return false;Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,{json.dumps(ident)});el.dispatchEvent(new Event('input',{{bubbles:true}}));return true;"), expression("const f=document.querySelector('.hr-lookup button[type=submit]');if(!f)return false;f.click();return true;"), expression(f"return document.querySelector('.replay .panelhead h2')?.textContent==={json.dumps(ident)} && !!document.querySelector('.hr-arena');")

        def seek(kind):
            return expression(f"const b=[...document.querySelectorAll('.hr-event')].find(x=>x.innerText.includes({json.dumps(kind)}));if(!b)return false;b.click();return true;")

        def shot(name, check):
            steps.append((name, check, None, True))

        def js(code):
            steps.append((None, code, None, False))

        def resize(w, h):
            steps.append((None, None, (w,h), False))

        def controls():
            return expression("""const p=document.querySelector('.hr-controls'),arena=document.querySelector('.hr-arena');
              if(!p||!arena)return false;
              const r=p.getBoundingClientRect(),a=arena.getBoundingClientRect();
              return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,
                controls:{top:r.top,bottom:r.bottom,left:r.left,right:r.right},
                arena:{width:a.width,height:a.height},bank:document.querySelector('.hr-bank')?.dataset.bank,
                visiblePiles:[...document.querySelectorAll('.hr-chip-pile')].map(e=>[e.dataset.chipKind,Number(e.dataset.chipValue)]),
                pot:document.querySelector('[aria-label="Current pot"],[aria-label="Текущий банк"]')?.innerText??'',
                potValue:document.querySelector('.hr-pot')?.dataset.pot??null,
                metrics:document.querySelector('.hr-metrics')?.textContent??'',
                stageHeight:document.querySelector('.hr-stage-scroll')?.clientHeight??0};""")

        # Fit logical clients from actual screen sizes and Windows frame/taskbar allowance.
        # Forced sizes also exercise 125%/150% equivalent logical viewports.
        sizes = [("1280",1256,656),("1366",1342,704),("1920",1896,1016),("125pct",1050,540),("150pct",870,438)]
        scale = os.environ.get("MBR_LAYOUT_SCALE")
        if scale:
            factor = float(scale)
            sizes = [(f"qt-{scale}",round(1366/factor)-24,round(768/factor)-56)]
        for name,w,h in sizes:
            resize(w,h)
            js(nav("Overview"))
            query = expression("""const e=document.querySelector('.metrics');if(!e)return false;
                const m=e.querySelector('[data-metric="non-showdown"] .value');
                return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,
                cards:e.children.length,rate:m?.textContent??null};""")
            shot(name+"-overview",query)
            js(nav("Player Profile"))
            shot(name+"-profile",expression("return !!document.querySelector('.pro-profile .pro-layout')&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
            if not self.baseline:
                js(expression("const s=document.querySelector('.workspace-more summary');if(!s)return false;s.click();return true;"))
                shot(name+"-secondary",expression("return document.querySelector('.workspace-more')?.open&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
                js(expression("const d=document.querySelector('.workspace-more');if(d?.open)d.querySelector('summary').click();return true;"))
            js(nav("Replayer"))
            for code in select_hand("BR1"):
                js(code)
            js(seek("Posts ante"))
            shot(name+"-ante",controls())
            js(seek("Raises"))
            shot(name+"-preflop",controls())
            js(expression("const b=[...document.querySelectorAll('.hr-event')].find(x=>x.innerText.includes('Hero')&&x.innerText.includes('Raises'));if(!b)return false;b.click();return true;"))
            shot(name+"-allin",controls())
            # Known valid side pot and split at award, plus returned bet.
            js(stage("Final"))
            js(nav("Replayer"))
            for code in select_hand("BR9400"):
                js(code)
            js(seek("River"))
            shot(name+"-layer-bank",controls())
            js(seek("Collects"))
            shot(name+"-sidepots",controls())
            for code in select_hand("BR9401"):
                js(code)
            js(seek("Bets"))
            shot(name+"-postflop",controls())
            js(seek("Uncalled bet returned"))
            shot(name+"-return",controls())
            for code in select_hand("BR9402"):
                js(code)
            js(seek("Posts BB"))
            shot(name+"-nine",controls())
            js(stage("Rush"))
            if not self.baseline and name in {"1280","1366","1920"}:
                for route,selector in [("Graphs",".desktop-graph .chart"),("Positions",".position-grid"),
                                       ("Hands",".archive-history"),("Rush → Final",".flow-analysis"),("Settings",".settings")]:
                    js(nav(route))
                    shot(name+"-audit-"+route.replace(" → ","-"),expression(f"return !!document.querySelector({json.dumps(selector)})&&{{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth}};"))
                for route,selector in [("Tournaments",".tournament-index"),("Decision Analysis",".night-workbench"),("Decision Review",".decision-review")]:
                    js(expression("const s=document.querySelector('.workspace-more summary');if(!s)return false;s.click();return true;"))
                    js(nav(route))
                    shot(name+"-audit-"+route.replace(" ","-"),expression(f"return !!document.querySelector({json.dumps(selector)})&&{{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth}};"))
                js(stage("Rush"))
        if not self.baseline:
            js(nav("Overview"))
            js(expression("return document.querySelector('[data-metric=non-showdown] .value')?.textContent === '+65.00';"))
            js(stage("Final"))
            js(expression("return document.querySelector('[data-metric=non-showdown] .value')?.textContent === '+33.33';"))
            js(expression("""const el=document.querySelector('.filter-position select');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'BB');
                el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(expression("const b=document.querySelector('.filter-actions button[type=submit]');if(!b||b.disabled)return false;b.click();return true;"))
            js(expression("return document.querySelector('[data-metric=non-showdown] .value')?.textContent === '—';"))
            js(stage("Rush"))
            js(expression("return document.querySelector('[data-metric=non-showdown] .value')?.textContent === '+130.00';"))
            js(expression("const b=document.querySelector('.filter-actions button[type=button]');if(!b)return false;b.click();return true;"))
            js(expression("return document.querySelector('[data-metric=non-showdown] .value')?.textContent === '+65.00';"))
        if not self.baseline:
            # Exercise the actual alpha.15 editor and all three snapshots, not
            # just a backend predicate or an Arena demo.
            js(stage("Rush"))
            js(nav("Hands"))
            js(expression("""return document.querySelectorAll('.archive-history tbody tr').length===2;"""))
            js(expression("""const d=document.querySelector('.research-panel');if(!d)return false;if(!d.open)d.querySelector('summary').click();return d.open;"""))
            js(expression("""const b=[...document.querySelectorAll('.lf-editor button')].find(x=>x.textContent.includes('Conditions & lines'));if(!b)return false;b.click();return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.lf-group>.lf-row button')].find(x=>x.textContent==='+ Condition');if(!b)return false;b.click();return true;"""))
            js(expression("""const e=document.querySelector('.lf-rule select[aria-label="Position"]');if(!e)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'UTG');e.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.lf-group>.lf-row button')].find(x=>x.textContent==='+ Group');if(!b)return false;b.click();return true;"""))
            js(expression("""const e=[...document.querySelectorAll('.lf-group select[aria-label="Logic"]')].at(-1);if(!e)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'or');e.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.lf-group>.lf-row button')].filter(x=>x.textContent==='+ Condition').at(-1);if(!b)return false;b.click();return true;"""))
            for name,w,h in sizes:
                resize(w,h)
                shot(name+"-alpha15-filters",expression("""const p=document.querySelector('.research-popup'),e=document.querySelector('.lf-editor');if(!p||!e)return false;
                    const r=p.getBoundingClientRect();return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,
                    popupWidth:p.clientWidth,popupScrollWidth:p.scrollWidth,editorWidth:e.clientWidth,editorScrollWidth:e.scrollWidth,right:r.right,
                    matrix:document.querySelectorAll('.research-matrix button').length,groups:document.querySelectorAll('.lf-group').length};"""))
            js(expression("""const e=document.querySelector('[aria-label="Filter preset name"]');if(!e)return false;
                Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'QA15');e.dispatchEvent(new Event('input',{bubbles:true}));return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.research-presets button')].find(x=>x.textContent==='Save filter preset');if(!b||b.disabled)return false;b.click();return true;"""))
            js(expression("""const p=JSON.parse(localStorage.getItem('mbr-research-presets-alpha15-v1')||'{}').QA15;
              return p?.version===1&&p.stage==='rush'&&p.research.tree.items.length===3&&localStorage.getItem('mbr-research-presets-v1')===null;"""))
            # Extra independent preset mutation and JSON input tests (local fixture only).
            js(expression("""const b=[...document.querySelectorAll('.research-presets button')].find(x=>x.textContent==='Duplicate');if(!b||b.disabled)return false;b.click();return true;"""))
            js(expression("""const p=JSON.parse(localStorage.getItem('mbr-research-presets-alpha15-v1')||'{}');return p.QA15?.research.tree.items.length===3&&p['QA15 (2)']?.research.tree.items.length===3;"""))
            js(expression("""const b=[...document.querySelectorAll('.lf-group>.lf-row button')].find(x=>x.textContent==='+ Condition');if(!b)return false;b.click();return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.research-presets button')].find(x=>x.textContent==='Save filter preset');if(!b||b.disabled)return false;b.click();return true;"""))
            js(expression("""const p=JSON.parse(localStorage.getItem('mbr-research-presets-alpha15-v1')||'{}');return p.QA15?.research.tree.items.length===3&&p['QA15 (2)']?.research.tree.items.length===4;"""))
            js(expression("""const d=[...document.querySelectorAll('.research-options details')].find(e=>e.querySelector('summary')?.textContent.includes('Transfer preset'));if(!d)return false;if(!d.open)d.querySelector('summary').click();return d.open;"""))
            js(expression("""const b=[...document.querySelectorAll('.research-options button')].find(x=>x.textContent==='Export');if(!b||b.disabled)return false;b.click();return true;"""))
            js(expression("""const v=document.querySelector('[aria-label=JSON]')?.value;if(!v)return false;const p=JSON.parse(v);return p.version===1&&p.stage==='rush'&&p.research.tree.items.length===4;"""))
            js(expression("""const e=document.querySelector('[aria-label=JSON]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(e,'{\"version\":2}');e.dispatchEvent(new Event('input',{bubbles:true}));return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.research-options button')].find(x=>x.textContent==='Import and apply');if(!b||b.disabled)return false;b.click();return true;"""))
            js(expression("""return !!document.querySelector('.research-options [role=alert]')&&JSON.parse(localStorage.getItem('mbr-research-presets-alpha15-v1')).QA15.research.tree.items.length===3;"""))
            js(expression("""const e=document.querySelector('[aria-label=JSON]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(e,JSON.stringify(JSON.parse(localStorage.getItem('mbr-research-presets-alpha15-v1')).QA15));e.dispatchEvent(new Event('input',{bubbles:true}));return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.research-options button')].find(x=>x.textContent==='Import and apply');if(!b||b.disabled)return false;b.click();return true;"""))
            js(expression("""return !document.querySelector('.research-options [role=alert]')&&document.querySelectorAll('.archive-history tbody tr').length===1;"""))
            shot("alpha15-preset-transfer",expression("""return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"""))
            js(expression("""const b=[...document.querySelectorAll('.research-presets button')].find(x=>x.textContent==='Delete');if(!b)return false;b.click();return true;"""))
            js(expression("""const p=JSON.parse(localStorage.getItem('mbr-research-presets-alpha15-v1'));return !!p.QA15&&!p['QA15 (2)'];"""))
            js(expression("""localStorage.setItem('mbr-research-presets-v1',JSON.stringify({legacy:{basic:{},research:{holding:['AA']}}}));
                return JSON.parse(localStorage.getItem('mbr-research-presets-alpha15-v1')).QA15.research.tree.items.length===3;"""))
            js(expression("""const b=[...document.querySelectorAll('.research-options button')].find(x=>x.textContent==='Apply hand filters');if(!b||b.disabled)return false;b.click();return true;"""))
            only=expression("""return [...document.querySelectorAll('.archive-history tbody tr')].map(r=>r.querySelector('td')?.textContent).join(',')==='BR1';""")
            js(only)
            shot("alpha15-filtered-history",expression("""return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"""))
            js(expression("""const b=document.querySelector('[aria-label="Replay BR1"]');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelector('.replay .panelhead h2')?.textContent==='BR1'&&!!document.querySelector('.hr-arena');"""))
            js(expression("""const b=document.querySelector('[aria-label="Back to Hands"]');if(!b)return false;b.click();return true;"""))
            js(only)
            js(expression("""const b=document.querySelector('.filter-actions button[type=button]');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelectorAll('.archive-history tbody tr').length===2;"""))
            js(stage("Final"))
            js(expression("""const d=document.querySelector('.research-panel');if(!d)return false;if(!d.open)d.querySelector('summary').click();return d.open;"""))
            js(expression("""const el=document.querySelector('[aria-label="Load filter preset"]');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'QA15');el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(only)
            js(expression("""return [...document.querySelectorAll('.workspace-stages button')].some(b=>b.textContent==='Rush'&&b.classList.contains('active'))||document.querySelector('.research-active .badge')!=null;"""))
            js(expression("""const d=document.querySelector('.research-panel');if(d?.open)d.querySelector('summary').click();return true;"""))
            js(expression("""const b=document.querySelector('.filter-actions button[type=button]');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelectorAll('.archive-history tbody tr').length===2;"""))
        if not self.baseline:
            # Alpha.16 end-to-end stack partitions, mode switch and replay context.
            js(stage("Rush"))
            js(nav("Positions"))
            js(expression("""const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Stacks');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelector('.stack-grid tfoot td')?.textContent.trim()==='2';"""))
            for name,w,h in sizes:
                resize(w,h)
                shot(name+"-alpha16-stacks",expression("""const g=document.querySelector('.stack-grid');if(!g)return false;return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,rows:g.querySelectorAll('tbody tr').length};"""))
            js(expression("""const b=[...document.querySelectorAll('.stack-grid tbody th button')].find(x=>x.textContent==='5–<10 BB');if(!b)return false;b.click();return true;"""))
            js(expression("""return [...document.querySelectorAll('.archive-history tbody tr')].map(r=>r.querySelector('td')?.textContent).join(',')==='BR1';"""))
            js(expression("""const b=document.querySelector('[aria-label="Replay BR1"]');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelector('.replay .panelhead h2')?.textContent==='BR1';"""))
            js(expression("""const b=document.querySelector('[aria-label="Back to Positions"]');if(!b)return false;b.click();return true;"""))
            js(expression("""return [...document.querySelectorAll('.archive-history tbody tr')].map(r=>r.querySelector('td')?.textContent).join(',')==='BR1';"""))
            js(expression("""const d=document.querySelector('.stack-view .analysis-extra');if(!d)return false;if(!d.open)d.querySelector('summary').click();return d.open;"""))
            js(expression("""return document.querySelector('.selection-graph .plotSvg')&&document.querySelector('.selection-graph .plot').clientHeight>=100&&document.querySelectorAll('.selection-graph .legend button').length>=4;"""))
            js(expression("""const e=document.querySelector('.selection-graph');if(!e)return false;e.scrollIntoView({block:'start'});return true;"""))
            shot("alpha16-result-graph",expression("return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
            js(expression("""const b=[...document.querySelectorAll('.selection-graph .workspace-stages button')].find(x=>x.textContent==='Comparison');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelector('.selection-graph .plotSvg')&&document.querySelector('.selection-graph .plot').clientHeight>=100&&document.querySelectorAll('.selection-graph .legend button').length===1;"""))
            shot("alpha16-stack-compare",expression("return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
            js(expression("""const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Positions × stacks');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelector('.stack-grid thead th')?.textContent==='Position'&&document.querySelector('.stack-grid tfoot td')?.textContent.trim()==='2';"""))
            for name,w,h in sizes:
                resize(w,h)
                shot(name+"-alpha16-cross",expression("""const g=document.querySelector('.stack-grid');if(!g)return false;return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,rows:g.querySelectorAll('tbody tr').length};"""))
            js(expression("""const e=document.querySelector('[aria-label="Stack boundaries (BB)"]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'5, 5');e.dispatchEvent(new Event('input',{bubbles:true}));return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.stack-boundaries button')].find(x=>x.textContent==='Apply boundaries');if(!b)return false;b.click();return true;"""))
            js(expression("""return !!document.querySelector('.stack-view [role=alert]');"""))
            js(expression("""const e=document.querySelector('[aria-label="Stack boundaries (BB)"]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'4, 5, 10');e.dispatchEvent(new Event('input',{bubbles:true}));return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.stack-boundaries button')].find(x=>x.textContent==='Apply boundaries');if(!b)return false;b.click();return true;"""))
            js(expression("""const p=JSON.parse(localStorage.getItem('mbr-stack-settings-alpha16-v1')||'{}');return p.rush?.edges.join(',')==='4,5,10'&&!document.querySelector('.stack-view [role=alert]');"""))
            js(expression("""const e=document.querySelector('[aria-label="Stack basis"]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'opponent');e.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(expression("""const e=document.querySelector('[aria-label="Stack opponent role"]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'open');e.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(expression("""return [...document.querySelectorAll('.stack-grid tbody tr')].some(r=>r.querySelector('th')?.textContent==='BTN'&&r.textContent.includes('5–<10 BB'));"""))
            shot("alpha16-role-bound",expression("return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
            js(stage("Final"))
            js(expression("""const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Stacks');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelector('.stack-grid tfoot td')?.textContent.trim()==='3';"""))
            shot("alpha16-final-stacks",expression("return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
            js(stage("Rush"))
            js(expression("""const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Stacks');if(!b)return false;b.click();return true;"""))
            js(expression("""return document.querySelector('[aria-label="Stack boundaries (BB)"]')?.value==='4, 5, 10'&&document.querySelector('[aria-label="Stack basis"]')?.value==='opponent';"""))
            js(expression("""const b=[...document.querySelectorAll('.stack-boundaries button')].find(x=>x.textContent==='Default boundaries');if(!b)return false;b.click();return true;"""))
        if not self.baseline:
            js(nav("Graphs"))
            js(expression("""return !!document.querySelector('.desktop-graph .plotSvg')&&document.querySelector('.desktop-graph .plot').clientHeight>=100&&document.querySelectorAll('.desktop-graph .legend button').length>=4;"""))
            js(expression("""const b=[...document.querySelectorAll('.desktop-graph .workspace-stages button')].find(x=>x.textContent==='Comparison');if(!b)return false;b.click();return true;"""))
            js(expression("""return !!document.querySelector('.desktop-graph .plotSvg')&&!!document.querySelector('.desktop-graph [aria-label="Comparison axis"]');"""))
            js(expression("""const e=document.querySelector('[aria-label="Comparison axis"]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'stack');e.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            shot("alpha16-graphs-comparison",expression("return !!document.querySelector('.desktop-graph .plotSvg')&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
        js(nav("Settings"))
        js(expression("""const el=document.querySelector('[aria-label="Language"]');if(!el)return false;
            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'ru');el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
        resize(*(sizes[0][1:] if scale else (1256,656)))
        js(nav("Overview"))
        shot("ru-overview",expression("return document.documentElement.lang==='ru'&&!!document.querySelector('.metrics')&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
        if not self.baseline:
            js(expression("""const d=document.querySelector('.research-panel');if(!d)return false;if(!d.open)d.querySelector('summary').click();return d.open;"""))
            js(expression("""const b=[...document.querySelectorAll('.lf-editor button')].find(x=>x.textContent.includes('Конструктор условий'));if(!b)return false;b.click();return true;"""))
            shot("ru-alpha15-filters",expression("""const p=document.querySelector('.research-popup'),e=document.querySelector('.lf-editor');if(!p||!e)return false;
                return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,popupWidth:p.clientWidth,popupScrollWidth:p.scrollWidth,editorWidth:e.clientWidth,editorScrollWidth:e.scrollWidth,right:p.getBoundingClientRect().right,matrix:document.querySelectorAll('.research-matrix button').length,groups:document.querySelectorAll('.lf-group').length};"""))
            js(expression("""const d=document.querySelector('.research-panel');if(d?.open)d.querySelector('summary').click();return true;"""))
            js(expression("""const b=document.querySelector('.filter-actions button[type=button]');if(!b)return false;b.click();return true;"""))

        if not self.baseline:
            js(nav("Positions"))
            js(expression("""const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Стеки');if(!b)return false;b.click();return true;"""))
            shot("ru-alpha16-stacks",expression("return !!document.querySelector('.stack-grid')&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
        js(nav("Player Profile"))
        shot("ru-profile",expression("return !!document.querySelector('.pro-layout')&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
        js(nav("Replayer"))
        for code in select_hand("BR1"):
            js(code)
        shot("ru-replayer",controls())

        if os.environ.get("MBR_LAYOUT_ACCEPTANCE"):
            steps.clear()
            resize(*sizes[0][1:])
            def overview_check(stage_name,lang):
                # Exact synthetic fixture ledger; no purchase or strategy thresholds.
                expected={"Rush":["100.0%","100.0%","—"],"Final":["66.7%","0.0%","0.0%"]}[stage_name]
                if lang=="ru": expected=[v.replace(".",",") for v in expected]
                return expression("""
                  const rows=[...document.querySelectorAll('.stat-summary-grid>section:first-child .stat-summary-row')];
                  const cards=[...document.querySelectorAll('.metrics .metric:not(.finance-roi) .value')];
                  const expected="""+json.dumps(expected)+""";
                  if(rows.length!==8||cards.length!==6)return false;
                  if(rows.slice(0,3).map(r=>r.querySelector('button').textContent).join(',')!=='VPIP,PFR,RFI')return false;
                  if(rows.slice(0,3).some((r,i)=>r.querySelector('strong').textContent!==expected[i]))return false;
                  if(!cards.slice(1).every(e=>e.classList.contains('positive'))||cards[0].matches('.positive,.negative'))return false;
                  if(rows.some(r=>getComputedStyle(r.querySelector('strong')).textAlign!=='right'))return false;
                  return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,
                    cards:cards.length,stats:rows.map(r=>[r.querySelector('button').textContent,r.querySelector('strong').textContent,r.querySelector('small').textContent]),
                    metrics:cards.map(e=>[e.textContent,getComputedStyle(e).color])};""")
            def aligned_position():
                return expression("""const g=document.querySelector('.position-grid');if(!g||!g.querySelector('tbody td'))return false;
                  const values=[...g.querySelectorAll('tbody td,tfoot td')];
                  if(values.some(e=>getComputedStyle(e).textAlign!=='right'))return false;
                  if(values.some(e=>{if(!e.textContent.trim())return false;
                    const b=e.querySelector('.history-link')||e;const range=document.createRange();range.selectNodeContents(b);
                    const right=range.getBoundingClientRect().right;
                    return Math.abs(e.getBoundingClientRect().right-parseFloat(getComputedStyle(e).paddingRight)-right)>2;
                  }))return false;
                  return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,
                    numericCells:values.length,dashes:values.filter(e=>e.textContent.trim()==='—').length};""")
            for st in ("Rush","Final"):
                js(stage(st));js(nav("Overview"));shot(f"acceptance-en-{st}-overview",overview_check(st,"en"))
                js(nav("Positions"));shot(f"acceptance-en-{st}-positions",aligned_position())
                js(expression("""const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Stacks');if(!b)return false;b.click();return true;"""))
                shot(f"acceptance-en-{st}-stacks",aligned_position())
                js(expression("""const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Positions × stacks');if(!b)return false;b.click();return true;"""))
                shot(f"acceptance-en-{st}-cross",aligned_position())
            # Final BTN sample: zero non-showdown, with actual observations.
            js(nav("Overview"))
            js(expression("""const el=document.querySelector('.filter-position select');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'BTN');
                el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(expression("const b=document.querySelector('.filter-actions button[type=submit]');if(!b||b.disabled)return false;b.click();return true;"))
            shot("acceptance-en-zero",expression("""const e=document.querySelector('[data-metric=non-showdown] .value');
                return e?.textContent==='0.00'&&!e.matches('.positive,.negative')&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,color:getComputedStyle(e).color};"""))
            js(expression("const b=document.querySelector('.filter-actions button[type=button]');if(!b)return false;b.click();return true;"))
            js(nav("Settings"))
            js(expression("""const el=document.querySelector('[aria-label="Language"]');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'ru');el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            for st in ("Rush","Final"):
                js(stage(st));js(nav("Overview"));shot(f"acceptance-ru-{st}-overview",overview_check(st,"ru"))
        if os.environ.get("MBR_LAYOUT_ACCEPTANCE_LOSS"):
            steps.clear()
            resize(*sizes[0][1:])
            js(stage("Rush"));js(nav("Overview"))
            shot("acceptance-mixed-signs",expression("""const cards=[...document.querySelectorAll('.metrics .metric:not(.finance-roi) .value')];
              if(cards.length!==6)return false;
              const expected=['','negative','positive','negative','positive','positive'];
              if(cards.some((v,i)=>expected[i]?!v.classList.contains(expected[i]):v.matches('.positive,.negative')))return false;
              return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,
                metrics:cards.map(e=>[e.textContent,getComputedStyle(e).color])};"""))
        if os.environ.get("MBR_LAYOUT_FINAL_STARTS"):
            steps.clear()
            resize(*sizes[0][1:])
            def flow_check(lang):
                return expression("""const rows=[...document.querySelectorAll('.flow-metric-group dd')];
                   const v=rows.map(e=>Number(e.textContent.trim().replace(/[%\\s]/g,'').replace("""+
                   ("/,/g,'.'" if lang=="ru" else "/,/g,''")+""")));
                   const expected=[3,2,1,66.67,684,3,1026,1026,5.70,7,3,2,0,100];
                   const bins=[...document.querySelectorAll('.histogram-grid button b')].map(e=>Number(e.textContent.split('·')[0]));
                   return v.length===expected.length&&v.every((x,i)=>Math.abs(x-expected[i])<0.000001)&&bins.join(',')==='0,0,2,0,0,0'&&
                     {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,metrics:v,bins};""")
            js(nav("Rush → Final"))
            shot("short-final-starts-en",flow_check("en"))
            js(nav("Settings"))
            js(expression("""const el=document.querySelector('[aria-label="Language"]');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'ru');el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(nav("Rush → Final"))
            shot("short-final-starts-ru",flow_check("ru"))
        if os.environ.get("MBR_LAYOUT_POLISH"):
            # Small visual-only pass on the existing five-hand fixture.
            steps.clear()
            resize(*sizes[0][1:])
            def visual(selector):
                return expression("return !!document.querySelector("+json.dumps(selector)+")&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};")
            for st in ("Rush","Final"):
                js(stage(st));js(nav("Overview"));shot("overview-"+st,expression("return !!document.querySelector('.metrics .value')&&[...document.querySelectorAll('.stat-summary-grid h3')].length===3&&[...document.querySelectorAll('.stat-summary-grid h3')].every(e=>e.offsetHeight>0)&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
                js(nav("Positions"));shot("positions-"+st,visual(".position-grid tbody td"))
                js(nav("Player Profile"));shot("profile-"+st,visual(".pro-profile .pro-layout"))
                for family in ("opening","cbet","results"):
                    js(expression(f"const b=document.querySelector('[data-popup-open={family}]');if(!b)return false;b.click();return true;"))
                    shot("popup-"+st+"-"+family,visual(".tactical-popup .popup-table tbody"))
                    js(expression("const b=[...document.querySelectorAll('.popup-head-actions button')].at(-1);if(!b)return false;b.click();return true;"))
            js(stage("Rush"));js(nav("Overview"))
            js(expression("""const el=document.querySelector('.filter-position select');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'BTN');
                el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(expression("const b=document.querySelector('.filter-actions button[type=submit]');if(!b||b.disabled)return false;b.click();return true;"))
            shot("active-global-filter",visual(".workspace-scope"))
        if os.environ.get("MBR_LAYOUT_POLISH_FLOW"):
            steps.clear()
            resize(*sizes[0][1:])
            js(nav("Rush → Final"))
            shot("rush-final-en",expression("return !!document.querySelector('.flow-metric-group dd')&&[...document.querySelectorAll('.flow-metric-group h3')].length===3&&[...document.querySelectorAll('.flow-metric-group h3')].every(e=>e.offsetHeight>0)&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
            js(nav("Settings"))
            js(expression("""const el=document.querySelector('[aria-label="Language"]');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'ru');el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(nav("Rush → Final"))
            shot("rush-final-ru",expression("return document.documentElement.lang==='ru'&&!!document.querySelector('.flow-metric-group dd')&&[...document.querySelectorAll('.flow-metric-group h3')].length===3&&[...document.querySelectorAll('.flow-metric-group h3')].every(e=>e.offsetHeight>0)&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
        if os.environ.get("MBR_LAYOUT_CBET"):
            steps.clear()
            def open_family(family):
                js(expression(f"const b=document.querySelector('[data-popup-open={family}]');if(!b)return false;b.click();return true;"))
            def close_family():
                js(expression("const b=[...document.querySelectorAll('.popup-head-actions button')].at(-1);if(!b)return false;b.click();return true;"))
            def cell(band, idx, value):
                return expression(f"return document.querySelector('[data-cbet-band={band}]')?.children[{idx}]?.textContent.trim()==={json.dumps(value)};")
            def cshot(name):
                js(expression("const b=document.querySelector('.cbet-table');if(!b)return false;if(innerHeight<600)b.scrollIntoView({block:'center'});return true;"))
                shot(name,expression("return !!document.querySelector('.cbet-table')&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth};"))
            def select_val(label,value):
                js(expression(f"const e=document.querySelector('[aria-label={json.dumps(label)}]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('change',{{bubbles:true}}));return true;"))
            for name,w,h in sizes:
                resize(w,h);js(nav("Player Profile"));open_family("cbet")
                js(cell("quarter",2,"2"));select_val("C-Bet stack band","1");js(cell("total",2,"0"));select_val("C-Bet stack band","3");js(cell("quarter",2,"2"));select_val("C-Bet stack band","");js(cell("quarter",2,"2"));cshot(name+"-rush-sizing")
                js(expression("const b=document.querySelector('[data-cbet-band=quarter] td:nth-child(6) button');if(!b||b.disabled)return false;b.click();return true;"))
                js(expression("return document.querySelector('.cbet-drill .archive-history tbody tr td')?.textContent==='BR202';"))
                js(expression("const b=document.querySelector('.cbet-drill [aria-label=\"Replay BR202\"]');if(!b)return false;b.click();return true;"))
                js(expression("return document.querySelector('.replay .panelhead h2')?.textContent==='BR202';"))
                js(expression("const b=document.querySelector('[aria-label=\"Back to Player Profile\"]');if(!b)return false;b.click();return true;"))
                js(expression("return !!document.querySelector('.cbet-drill .archive-history tbody tr');"))
                js(expression("const b=[...document.querySelectorAll('.cbet-drill .analysis-toolbar button')].find(x=>x.textContent==='Matrix');if(!b)return false;b.click();return true;"))
                js(expression("return document.querySelectorAll('.cbet-drill .night-matrix button').length===169;"))
                cshot(name+"-matrix-context")
                close_family();js(stage("Final"));js(nav("Positions"))
                js(expression("const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Stacks');if(!b)return false;b.click();return true;"))
                select_val("Stack basis","opponent")
                js(expression("return JSON.parse(localStorage.getItem('mbr-stack-settings-alpha16-v1')||'{}').final?.basis==='opponent';"))
                js(nav("Player Profile"));open_family("cbet")
                select_val("C-Bet stack band","5");js(cell("third",2,"1"));select_val("C-Bet stack band","");
                js(cell("third",2,"1"));cshot(name+"-final-sizing")
                select_val("C-Bet street","2");js(cell("half",2,"1"));cshot(name+"-turn-sizing")
                select_val("C-Bet street","3");select_val("C-Bet street","1");js(cell("third",2,"1"))
                close_family();open_family("vscbet");js(cell("third",2,"1"));cshot(name+"-vs-sizing")
                close_family();open_family("delay");js(cell("third",2,"1"));cshot(name+"-missed-oop")
                close_family();js(stage("Rush"))
            js(nav("Settings"));select_val("Language","ru");js(nav("Player Profile"));open_family("cbet");js(cell("quarter",2,"2"));cshot("ru-cbet-sizing")
        if os.environ.get("MBR_LAYOUT_FINANCIAL"):
            steps.clear()
            resize(*sizes[0][1:])
            def ready(selector, condition="true"):
                return expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||!({condition}))return false;return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,text:e.textContent}};")
            js(nav("Overview"))
            shot("financial-overview-rush",ready('[data-metric="roi"] .value',"e.textContent==='+46.43%'&&e.classList.contains('positive')"))
            js(expression("const e=document.querySelector('.financial-results');if(!e||e.querySelectorAll('tbody tr').length!==2)return false;e.scrollIntoView({block:'center'});return true;"))
            shot("financial-table",ready(".financial-results","e.querySelectorAll('tbody tr').length===2&&e.querySelector('tfoot').textContent.includes('+3.25')"))
            js(stage("Final"));js(nav("Overview"))
            shot("financial-final",ready('[data-metric="roi"] .value',"e.textContent==='+46.43%'"))
            js(nav("Graphs"))
            js(expression("const b=[...document.querySelectorAll('.graph-workbench button')].find(e=>e.textContent==='USD');if(!b)return false;b.click();return true;"))
            shot("financial-usd-graph",ready(".financial-graph","e.querySelector('.legend')?.textContent.includes('+3.25 USD')&&!e.querySelector('.legend').textContent.includes('EV')&&!!e.querySelector('.plotSvg')"))
            js(nav("Settings"))
            js(expression("""const el=document.querySelector('[aria-label="Language"]');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'ru');el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(nav("Overview"))
            shot("financial-ru",ready('[data-metric="roi"] .value',"document.documentElement.lang==='ru'&&e.textContent==='+46,43%'"))
            js(nav("Graphs"))
            js(expression("const b=[...document.querySelectorAll('.graph-workbench button')].find(e=>e.textContent==='USD');if(!b)return false;b.click();return true;"))
            shot("financial-usd-ru",ready(".financial-graph","e.querySelector('.legend')?.textContent.includes('+3,25 USD')&&!e.querySelector('.legend').textContent.includes('EV')"))
        if os.environ.get("MBR_LAYOUT_SESSIONS"):
            steps.clear()
            resize(*sizes[0][1:])
            def ready(selector, condition="true"):
                return expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||!({condition}))return false;return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,text:e.textContent}};")
            js(nav("Sessions"))
            shot("sessions-latest",ready('[data-session="3"]',"""document.querySelectorAll('.session-item').length===2&&document.querySelector('.session-sidebar').getBoundingClientRect().width>=190&&document.querySelector('.session-sidebar').scrollWidth<=document.querySelector('.session-sidebar').clientWidth+1&&getComputedStyle(document.querySelector('.session-row')).display!=='none'&&e.querySelector('[data-session-metric="Profit"] dd')?.textContent==='+2.00 $'&&e.querySelector('[data-session-metric="Session duration"] dd')?.textContent==='0:24:59'"""))
            js(expression("""const e=document.querySelector('.session-calendar input');if(!e)return false;
                Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'2026-01-01');e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            shot("sessions-midnight",ready('[data-session="1"]',"""e.querySelector('[data-session-metric="Profit"] dd')?.textContent==='+1.00 $'&&e.querySelector('[data-session-metric="Session duration"] dd')?.textContent==='1:30:00'"""))
            js(expression("""const b=[...document.querySelectorAll('.session-graph .graph-workbench button')].find(e=>e.textContent==='USD');if(!b)return false;b.click();return true;"""))
            js(expression("""const e=document.querySelector('.session-graph .financial-graph');if(!e?.querySelector('.plotSvg'))return false;e.scrollIntoView({block:'center'});return true;"""))
            shot("sessions-usd",ready(".session-graph .financial-graph","e.querySelector('.legend')?.textContent.includes('+1.00 USD')&&!e.querySelector('.legend').textContent.includes('EV')"))
            js(stage("Final"))
            js(expression("""const b=[...document.querySelectorAll('.session-graph .graph-workbench button')].find(e=>e.textContent==='BB');if(!b)return false;b.click();return true;"""))
            js(expression("""const e=document.querySelector('.session-history summary');if(!e)return false;e.click();return true;"""))
            js(expression("""const e=document.querySelector('.session-history .history-grid');if(!e)return false;e.scrollIntoView({block:'center'});return true;"""))
            shot("sessions-final-history",ready(".session-history","e.querySelectorAll('.history-grid tbody tr').length===1&&e.querySelector('.history-grid tbody').textContent.includes('BR5')"))
            js(expression("""const b=document.querySelector('.session-history [aria-label="Replay BR5"]');if(!b)return false;b.click();return true;"""))
            shot("sessions-replay",ready(".replay","e.querySelector('.panelhead h2')?.textContent==='BR5'"))
            js(expression("""const b=document.querySelector('[aria-label="Back to Sessions"]');if(!b)return false;b.click();return true;"""))
            shot("sessions-return",ready('[data-session="1"]',"""e.querySelector('[data-session-metric="Profit"] dd')?.textContent==='+1.00 $'"""))
            js(expression("""const e=document.querySelector('.session-settings input');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'31');e.dispatchEvent(new Event('input',{bubbles:true}));return true;"""))
            js(expression("""const b=document.querySelector('.session-settings button');if(!b||b.disabled)return false;b.click();return true;"""))
            shot("sessions-gap",ready(".sessions-layout", """e.querySelectorAll('.session-item').length===1&&e.querySelector('[data-session-metric="Profit"] dd')?.textContent==='+3.00 $'"""))
            js(nav("Settings"))
            js(expression("""const el=document.querySelector('[aria-label="Language"]');if(!el)return false;
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(el,'ru');el.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(nav("Sessions"))
            shot("sessions-ru",ready(".sessions-layout","""document.documentElement.lang==='ru'&&e.querySelector('[data-session-metric="Profit"] dd')?.textContent==='+3,00 $'"""))
        if os.environ.get("MBR_LAYOUT_ALPHA22"):
            steps.clear()
            resize(1024,680)
            js(nav("Overview"))
            js(expression("""const b=document.querySelector('.stat-help-button');if(!b)return false;b.focus();return true;"""))
            def tip():
                return expression("""const e=document.querySelector('.portal-tip');if(!e||!e.textContent)return false;const r=e.getBoundingClientRect();return r.left>=0&&r.top>=0&&r.right<=innerWidth&&r.bottom<=innerHeight&&e.parentNode===document.body&&{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,text:e.textContent};""")
            shot("alpha22-overview-tip",tip())
            js(nav("Player Profile"))
            js(expression("""const b=document.querySelector('.pro-value[data-stat-tooltip]');if(!b)return false;b.focus();return true;"""))
            shot("alpha22-profile-tip",tip())
            js(nav("Positions"))
            js(expression("""const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Stacks');if(!b)return false;b.click();return true;"""))
            def select_val(label,value):
                js(expression(f"""const e=document.querySelector('[aria-label={json.dumps(label)}]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('change',{{bubbles:true}}));return true;"""))
            select_val("Stack basis","opponent")
            select_val("Stack opponent role","open")
            shot("alpha22-role-coverage",expression("""const e=document.querySelector('.stack-grid');if(!e||!document.querySelector('.stack-boundaries')?.textContent.includes('Relevant sample:'))return false;return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,rows:e.querySelectorAll('tbody tr').length,coverage:document.querySelector('.stack-boundaries').textContent};"""))
            js(stage("Final"));js(nav("Overview"))
            js(expression("""const b=document.querySelector('.stat-help-button');if(!b)return false;b.focus();return true;"""))
            shot("alpha22-final-tip",tip())
        if os.environ.get("MBR_LAYOUT_ALPHA23"):
            steps.clear()
            self.fixture=os.environ["MBR_LAYOUT_ALPHA23_NEW"]
            resize(1024,680)
            def capture(selector, condition="true"):
                return expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||!({condition}))return false;return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,text:e.textContent.slice(0,2000)}};")
            def click(selector):
                js(expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||e.disabled)return false;e.click();return true;"))
            def change(label,value,tag="HTMLInputElement",event="input"):
                js(expression(f"""const e=document.querySelector('[aria-label={json.dumps(label)}]');if(!e)return false;
                    Object.getOwnPropertyDescriptor({tag}.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('{event}',{{bubbles:true}}));return true;"""))
            js(nav("Player Profile"))
            click('[data-popup-open="three"]')
            change("Popup breakdown","opener","HTMLSelectElement","change")
            js(expression("""const b=[...document.querySelectorAll('.tactical-popup [data-leak-stat="3bet"]')].find(x=>x.getAttribute('aria-label')?.includes('UTG'));if(!b)return false;
                const r=b.getBoundingClientRect();b.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,button:2,clientX:r.left,clientY:r.top}));return true;"""))
            click(".leak-menu button")
            shot("alpha23-goal-preview",capture(".leak-dialog","e.querySelector('[data-leak-preview]')?.textContent.includes('1/1')&&e.textContent.includes('UTG')"))
            change("Goal name","UTG 3bet goal")
            change("Coach note","Track exact opener","HTMLTextAreaElement")
            change("Direction","decrease","HTMLSelectElement","change")
            change("Target (%)","50")
            click('.leak-dialog input[type="checkbox"]')
            click('.leak-dialog button[type="submit"]')
            js(expression("return !document.querySelector('.leak-dialog');"))
            js(expression("""const b=[...document.querySelectorAll('.tactical-popup button')].find(x=>x.textContent==='Close');if(!b)return false;b.click();return true;"""))
            js(nav("Overview"))
            shot("alpha23-pinned-before",capture(".leak-pinned","e.textContent.includes('UTG 3bet goal')&&e.textContent.includes('100.0%')"))
            click('[aria-label="Import hands"]')
            js(expression("""const e=document.querySelector('.modalbody');if(!e||!e.textContent.includes('Imported: 3'))return false;
                const b=document.querySelector('.overlay [aria-label="Close"]');if(!b)return false;b.click();return true;"""))
            shot("alpha23-pinned-after",capture(".leak-pinned","e.textContent.includes('UTG 3bet goal')&&e.textContent.includes('50.0%')&&e.textContent.includes('1/2')"))
            click(".leak-card")
            shot("alpha23-tracking-progress",capture(".leak-workspace","e.querySelector('.leak-metrics')?.textContent.includes('1/2')&&e.querySelector('.leak-chart-baseline')?.textContent.includes('1/1')&&!!e.querySelector('.leak-plot')"))
            js(expression("""const e=document.querySelector('.leak-graph');if(!e)return false;e.scrollIntoView({block:'center'});return true;"""))
            shot("alpha23-chart",capture(".leak-plot","e.querySelectorAll('circle').length>=3&&e.getBoundingClientRect().right<=innerWidth&&e.getBoundingClientRect().top>=0&&e.getBoundingClientRect().bottom<=innerHeight"))
            js(expression("""document.querySelector('.leak-help')?.scrollIntoView({block:'start'});return true;"""))
            click(".leak-help summary")
            shot("alpha23-help",capture(".leak-help","e.open&&e.textContent.includes('does not prove')"))
            click(".leak-help summary")
            click(".leak-history summary")
            js(expression("""const e=document.querySelector(".leak-history");if(!e?.querySelector(".history-grid"))return false;e.scrollIntoView({block:"start"});return true;"""))
            shot("alpha23-opportunity-hands",capture(".leak-history","e.querySelectorAll('.history-grid tbody tr').length===2&&e.textContent.includes('BR9501')&&e.textContent.includes('BR9502')&&!e.textContent.includes('BR9503')"))
            click('[aria-label="Replay BR9502"]')
            shot("alpha23-replay",capture(".replay","e.querySelector('.panelhead h2')?.textContent==='BR9502'"))
            click('[aria-label="Back to Leak Tracker"]')
            shot("alpha23-return",capture(".leak-workspace","e.querySelector('.leak-metrics')?.textContent.includes('1/2')&&e.querySelector('.leak-detail')?.textContent.includes('UTG 3bet goal')"))
            js(expression("""const b=[...document.querySelectorAll('.leak-detail button')].find(x=>x.textContent==='Edit goal');if(!b)return false;b.click();return true;"""))
            change("Target (%)","60")
            click('.leak-detail form button[type="submit"]')
            js(expression("""const e=document.querySelector('.leak-metrics');return !!e&&e.textContent.includes('60.0%')&&e.textContent.includes('1/2')&&e.textContent.includes('1/1');"""))
            js(expression("""const b=[...document.querySelectorAll('.leak-detail button')].find(x=>x.textContent==='Archive goal');if(!b||b.disabled)return false;b.click();return true;"""))
            js(expression("""const b=[...document.querySelectorAll('.leak-detail button')].find(x=>x.textContent==='Restore goal');if(!b||b.disabled)return false;b.click();return true;"""))
            js(expression("""return !![...document.querySelectorAll('.leak-detail button')].find(x=>x.textContent==='Archive goal')&&document.querySelector('.leak-metrics')?.textContent.includes('1/2');"""))
            js(nav("Settings"))
            change("Language","ru","HTMLSelectElement","change")
            js(nav("Overview"))
            click(".leak-card")
            shot("alpha23-ru",capture(".leak-workspace","document.documentElement.lang==='ru'&&e.querySelector('.leak-information')?.textContent.includes('Информативность')"))
        if os.environ.get("MBR_LAYOUT_ALPHA231"):
            steps.clear()
            self.fixture=os.environ["MBR_LAYOUT_ALPHA23_NEW"]
            resize(1342,704)
            def capture(selector, condition="true"):
                return expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||!({condition}))return false;return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,text:e.textContent.slice(0,2000)}};")
            def click(selector):
                js(expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||e.disabled)return false;e.click();return true;"))
            def change(label,value,tag="HTMLInputElement",event="input"):
                js(expression(f"""const e=document.querySelector('[aria-label={json.dumps(label)}]');if(!e)return false;
                    Object.getOwnPropertyDescriptor({tag}.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('{event}',{{bubbles:true}}));return true;"""))
            def context_click(selector,wait="true"):
                js(expression(f"""const b=document.querySelector({json.dumps(selector)});if(!b||!({wait}))return false;
                    const r=b.getBoundingClientRect();b.dispatchEvent(new MouseEvent('contextmenu',{{bubbles:true,button:2,clientX:r.left,clientY:r.top}}));return true;"""))
                click(".leak-menu button")
            def save_goal(name,target=None):
                js(expression("return !!document.querySelector('.leak-dialog [data-leak-preview]');"))
                change("Goal name",name)
                if target is not None:
                    change("Direction","decrease","HTMLSelectElement","change")
                    change("Target (%)",target)
                click('.leak-dialog input[type="checkbox"]')
                click('.leak-dialog button[type="submit"]')
                js(expression("return !document.querySelector('.leak-dialog');"))
            def card_check(name,stage_name,count,extra="true"):
                stage_literal=json.dumps(stage_name)
                check=f"""e.children.length==={count}&&[...e.querySelectorAll('.leak-card')].every(c=>c.dataset.stage==={stage_literal}&&Math.abs(c.getBoundingClientRect().height-e.previousElementSibling.querySelector('.metric').getBoundingClientRect().height)<=1)&&e.previousElementSibling.classList.contains('metrics')&&[...e.querySelectorAll('.leak-card-title,.leak-card-context')].every(c=>c.clientHeight+1>=parseFloat(getComputedStyle(c).lineHeight))&&[...e.querySelectorAll('.leak-card')].every(c=>c.querySelector('.leak-card-bottom').getBoundingClientRect().bottom<=c.getBoundingClientRect().bottom+1)&&({extra})"""
                shot(name,capture(".leak-pinned",check))
            def results_shot(name,lang):
                js(expression("""const e=document.querySelector('.overview-results');if(!e?.querySelector('.financial-results tfoot')||e.querySelectorAll(':scope > section').length!==2)return false;e.scrollIntoView({block:'center'});return true;"""))
                shot(name,expression(f"""const e=document.querySelector('.overview-results'),f=e?.querySelector('.financial-results'),t=e?.querySelector(':scope > section:not(.financial-results)'),s=f?.querySelector('.finance-table-scroll');if(!f||!t||!s||document.documentElement.lang!=={json.dumps(lang)})return false;
                    const fr=f.getBoundingClientRect(),tr=t.getBoundingClientRect();if(Math.abs(fr.top-tr.top)>1||fr.right>tr.left+1||s.scrollWidth>s.clientWidth+1||f.querySelector('header').getBoundingClientRect().height>48||t.querySelector('header').getBoundingClientRect().height>48||[...document.querySelector('.workspace-page').childNodes].some(n=>n.nodeType===3&&n.textContent.trim()==='0')||f.querySelectorAll('tbody tr').length!==2||!f.querySelector('tfoot').textContent.includes({json.dumps('+3,25' if lang=='ru' else '+3.25')}))return false;
                    return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,financialWidth:fr.width,tournamentWidth:tr.width,tableWidth:s.clientWidth,tableScrollWidth:s.scrollWidth,text:e.textContent.slice(0,2000)}};"""))
            js(nav("Overview"))
            shot("alpha231-no-pins",capture(".metrics","e.children.length===7&&!document.querySelector('.leak-pinned')"))
            results_shot("alpha231-results-rush","en")
            js(nav("Player Profile"))
            click('[data-popup-open="three"]')
            change("Popup breakdown","opener","HTMLSelectElement","change")
            js(expression("""const b=[...document.querySelectorAll('.tactical-popup [data-leak-stat="3bet"]')].find(x=>x.getAttribute('aria-label')?.includes('UTG'));if(!b)return false;
                const r=b.getBoundingClientRect();b.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,button:2,clientX:r.left,clientY:r.top}));return true;"""))
            click(".leak-menu button")
            js(expression("""return document.querySelector('.leak-dialog [data-leak-preview]')?.textContent.includes('1/1');"""))
            save_goal("UTG 3bet goal","50")
            js(expression("""const b=[...document.querySelectorAll('.tactical-popup button')].find(x=>x.textContent==='Close');if(!b)return false;b.click();return true;"""))
            js(nav("Overview"))
            card_check("alpha231-one-empty","rush",1,"e.textContent.includes('UTG 3bet goal')&&e.querySelector('.value').textContent==='—'&&!e.querySelector('.leak-spark')")
            context_click('.stats [data-leak-stat="VPIP"]')
            save_goal("Rush VPIP watch")
            card_check("alpha231-multiple-rush","rush",2,"e.textContent.includes('Observe only')&&e.textContent.includes('UTG 3bet goal')&&e.querySelectorAll('.leak-card-target').length===1")
            js(stage("Final"))
            js(nav("Overview"))
            shot("alpha231-final-no-rush",capture(".metrics","e.children.length===7&&e.querySelector('.metric small')?.textContent.includes('Final')&&!document.querySelector('.leak-pinned')"))
            context_click('.stats [data-leak-stat="VPIP"]')
            save_goal("Final VPIP watch")
            card_check("alpha231-final-only","final",1,"e.textContent.includes('Final VPIP watch')&&!e.textContent.includes('Rush VPIP watch')")
            results_shot("alpha231-results-final","en")
            js(stage("Rush"))
            js(nav("Overview"))
            card_check("alpha231-rush-restored","rush",2,"!e.textContent.includes('Final VPIP watch')")
            click('[aria-label="Import hands"]')
            js(expression("""const e=document.querySelector('.modalbody');if(!e||!e.textContent.includes('Imported: 3'))return false;
                const b=document.querySelector('.overlay [aria-label="Close"]');if(!b)return false;b.click();return true;"""))
            card_check("alpha231-rush-spark","rush",2,"[...e.querySelectorAll('.leak-card')].some(c=>c.textContent.includes('UTG 3bet goal')&&c.querySelector('.value').textContent==='50.0%'&&!!c.querySelector('.leak-spark line'))")
            resize(1024,680)
            card_check("alpha231-compact-window","rush",2,"e.querySelectorAll('.leak-card').length===2")
            js(expression("""const b=[...document.querySelectorAll('.leak-card')].find(c=>c.textContent.includes('UTG 3bet goal'));if(!b)return false;b.click();return true;"""))
            shot("alpha231-detail",capture(".leak-workspace","e.querySelector('.leak-detail h2')?.textContent.includes('UTG 3bet goal')&&e.querySelector('.leak-metrics')?.textContent.includes('1/2')&&e.querySelector('.leak-chart-baseline')?.textContent.includes('1/1')&&!!e.querySelector('.leak-plot')"))
            js(expression("""const e=document.querySelector('.leak-graph');if(!e)return false;e.scrollIntoView({block:'center'});return true;"""))
            shot("alpha231-detail-chart",capture(".leak-plot","e.querySelectorAll('circle').length>=3"))
            js(nav("Settings"))
            change("Language","ru","HTMLSelectElement","change")
            resize(1342,704)
            js(nav("Overview"))
            card_check("alpha231-rush-ru","rush",2,"document.documentElement.lang==='ru'&&[...e.querySelectorAll('.value')].some(c=>c.textContent==='50,0%')")
            results_shot("alpha231-results-ru","ru")
        if os.environ.get("MBR_LAYOUT_ALPHA24"):
            steps.clear()
            resize(1342,704)
            def capture(selector, condition="true"):
                return expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||!({condition}))return false;return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,text:e.textContent.slice(0,2000)}};")
            def click(selector):
                js(expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||e.disabled)return false;e.click();return true;"))
            js(nav("Overview"))
            shot("alpha24-rush-dashboard",capture(".stats","e.querySelectorAll('.stat-summary-row strong').length>0&&!e.querySelector('.stat-summary-row small')&&!!e.querySelector('[data-stat-tooltip]')&&[...document.querySelectorAll('.metrics .metric .value')][1]?.textContent!=='—'&&[...document.querySelectorAll('.metrics .metric .value')][2]?.textContent==='—'"))
            js(nav("Player Profile"))
            shot("alpha24-profile",capture(".pro-profile","e.querySelectorAll('.pro-value strong').length>0&&!e.querySelector('.pro-value small')&&!!e.querySelector('[data-stat-tooltip]')&&e.querySelector('.pp-summary button b')?.textContent!=='—'"))
            click('[data-popup-open="opening"]')
            shot("alpha24-popup",capture(".tactical-popup","e.querySelectorAll('.popup-table td button strong').length>0&&!e.querySelector('.popup-table td button small')&&!!e.querySelector('.popup-table [data-stat-tooltip]')"))
            js(expression("const b=[...document.querySelectorAll('.tactical-popup button')].find(x=>x.textContent==='Close');if(!b)return false;b.click();return true;"))
            js(nav("Positions"))
            shot("alpha24-positions",capture(".position-grid","!!e.querySelector('tbody td[data-stat-tooltip]')"))
            js(nav("Graphs"))
            shot("alpha24-chart",capture(".chart","e.querySelectorAll('.gridline span').length>1&&new Set([...e.querySelectorAll('.gridline span')].map(x=>x.textContent)).size===e.querySelectorAll('.gridline span').length"))
            js(expression("const b=[...document.querySelectorAll('.graph-workbench button')].find(x=>x.textContent==='USD');if(!b)return false;b.click();return true;"))
            shot("alpha24-cent-chart",capture(".chart","e.querySelector('.legend')?.textContent.includes('+0.01 USD')&&e.querySelectorAll('.gridline span').length>1&&new Set([...e.querySelectorAll('.gridline span')].map(x=>x.textContent)).size===e.querySelectorAll('.gridline span').length"))
            js(nav("Replayer"))
            for code in select_hand("BR1"):
                js(code)
            js(expression("const b=[...document.querySelectorAll('.hr-streets button')].find(x=>x.textContent==='Preflop');if(!b)return false;b.click();return true;"))
            shot("alpha24-deal",capture(".hr-arena","e.querySelectorAll('.hr-seat.is-hero .hr-hole .card').length===2&&e.querySelectorAll('.card-back').length===8"))
            js(seek("Folds"))
            shot("alpha24-fold",capture(".hr-arena","e.querySelectorAll('.card-back').length===6&&!!e.querySelector('.hr-seat.is-folded')&&!e.querySelector('.hr-seat.is-folded .card-back')"))
            js(expression("const b=[...document.querySelectorAll('.hr-event')].filter(x=>x.innerText.includes('Shows')).at(-1);if(!b)return false;b.click();return true;"))
            shot("alpha24-reveal",capture(".hr-arena","e.querySelectorAll('.hr-hole .card:not(.card-back)').length===4&&e.querySelectorAll('.card-back').length===0&&e.querySelectorAll('.hr-all-in').length===2"))
            js(expression("const b=[...document.querySelectorAll('.hr-streets button')].find(x=>x.textContent==='Preflop');if(!b)return false;b.click();return true;"))
            shot("alpha24-rewind",capture(".hr-arena","e.querySelectorAll('.card-back').length===8"))
            js(stage("Final"))
            js(nav("Overview"))
            shot("alpha24-final-dashboard",capture(".stats","!e.querySelector('.stat-summary-row small')&&document.querySelector('.metrics .metric small')?.textContent.includes('Final')"))
            js(nav("Settings"))
            js(expression("""const e=document.querySelector('[aria-label="Language"]');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,'ru');e.dispatchEvent(new Event('change',{bubbles:true}));return true;"""))
            js(nav("Overview"))
            shot("alpha24-final-ru",capture(".stats","document.documentElement.lang==='ru'&&!e.querySelector('.stat-summary-row small')"))
        if os.environ.get("MBR_LAYOUT_ALPHA242"):
            steps.clear()
            resize(1342,704)
            def capture(selector, condition="true"):
                return expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||!({condition}))return false;return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,text:e.textContent.slice(0,2000)}};")
            def click(selector):
                js(expression(f"const e=document.querySelector({json.dumps(selector)});if(!e||e.disabled)return false;e.click();return true;"))
            def button(selector,label):
                js(expression(f"const b=[...document.querySelectorAll({json.dumps(selector)})].find(x=>x.textContent.trim()==={json.dumps(label)});if(!b||b.disabled)return false;b.click();return true;"))
            def change(selector,value):
                js(expression(f"const e=document.querySelector({json.dumps(selector)});if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('change',{{bubbles:true}}));return true;"))
            def rates(name,expected):
                check=f"JSON.stringify([...e.querySelectorAll('.session-winrates dd')].map(x=>x.textContent))==={json.dumps(json.dumps(expected,separators=(',',':'),ensure_ascii=False))}"
                shot(name,capture(".session-detail",check))
            def matrix(name,stat,position,zero,mid,high,absent="72o",condition="true"):
                keys=json.dumps([zero,mid,high,absent])
                shot(name,expression(f"""const box=document.querySelector('.profile-detail-pane .profile-matrix-box');
                    const e=box?.querySelector('.stat-matrix[data-matrix-kind="frequency"]');
                    if(!e||box.dataset.profileStat!=={json.dumps(stat)}||box.dataset.profilePosition!=={json.dumps(position)}||e.querySelectorAll('button').length!==169||!({condition}))return false; const cells={keys}.map(k=>[...e.querySelectorAll('button')].find(x=>x.textContent===k));
                    if(cells.some(x=>!x))return false;
                    const values=cells.map(x=>x.dataset.frequency??null), colors=cells.map(x=>getComputedStyle(x).backgroundColor);
                    if(JSON.stringify(values)!=='["0","50","100",null]'||new Set(colors).size!==4||!cells[3].classList.contains('unobserved')||!cells[0].classList.contains('observed')||
                        !cells[1].dataset.statTooltip?.includes('1/2')||!cells[1].dataset.leakStat)return false;
                    return {{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,colors,values,tooltip:cells[1].dataset.statTooltip,count:e.querySelectorAll('button').length}};"""))
            js(nav("Sessions"))
            rates("a242-session-99-rush",["+130.00","+130.00","0.00","+130.00"])
            click('[data-session-id="77"]')
            rates("a242-session-77-rush",["+190.00","+166.66","+78.89","+111.11"])
            js(stage("Final"))
            rates("a242-session-77-final",["+420.00","+314.95","+355.00","+65.00"])
            click('[data-session-id="99"]')
            rates("a242-session-empty-final",["—","—","—","—"])
            js(stage("Rush"))
            js(nav("Player Profile"))
            click('[data-profile-cell="RFI"][data-profile-cell-position="UTG"]')
            matrix("a242-rfi-utg","RFI","UTG","KK","AKs","AA")
            js(expression("""const b=[...document.querySelectorAll('.profile-pinned-matrix .stat-matrix button')].find(x=>x.textContent==='AKs');if(!b)return false;b.focus();return true;"""))
            shot("a242-rfi-tooltip",capture("#global-stat-tooltip","e.textContent.includes('50.0%')&&e.textContent.includes('1/2')"))
            js(expression("""const b=[...document.querySelectorAll('.profile-pinned-matrix .stat-matrix button')].find(x=>x.textContent==='AKs');if(!b)return false;b.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,clientX:300,clientY:280}));return true;"""))
            click('.leak-menu [role="menuitem"]')
            shot("a242-rfi-leak-context",capture(".leak-dialog","!!e.querySelector('[data-leak-preview]')&&e.querySelector('[data-leak-preview]').textContent.includes('1/2')"))
            button('.leak-dialog button','Cancel')
            click('.profile-pinned-matrix [data-holding="AKs"]')
            button('.profile-hand-pane .profile-outcomes button','Opportunities')
            shot("a242-rfi-matrix-history",capture(".profile-hand-pane .profile-hand-list","e.dataset.profileHolding==='AKs'&&e.dataset.profileOutcome==='opportunities'&&e.querySelectorAll('.profile-hand').length===2&&!!e.querySelector('[aria-label=\"Replay BR102\"]')&&!!e.querySelector('[aria-label=\"Replay BR103\"]')"))
            button('.profile-detail-head button','Close detail')
            click('[data-profile-cell="VPIP"][data-profile-cell-position="total"]')
            change('.profile-context select[aria-label="Detail filter"]','position')
            change('.profile-context select[aria-label="Hero position"]','UTG')
            matrix("a242-vpip-local-utg","VPIP","total","KK","AKs","AA",condition="!!document.querySelector('.profile-context .profile-filter-chip')&&document.querySelector('.profile-context [aria-label=\"Hero position\"]')?.value==='UTG'")
            button('.profile-detail-head button','Close detail')
            change('.workspace-filters select[aria-label="Position"]','BTN')
            click('.filter-actions button[type="submit"]')
            js(expression("""return document.querySelector('.profile-summary .profile-summary-value b')?.textContent==='5';"""))
            click('[data-profile-cell="3bet"][data-profile-cell-position="total"]')
            matrix("a242-threebet-global-btn","3bet","total","QQ","AQo","AA")
            button('.profile-detail-head button','Close detail')
            click('[data-profile-cell="Fold vs open"][data-profile-cell-position="total"]')
            matrix("a242-fold-vs-open","Fold vs open","total","AA","AQo","QQ")
            button('.profile-detail-head button','Close detail')
            click('.profile-summary .profile-summary-value:first-child')
            shot("a242-results-distribution",capture('.profile-pinned-matrix .stat-matrix[data-matrix-kind="distribution"]',"e.querySelectorAll('button.observed').length===3&&!e.querySelector('[data-frequency]')&&!e.querySelector('[data-leak-stat]')&&new Set([...e.querySelectorAll('button.observed')].map(x=>getComputedStyle(x).backgroundColor)).size===1"))
            button('.profile-detail-head button','Close detail')
            click('.filter-actions button[type="button"]')
            js(nav("Settings"))
            change('select[aria-label="Language"]','ru')
            js(nav("Sessions"))
            js(stage("Final"))
            click('[data-session-id="77"]')
            rates("a242-session-final-ru",["+420,00","+314,95","+355,00","+65,00"])
        timer = QTimer(window)
        timer.setInterval(100)
        phase, busy, began = 0, False, monotonic()

        def end(error=None):
            timer.stop()
            if error: window.grab().save(str(self.output/"error.png"))
            (self.output/"layout.json").write_text(json.dumps({"baseline":self.baseline,"error":error,"screens":results,"device_pixel_ratio":window.devicePixelRatioF(),"responses":self.timings,"serialization":self.sizes},indent=2),encoding="utf-8")
            app.exit(1 if error else 0)

        def advance(value):
            nonlocal phase, busy, began
            busy = False
            name, _, _, capture = steps[phase]
            if capture and isinstance(value, str):
                value = json.loads(value)
            if not value:
                if monotonic()-began>12:
                    end(f"Timeout step {phase}: {steps[phase][0] or steps[phase][1]}")
                return
            if capture:
                value["name"] = name
                if not self.baseline:
                    if value["documentWidth"]>value["width"]+1:
                        end(f"Horizontal overflow {name}: {value}")
                        return
                    if "popupWidth" in value and (value["popupScrollWidth"]>value["popupWidth"]+1 or value["editorScrollWidth"]>value["editorWidth"]+1 or value["right"]>value["width"]+1 or value["matrix"]!=169 or value["groups"]<1):
                        end(f"Filter layout failed {name}: {value}")
                        return
                    if name.endswith("-overview") and name!="ru-overview" and value["cards"]!=(7 if not self.baseline else 6):
                        end(f"Missing expected metrics {name}")
                        return
                    if "controls" in value:
                        if value["controls"]["bottom"]>value["height"]+1 or value["controls"]["top"]<0 or value["controls"]["right"]>value["width"]+1:
                            end(f"Playback clipped {name}: {value}")
                            return
                        piles=value["visiblePiles"]
                        if sum(n for kind,n in piles if kind in {"ante","bet","bank"})!=int(value["potValue"]):
                            end(f"Double-counted or missing chips {name}: {value}")
                            return
                        if name.endswith("-layer-bank") and sorted(n for kind,n in piles if kind=="bank")!=[90,120,150]:
                            end(f"Expected three recorded pot layers {name}: {value}")
                            return
                        if name.endswith("-sidepots") and (["collect",180] not in piles or "150 chips / 90 chips / 120 chips" not in value["metrics"]):
                            end(f"Side-pot state missing {name}: {value}")
                            return
                        if name.endswith("-return") and ["return",40] not in piles:
                            end(f"Return missing {name}: {value}")
                            return
                results.append(value)
                # DOM changes are synchronous, WebEngine compositing is not.
                busy=True
                def paint():
                    if not window.grab().save(str(self.output/(name+".png"))):
                        end(f"Screenshot failed {name}")
                        return
                    next_step()
                QTimer.singleShot(380,paint)
                return
            next_step()

        def next_step():
            nonlocal phase, busy, began
            busy=False
            phase+=1
            began=monotonic()
            if phase==len(steps):
                end()

        def tick():
            nonlocal busy
            if busy or phase>=len(steps):
                return
            _, code, size, capture=steps[phase]
            if size:
                window.resize(*size)
                advance(True)
                return
            busy=True
            if capture:
                QTimer.singleShot(170,lambda:page.runJavaScript("JSON.stringify("+code+")",advance))
            else:
                page.runJavaScript(code,advance)

        timer.timeout.connect(tick)
        timer.start()

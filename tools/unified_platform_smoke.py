"""Run native Qt against an isolated synthetic archive. No live or user data."""
import argparse
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.test_decision_state import archive
from tools.range_lab_smoke import BB, BOARD, HAND
import strategy_lab as sl


def fixtures(path):
    import desktop
    import store
    db = store.db_path().parent/'strategy-library.sqlite3'

    def save(action, **p):
        return sl.command(db, dict(action=action, **p))['created']

    folder = save('folder_create', name='Rush')
    opens = save('folder_create', parent=folder, name='Открытия · 20–40 BB')
    doc = sl.blank()
    doc['context'] = dict(stage='Rush', hero='BTN', stack='25 BB', players='5',
                          opponents='SB 25 BB, BB 25 BB, UTG 25 BB, CO 25 BB',
                          previous='UTG Fold  ·  CO Fold')
    doc['actions'][1]['name'] = 'Limp'
    doc['actions'][3]['name'] = 'Raise 2.5 BB'
    weights = sl.parse_action('22+,A2s+,A2o+,K2s+,K7o+,Q5s+,Q8o+,J7s+,J9o+,T7s+,T9o,97s+,87s,76s,65s,54s')
    mix = sl.parse_action('A2s-A5s,K2s-K6s,Q5s-Q8s,J7s-J9s,T7s-T9s,97s+,87s,76s,65s,54s,K7o-K9o,Q8o-Q9o,J9o,T9o,22-55')
    for key in sl.KEYS:
        doc['combos'][key] = ({'raise':60000000,'fold':25000000,'allin':15000000} if key in mix else
                              {'raise':sl.UNIT} if key in weights else {'fold':sl.UNIT})
    steps = ['K2s','K3s','K4s','K5s','K6s']
    for i, hand in enumerate(steps):
        for key in sl.model()[hand]:
            doc['combos'][key] = {a:n*25000000 for a,n in [('raise',i),('fold',4-i)] if n}
    for key in sl.model()['Q7s']:
        doc['combos'][key] = {'raise':30000000,'call':50000000,'fold':20000000}
    for key in sl.model()['32s']:
        doc['combos'].pop(key, None)
    doc['combos']['KhAh'] = {'raise':55123456,'allin':44876544}
    rid = save('range_save', folder=opens, name='BTN · Open 25 BB', text=json.dumps(doc))
    second = sl.blank()
    second['combos']={k:{'call':sl.UNIT} for k in sl.model()['AKs']}
    save('range_save', folder=opens, name='Мастевые исключения', text=json.dumps(second))
    rng = random.Random(574)
    raw = []
    for h, keys in sl.model().items():
        if h in ('72o','83o','92o','43o','32s'):
            continue
        for j in range(4 if h in steps else 34 if h in ('AA','AKs','A5s','KQo','JTs','KJo','87s') else rng.randint(1,8)):
            k = rng.choice(keys)
            p = 0.6 if k in mix else .95 if k in weights else .04
            hit = j < steps.index(h) if h in steps else rng.random() < p
            play = "UTG: folds\nCO: folds\n" + (
                "Hero: raises 20 to 40\nSB: folds\nBB: folds\nUncalled bet (20) returned to Hero" if hit else
                "Hero: folds\nSB: folds")
            row = archive(dict.fromkeys(['Hero','SB','BB','UTG','CO'],500),play,50 if hit else 30,
                          winner="Hero" if hit else "BB",size=5,hero=f"[{k[:2]} {k[2:]}]")
            raw.append(row)
    deck = sorted(sl.KEYS)
    for i in range(480):
        k = rng.choice(deck)
        play = "UTG: folds\nCO: folds\nBTN: raises 20 to 40\nSB: folds\n"
        hit = rng.random() < (.33 if k in weights else .04)
        play += ("Hero: raises 80 to 120\nBTN: folds\nUncalled bet (80) returned to Hero" if hit else
                 "Hero: folds\nUncalled bet (20) returned to BTN")
        raw.append(archive(dict.fromkeys(['BTN','SB','Hero','UTG','CO'],500),play,90 if hit else 50,
                           winner="Hero" if hit else "BTN",size=5,hero=f"[{k[:2]} {k[2:]}]"))
    rng.shuffle(raw)
    for i, row in enumerate(raw):
        date = datetime(2026,12,24)+timedelta(seconds=i*45)
        raw[i] = row.replace('#BR9:',f'#BR{6000+i}:').replace('2026/01/01 00:00:00',date.strftime('%Y/%m/%d %H:%M:%S'))
    raw.append(HAND)
    path.write_text('\n'.join(raw), encoding='utf8')
    counts,errors = desktop.run('import',[path])
    assert not errors and counts['rush']==len(raw), (counts,errors[:2])
    from tests.test_financial import summary
    summaries = []
    for i in range(60):
        entry = path.with_name(f"summary-{i}.txt")
        nominal,cost,payout = [('1','$0.5+$0.08+$0.42','$4.50'),('2.50','$1.25+$0.25+$1','$12'),
                               ('5','$2+$0.25+$2.75','$19')][i%3]
        entry.write_text(summary(300+i, nominal=nominal, cost=cost, payout=payout if i%4==0 else '$0'),encoding='utf8')
        summaries.append(entry)
    assert not desktop.run('import',summaries)[1]
    return rid


class Gate:
    language='ru'

    def __init__(self, rid, out, width=1366, height=768):
        self.size = width, height
        self.rid, self.out = rid, out

    def response(self, *args):
        pass

    def serialize(self, *args):
        pass

    def start(self,app,window,page,*args):
        from PySide6.QtCore import QEventLoop,QTimer,Qt
        from PySide6.QtTest import QTest
        window.resize(*self.size)

        def js(code):
            loop=QEventLoop()
            values=[]
            def finish(value):
                values.append(value)
                loop.quit()
            page.runJavaScript("JSON.stringify(("+code+"))",finish)
            if not values:
                QTimer.singleShot(5000,loop.quit)
                loop.exec()
            return json.loads(values[0]) if values and values[0] else None

        def q(selector):
            return "document.querySelector("+json.dumps(selector)+")"

        def wait(expr, timeout=9):
            until=time.monotonic()+timeout
            while time.monotonic()<until:
                if js("!!("+expr+")"):
                    return
                QTest.qWait(50)
            raise AssertionError(expr)

        def click(s):
            el=q(s)
            wait(el+"&&!"+el+".disabled")
            js(el+".click()")
            QTest.qWait(120)

        def write(s,value,tag="HTMLInputElement",event="input"):
            wait(q(s))
            js("(()=>{let e="+q(s)+";Object.getOwnPropertyDescriptor("+tag+".prototype,'value').set.call(e,"+
               json.dumps(value)+");e.dispatchEvent(new Event('"+event+"',{bubbles:true}))})()")
            QTest.qWait(120)

        def snap(name):
            QTest.qWait(320)
            if self.out:
                self.out.mkdir(parents=True,exist_ok=True)
                pix=window.grab()
                assert (pix.width(), pix.height()) == self.size
                assert pix.save(str(self.out/(name+'.png')))
            print('CHECK',name,flush=True)

        def geometry(selector):
            el=q(selector)
            assert js("(()=>{const e="+el+",r=e.getBoundingClientRect();return e.scrollWidth<=e.clientWidth+2&&r.left>=0&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1&&r.width>0})()"),selector

        def segments(selector, expected):
            widths=js("""(()=>{const el="""+q(selector)+""".querySelector('.mx-fill');
             return el?[...el.children].map(c=>c.getBoundingClientRect().width/el.getBoundingClientRect().width):[]})()""")
            assert len(widths)==len(expected) and all(abs(x-y)<.002 for x,y in zip(widths,expected)), (selector,widths)

        def check():
            try:
                wait(q('[data-workspace="Strategy Lab"]'))
                QTest.qWait(650)
                if hasattr(self, "exercise"):
                    self.exercise(js, q, wait, click, write, snap, geometry)
                    app.exit(0)
                    return
                wait(q('.overview-links [data-metric="roi"]'))
                snap('01-overview')
                assert not js(q('.wb-navigation [data-workspace^="Decision"]'))
                click('.wb-extra')
                wait(q('#wb-extra:popover-open'))
                snap('12-navigation')
                click('.wb-extra')
                click('.finance-toggle')
                wait(q('.financial-results tfoot'))
                snap('13-finances')
                click('.finance-toggle')
                assert js(q('.wb-navigation')+'.scrollHeight<='+q('.wb-navigation')+'.clientHeight+1')
                click('[data-workspace="Player Profile"]')
                cell='[data-profile-cell="RFI"][data-profile-cell-position="BTN"]'
                click(cell)
                wait(q('.profile-pinned-matrix .uc-open'))
                wait(q('.profile-hand-pane .profile-replay-start'))
                colors=set()
                for n in (0,25,50,75,100):
                    sel=f'.profile-pinned-matrix [data-frequency="{n}"]'
                    segments(sel,[n/100] if n else [])
                    if n:
                        colors.add(js('getComputedStyle('+q(sel+' .mx-fill span')+').backgroundColor'))
                assert len(colors)==1
                wait(q('.profile-pinned-matrix .unobserved'))
                snap('02-statistics')
                click('.profile-pinned-matrix .uc-open')
                write('.uc-strategy',self.rid,'HTMLSelectElement','change')
                click('[data-map="raise"]')
                click('[data-map="allin"]')
                click('.uc-confirm')
                click('.uc-bind')
                wait(q('.uc-direct'))
                click('.uc-grid [data-class="AKs"]')
                geometry('.uc-content')
                segments('[data-view="actual"] [data-class="K3s"]',[.25])
                segments('[data-view="target"] [data-class="Q7s"]',[.30])
                geometry('.uc-pair h3')
                snap('03-comparison')
                click('.uc-diff')
                wait(q('[data-view="delta"]'))
                snap('14-differences')
                click('.uc-train-one')
                wait(q('.ut-start')+'?.disabled===false')
                assert js(q('.ut-grid [data-lit=true]')+".textContent==='AKs'")
                click('dialog:last-of-type .ut-back')
                click('.uc-train')
                wait(q('.ut-start')+'?.disabled===false')
                click('dialog:last-of-type .ut-back')
                click('.ut-back')
                click('.profile-pinned-matrix .uc-direct')
                wait(q('.ut-start')+'?.disabled===false')
                click('.ut-back')
                click('.profile-outcomes button:nth-of-type(2)')
                wait(q('.profile-hand-pane .profile-replay-start'))
                wait(q('.profile-hand-pane .profile-action-street'))
                click('.profile-hand-pane .profile-visibility')
                assert not js(q('.profile-hand-pane .profile-action-street'))
                click('.profile-hand-pane .profile-visibility')
                wait(q('.profile-hand-pane .profile-action-street'))
                click('.profile-outcomes button:first-of-type')
                click('.profile-pinned-matrix [data-holding="AKo"]')
                wait(q('.profile-hand-pane [data-profile-holding="AKo"] .profile-replay-start'))
                click('.profile-hand-pane .profile-replay-start')
                wait(q('.hr-hide'))
                wait(q('.hr-events [data-event-kind="raises"]'))
                wait(q('.hr-decision-center'))
                click('.hr-hide')
                wait(q('.hr-report'))
                assert js(q('.hr-report')+".textContent.includes('До решения')")
                wait(q('.ix-list-item[aria-current="true"]'))
                for row in (1, 0):
                    selector=f'.ix-list-item[data-hand-index="{row}"]'
                    click(selector)
                    wait(q(selector+'[aria-current="true"]')+'&&'+q('.hr-report'))
                    assert not js(q('.ix-list-primary strong')+"||"+q('.ix-list-secondary .cards'))
                wait(q('.hr-decision-center'))
                assert js(q('.hr-decision-center')+'.getBoundingClientRect().top>='+q('.hr-arena')+'.getBoundingClientRect().bottom')
                assert not js(q('.hr-events [data-event-kind="raises"]')+"||"+q('.ix-list-secondary .cards'))
                snap('10-decision')
                before=js(q('.hr-controls input')+'.value')
                click('.hr-lab')
                wait(q('.rl-snapshot-button'))
                assert not js(q('.rl-boardgroup .rl-card'))
                click('.rl-back')
                assert js(q('.hr-controls input')+'.value')==before
                click('.hr-reveal')
                wait(q('.hr-events [data-event-kind="raises"]'))
                click('.hr-streets button:nth-child(2)')
                flop=js(q('.hr-controls input')+'.value')
                click('.hr-lab')
                wait(q('.rl-snapshot-button'))
                assert js("document.querySelectorAll('.rl-boardgroup .rl-card').length===3")
                click('.rl-back')
                assert js(q('.hr-controls input')+'.value')==flop
                click('.floating-replay-title button:last-child')
                wait(q('.profile-hand-pane [data-profile-holding="AKo"]'))
                write('.study-topics','opening','HTMLSelectElement','change')
                click('.popup-table [aria-label^="RFI · BTN"]')
                wait(q('.popup-inspect .uc-direct'))
                snap('11-opening-report')
                click('.popup-inspect-actions .primary')
                wait(q('.popup-history .replay-shortcut'))
                cells="document.querySelectorAll('.popup-history tbody tr:first-child .table-cards').length"
                assert js(cells)==2
                click('.popup-history .history-reveal')
                assert js(cells)==1
                click('.popup-history .history-reveal')
                assert js(cells)==2
                click('.popup-history .history-reveal')
                assert js(cells)==1
                click('.popup-history .replay-shortcut')
                wait(q('.hr-report'))
                assert not js(q('.hr-events [data-event-kind="raises"]'))
                click('.floating-replay-title button:last-child')
                wait(q('.popup-history .replay-shortcut'))
                assert js(cells)==1
                click('.popup-nav button:last-of-type')
                wait(q('.popup-matrix .stat-matrix'))
                geometry('.popup-matrix .stat-matrix')
                snap('16-stat-matrix')
                for hand, label in [('32s','∅'), ('K2s','0'), ('K3s','25')]:
                    js(q(f'.popup-matrix [data-holding="{hand}"]')+'.focus()')
                    wait(q('.popup-matrix-info .ix-frequency')+'.innerText.includes('+json.dumps(hand)+')')
                    assert js(q('.popup-matrix-info .ix-frequency b:last-child')+'.innerText').startswith(label)

                click('.popup-matrix .uc-direct')
                wait(q('.ut-start')+'?.disabled===false')
                click('.ut-back')
                click('.popup-head-actions button:last-child')
                click('[data-workspace="Strategy Lab"]')
                click('[data-strategy="'+self.rid+'"]')
                wait(q('.sl-matrix [data-exception=true]'))
                segments('.sl-matrix [aria-label="Q7s"]',[.20,.50,.30])
                geometry('.sl-matrix')
                snap('05-strategy-lab')
                window.setFocus()
                QTest.keyClick(window.focusProxy() or window, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
                wait("document.activeElement.matches('.sl-search')")
                write('.sl-search','Open 25')
                assert js("document.querySelectorAll('.sl-tree [data-strategy]').length") == 1
                write('.sl-search','')
                click('.sl-to-range')
                wait(q('.rl-matrix [aria-label="AKs"][aria-pressed=true]'))
                weight=js(q('.rl-matrix [aria-label="AKs"]')+".style.getPropertyValue('--weight')")
                assert abs(float(weight)-(3+.55123456)/4)<1e-8,weight
                for i in range(1,5):
                    segments(f'.rl-matrix [aria-label="K{i+2}s"]',[i/4])
                click('.rl-boardgroup .rl-cardstrip')
                for c in BOARD.split():
                    click(f'.rl-deck button[aria-label="{c}"]')
                click('.rl-picker .rl-controls button:last-of-type')
                click('.rl-playerbar .rl-player:nth-child(2) button')
                click('.rl-top button:last-child')
                write('.rl-input textarea',BB,'HTMLTextAreaElement')
                click('.rl-text-popup .rl-pop-head button')
                click('.rl-playerbar .rl-player:first-child button')
                wait(q('.rl-eq-row strong')+'&&!'+q('.rl-equity [role=status]'))
                wait(q('.rl-matrix [data-blocked=true]'))
                geometry('.rl-matrix')
                segments('.rl-matrix [aria-label="JJ"]',[.5,.5])
                snap('04-range-lab')
                click('.rl-back')
                click('.sl-train-folder')
                wait("document.querySelectorAll('.ut-weight').length===2")
                click('.ut-back')
                click('.sl-train')
                wait(q('.ut-start')+'?.disabled===false')
                write('.ut-name','BTN · Смешанные открытия')
                write('.ut-options input[type=number]','5')
                for hand in ('A5s','A4s','K5s','K4s','J9s','87s','76s','65s','54s'):
                    js("Array.from(document.querySelectorAll('.ut-grid button')).find(e=>e.textContent==='"+hand+"').click()")
                    QTest.qWait(35)
                click('.ut-fold')
                click('.ut-use-rng')
                click('.ut-save')
                wait(q('.ut-sets button'))
                geometry('.ut-options')
                snap('06-training-setup')
                click('.ut-start')
                wait(q('.ut-felt'))
                geometry('.ut-choices')
                snap('07-training-table')
                roll=js(q('.ut-rng')+'.textContent')
                combo=js(q('.ut-hole')+'.textContent')
                for i,action in enumerate(['call','raise','fold','raise','allin']):
                    click('[data-answer="'+action+'"]')
                    wait(q('.ut-reference'))
                    if i==0:
                        assert js(q('.ut-reference')+'.dataset.allowed')=='false'
                        geometry('.ut-reference h3')
                        geometry('.ut-next')
                        assert js(q('.ut-ruler .mx-fill')+'.children.length>=2')
                        snap('08-feedback')
                    click('.ut-next')
                wait(q('.ut-results'))
                wait(q('.ut-result-wrap')+'?.inert===false')
                snap('09-results')
                click('.ut-distance')
                wait(q('.ut-results table'))
                assert js(q('.ut-results .ut-analysis h3')+".textContent.includes('(5)')")
                click('.ut-retry')
                assert js(q('.ut-rng')+'.textContent')==roll and js(q('.ut-hole')+'.textContent')==combo
                click('.ut-back')
                wait(q('.ut-history button'))
                snap('15-history')
                click('.ut-history button')
                wait(q('.ut-results'))
                click('.ut-back')
                click('.ut-back')
                click('.sl-header-actions button:last-child')
                wait(q('.profile-hand-pane [data-profile-holding="AKo"]'))
                click('[data-workspace="Trainer"]')
                click('.ut-sets button')
                assert js(q('.ut-use-rng')+'.checked')
                for width,height in [(1024,768),(1920,1080),(1366,768)]:
                    window.resize(width,height)
                    QTest.qWait(260)
                    for selector in ('.ut-options','.ut-setup','.ut-select','.ut-start'):
                        geometry(selector)
                click('.ut-setup .ut-select .ut-row button')
                click('.ut-pick label:last-child input')
                click('.ut-options-hands button')
                click('.ut-use-rng')
                click('.ut-start')
                wait(q('.ut-bare'))
                assert not js(q('.ut-felt')+'||'+q('.ut-rng'))
                click('[data-answer="call"]')
                wait(q('.ut-reference[data-allowed=true]'))
                click('.ut-back')
                wait(q('.ut-results'))
                click('.ut-back')
                click('.ut-back')
                for name in ('Decision Review', 'Decision Analysis'):
                    click('.wb-extra')
                    wait(q('#wb-extra:popover-open'))
                    click(f'#wb-extra [data-workspace="{name}"]')
                    wait(q(f'.workspace-page[data-page="{name}"]'))
                    assert not js(q('#wb-extra:popover-open'))
                    click('[data-workspace="Overview"]')
                print('PASS unified platform',flush=True)
                app.exit(0)
            except Exception:
                traceback.print_exc()
                print(js('document.body.innerText.slice(-2500)'),flush=True)
                window.grab().save(str(Path(tempfile.gettempdir())/'unified-failure.png'))
                app.exit(1)
        QTimer.singleShot(500,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--screenshots',type=Path)
    parser.add_argument('--width',type=int,default=1366)
    parser.add_argument('--height',type=int,default=768)
    options=parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        os.environ['LOCALAPPDATA']=work
        import desktop
        key=fixtures(Path(work)/'fixture.txt')
        raise SystemExit(desktop.main(soak=Gate(key,options.screenshots,options.width,options.height)))

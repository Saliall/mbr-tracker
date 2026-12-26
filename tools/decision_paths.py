"""Native Qt path check on an isolated, generated archive. Run after npm run build."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


class Paths:
    def __init__(self, opts):
        self.opts = opts
        self.language = opts.language

    def response(self, *args):
        pass

    def serialize(self, *args):
        pass

    def start(self, app, window, page, *args):
        from PySide6.QtCore import QEventLoop, QTimer, QPoint, Qt
        from PySide6.QtTest import QTest

        window.resize(self.opts.width, self.opts.height)
        window.activateWindow()

        def run(js):
            pending = QEventLoop()
            values = []
            def finish(value):
                values.append(value)
                pending.quit()
            page.runJavaScript("JSON.stringify(("+js+"))", finish)
            if not values:
                QTimer.singleShot(5000, pending.quit)
                pending.exec()
            if not values:
                raise TimeoutError("WebEngine unresponsive")
            return json.loads(values[0]) if values[0] else None

        def wait(js):
            until = time.monotonic()+10
            while time.monotonic()<until:
                if value := run(js):
                    return value
                QTest.qWait(40)
            raise AssertionError(js)

        def get(selector):
            return "document.querySelector("+json.dumps(selector)+")"

        def click(selector):
            point = wait("""(()=>{const e=%s;if(!e||e.disabled)return false;
              e.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'});
              const r=e.getBoundingClientRect(), x=Math.round(r.x+r.width/2), y=Math.round(r.y+r.height/2);
              return e.contains(document.elementFromPoint(x,y))?[x,y]:false;})()""" % get(selector))
            QTest.mouseClick(window.focusProxy() or window,Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier,QPoint(*point))
            QTest.qWait(90)

        def capture(suffix):
            dest = self.opts.capture
            if dest:
                QTest.mouseMove(window.focusProxy() or window, QPoint(3,3))
                QTest.qWait(320)
                assert window.grab().save(str(dest.with_name(dest.stem+suffix+dest.suffix)))

        def catalog():
            def search(term):
                script = """(()=>{const e=document.querySelector('.catalog-find input');e.focus();
                Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,%s);
                e.dispatchEvent(new Event('input',{bubbles:true}));return true;})()"""
                assert run(script % json.dumps(term))
                QTest.qWait(120)

            click(".find-stat")
            wait("document.activeElement.matches('.catalog-find input')")
            wait(get('[data-stat-link="RFI"]')+"?.isConnected")
            assert run("document.documentElement.scrollWidth<=innerWidth")
            count = run("document.querySelectorAll('button.stat-name-link:not([data-report])').length")
            assert count == 46, count  # 11 more counters are recorded by final_facts only.
            assert run(get(".study-topics")+".options.length") == 15
            print("Rush rows", count, flush=True)
            capture("-catalog")
            search("RFI")
            click('[data-topic="opening"]')
            wait(get('.tactical-popup .popup-content table')+"?.textContent.includes('80')")
            capture("-table")
            click(".popup-inspect-actions button:last-child")
            wait(get(".popup-matrix .observed")+"?.isConnected")
            assert run("document.querySelectorAll('.popup-matrix [data-holding]').length") == 169
            click('.popup-matrix [data-holding="AA"]')
            wait(get('.popup-history')+"?.isConnected")
            choose('.popup-tools label:nth-child(3) select','SB')
            wait(get('.popup-nav button:first-child')+"?.ariaPressed==='true'")
            assert not run("!!document.querySelector('.popup-history')")
            click('.popup-head-actions button:last-child')
            wait("document.activeElement.matches('[data-topic=opening]')")
            assert run(get(".catalog-find input")+".value==='RFI'")
            for spelling in ("цбет флоп","c-бет флоп"):
                search(spelling)
                wait(get('[data-profile-cell="Flop cbet"][data-profile-cell-position="BTN"]')+"?.isConnected")
                assert run(get('[data-profile-cell="Flop cbet"][data-profile-cell-position="BTN"]')+".textContent==='∅'")
            search("цбет тёрна")
            click('[data-topic="cbet"]')
            wait(get('.tactical-popup .cbet-controls select')+"?.value==='2'")
            wait(get('.popup-nav span')+"?.textContent.toLowerCase().includes("+json.dumps("тёрн" if self.opts.language=="ru" else "turn")+")")
            click('.popup-head-actions button:last-child')
            search("сайзинг c-бет ривера")
            click('[data-report="hero"]')
            wait(get('.profile-detail-pane .cbet-controls select')+"?.value==='3'")
            click('.profile-detail-pane .catalog-back')
            search("реплеер")
            click('[data-report="Hands"]')
            wait(get('.tracker-hands .archive-history .history-grid tbody tr')+"?.isConnected")
            click(".workspace-page>.catalog-back")
            wait(get(".catalog-find input")+".value==='реплеер'")
            search("3-бет")
            wait(get('[data-stat-link="3bet"]')+"?.dataset.exact==='true'")
            QTest.keyClick(window.focusProxy() or window,Qt.Key.Key_Return)
            wait(get('[data-profile-stat="3bet"]')+"?.isConnected")
            search("F3B")
            click('[data-stat-link="Fold vs 3bet"]')
            wait(get('[data-profile-stat="Fold vs 3bet"]')+"?.isConnected")
            search("unknown-987")
            wait(get(".profile-search-empty")+"?.isConnected")
            click(".profile-search-empty button")
            search("RFI")
            click('[data-profile-cell="RFI"][data-profile-cell-position="BTN"]')
            wait(get('.profile-detail-pane [data-profile-position="BTN"] .observed')+"?.isConnected")
            assert run("document.querySelectorAll('.profile-detail-pane [data-holding]').length") == 169
            click('.profile-outcomes button:nth-of-type(2)')
            wait(get('.profile-detail-pane .profile-hand-list header')+"?.innerText.includes('80')")
            capture("-matrix")
            click('.profile-detail-pane [data-holding="AA"]')
            wait(get('.profile-detail-pane [data-profile-holding="AA"] .profile-hand-id')+"?.isConnected")
            click(".profile-detail-pane .profile-replay-start")
            wait(get(".floating-replayer")+"?.isConnected")
            click(".floating-replay-title button:last-child")
            wait(get('.profile-detail-pane [data-profile-holding="AA"]')+"?.isConnected")
            search("сайзинг")
            click('[data-report="hero"]')
            wait(get('[data-cbet-mode="hero"] [data-cbet-band="total"]')+"?.isConnected")
            capture("-sizing")
            click('.profile-detail-pane .catalog-back')
            search("ROI")
            click('[data-report="finance"]')
            wait(get(".financial-results table")+"?.isConnected")
            click(".workspace-page>.catalog-back")
            wait(get(".catalog-find input")+".value==='ROI'")
            search("позиции стеки")
            click('[data-report="cross"]')
            wait(get('.positions-stacks .workspace-stages button:last-child')+"?.ariaPressed==='true'")
            wait(get('.stack-scroll table')+"?.isConnected")
            click(".workspace-page>.catalog-back")
            search("RFI")
            click('[data-stat-link="RFI"]')
            choose('.pp-profile .analysis-toolbar select','5')
            wait(get('[data-profile-stat="RFI"] .observed')+"?.isConnected")
            choose('.filter-position select','BTN')
            click('.filter-actions button[type=submit]')
            wait(get('[data-profile-cell="RFI"][data-profile-cell-position="total"]')+"?.textContent.includes('80')")
            assert run(get(".catalog-find input")+".value==='RFI'")
            assert run(get(".pp-profile .analysis-toolbar select")+".value==='5'")
            wait(get('[data-profile-stat="RFI"] .observed')+"?.isConnected")
            click('.filter-actions button[type=button]')
            wait(get('[data-profile-cell="RFI"][data-profile-cell-position="total"]')+"?.textContent.includes('50')")
            click('[data-workspace="Overview"]')
            click('[data-open-stat="RFI"]')
            wait(get('[data-profile-stat="RFI"] .observed')+"?.isConnected")
            click('[data-workspace="Overview"]')
            QTest.keyClick(window.focusProxy() or window,Qt.Key.Key_K,Qt.KeyboardModifier.ControlModifier)
            wait("document.activeElement.matches('.catalog-find input')")
            search("PFR legal")
            click('[data-final-stat="PFR legal"]')
            wait(get('[data-profile-stat="PFR legal"]')+"?.isConnected")
            search("")
            assert run("document.querySelectorAll('button.stat-name-link:not([data-report])').length") == 57
            assert run(get(".study-topics")+".options.length") == 15
            click(".profile-detail-head button")
            search("call shove")
            wait(get('[data-profile-cell="Call direct push"][data-profile-cell-position="total"]')+"?.textContent.includes('100')")
            assert run(get(".catalog-find input")+".value==='call shove'")
            capture("-push")
            click('.wb-heading-context .workspace-stages button:first-child')
            click('[data-workspace="Overview"]')

        def choose(selector,value):
            run("""(()=>{const e=%s;e.value=%s;e.dispatchEvent(new Event('change',{bubbles:true}));return true;})()"""
                % (get(selector),json.dumps(value)))

        def topics():
            click('.find-stat')
            wait(get('.study-topics')+"?.options.length===15")
            for stage in ("rush","final"):
                if stage == "final":
                    click('.wb-heading-context .workspace-stages button:last-child')
                    wait(get('.study-topics')+"?.options.length===15")
                ids=run("[...document.querySelector('.study-topics').options].map(o=>o.value).filter(Boolean)")
                assert len(set(ids))==14
                for n,topic in enumerate(ids):
                    choose('.popup-tools select' if n else '.study-topics',topic)
                    wait(get('.tactical-popup')+"?.dataset.popupFamily==="+json.dumps(topic))
                    wait("!document.querySelector('.tactical-popup [role=status]')")
                    QTest.qWait(120)
                    result=run("""(()=>{const p=document.querySelector('.tactical-popup');
                      const r=p.getBoundingClientRect();
                      return [p.querySelector('.popup-content').innerText.length,Math.round(r.width),
                        p.querySelector('.popup-scroll').clientHeight,p.querySelector('[role=alert]')?.innerText,
                        Math.max(0,document.documentElement.scrollWidth-innerWidth),
                        [...p.querySelectorAll('.popup-content .popup-table')].some(table=>
                          table.getBoundingClientRect().right>p.querySelector('.popup-content').getBoundingClientRect().right+1),
                        p.scrollWidth>p.clientWidth+1,
                        p.innerText.match(/Operation failed|Ошибка операции|Не удалось выполнить/)?.[0]]})()""")
                    print(stage,topic,result,flush=True)
                    assert result[0] and result[1]<=self.opts.width and result[2]>=80 and not any(result[3:]), (topic,result)
                    if topic in ("push","cbet") and stage=="final":
                        capture("-"+topic)
                click('.popup-head-actions button:last-child')
                wait("!"+get(".tactical-popup"))
            print("PASS 28 topics",flush=True)

        def reports():
            click('.find-stat')
            wait(get('.study-topics')+"?.isConnected")
            links=run("[...document.querySelectorAll('button[data-report]')].map(e=>e.dataset.report)")
            assert len(set(links))==len(links)==17,links
            for key in links:
                click(f'[data-report="{key}"]')
                if key=='matrix':
                    wait(get('.profile-detail-pane [data-profile-stat="@sample"] .observed')+"?.isConnected")
                    back=".profile-detail-head button"
                elif key in ('hero','vs','missed','places'):
                    target='.tournament-overview' if key=='places' else f'[data-cbet-mode="{key}"] [data-cbet-band="total"]'
                    wait(get('.profile-detail-pane '+target)+"?.isConnected")
                    back='.profile-detail-pane .catalog-back'
                else:
                    page={'finance':'Overview','cross':'Positions'}.get(key,key)
                    wait(get('.workspace-page')+"?.dataset.page==="+json.dumps(page))
                    back='.workspace-page>.catalog-back'
                QTest.qWait(360)
                assert not run("""[...document.querySelectorAll('.workspace-page [role=alert]')].filter(
                    e=>e.getClientRects().length&&e.innerText).map(e=>e.innerText)"""),key
                assert run("document.documentElement.scrollWidth<=innerWidth"),key
                click(back)
                wait(get('.workspace-page')+"?.dataset.page==='Player Profile'")
                print("return",key,flush=True)
            print("PASS 17 reports",flush=True)

        def partial():
            if self.opts.partial=="summary":
                wait(get('[data-first-archive]')+"?.isConnected")
                wait(get('[data-metric="roi"]')+"?.textContent.includes('100')")
                assert not run("!!document.querySelector('.latest-session,.integrated-history')")
                click('.finance-toggle')
                wait(get('.financial-results table')+"?.isConnected")
            else:
                wait(get('[data-open-stat="RFI"]')+"?.isConnected")
                click('.wb-heading-context .workspace-stages button:last-child')
                wait(get('.workspace-page .empty button')+"?.textContent.includes('Rush')")
                click('.workspace-page .empty button')
                wait(get('[data-open-stat="RFI"]')+"?.isConnected")
                choose('.filter-position select','SB')
                click('.filter-actions button[type=submit]')
                wait(get('.workspace-page .empty')+"?.isConnected")
                assert not run("!!document.querySelector('[data-first-archive],.workspace-page .empty button')")
                click('.filter-actions button[type=button]')
                wait(get('[data-open-stat="RFI"]')+"?.textContent.includes('50')")
            print("PASS partial",self.opts.partial,flush=True)

        def empty():
            wait(get('[data-first-archive]')+"?.isConnected")
            QTest.qWait(1200)
            assert not run("!!document.querySelector('.latest-session,.integrated-history,.finance-toggle')")
            capture("-empty")
            click(".find-stat")
            wait(get('[data-stat-link="RFI"]')+"?.isConnected")
            click('[data-stat-link="RFI"]')
            wait(get(".profile-empty-hands")+"?.isConnected")
            assert not run("!!document.querySelector('.profile-detail-pane .stat-matrix')")
            capture("-no-hands")
            click('[data-workspace="Compare & practice"]')
            wait(get(".trend-status:not([role=alert])")+"?.isConnected")
            assert not run(get(".trend-practice"))
            print("PASS empty",flush=True)

        def check():
            try:
                scenario=next((check for enabled,check in [
                    (self.opts.empty,empty),(self.opts.reports,reports),
                    (self.opts.topics,topics),(self.opts.partial,partial)] if enabled),None)
                if scenario:
                    wait(get(".workspace-page")+"?.isConnected")
                    scenario()
                    app.exit(0)
                    return
                wait(get('[data-open-stat="RFI"]')+"?.textContent.includes('50')")
                print("Overview ready, ms",round(1000*(time.monotonic()-self.started)),flush=True)
                if self.opts.timing_only:
                    app.exit(0)
                    return
                if not self.opts.baseline:
                    assert not run(get(".trend-line"))
                    assert run("document.documentElement.scrollWidth<=innerWidth")
                    wait(get('.finance-toggle')+"?.isConnected")
                    wait(get('.overview-links [data-metric="roi"]')+"?.textContent.includes('%')")
                    capture("")
                    catalog()
                    # Both requests can move the toggle between hit testing
                    # and the physical mouse event on return from Final.
                    wait(get('[data-open-stat="RFI"]')+"?.textContent.includes('50')")
                    wait(get('.overview-links [data-metric="roi"]')+"?.textContent.includes('%')")
                    click(".finance-toggle")
                    wait(get(".financial-results table")+"?.isConnected")
                    click(".finance-toggle")
                    click(".latest-session")
                    wait(get(".session-detail .stats")+"?.isConnected")
                    click('[data-workspace="Compare & practice"]')
                    wait(get('[data-trend="RFI"] [data-matched=true]')+"?.textContent.includes('50')")
                    click(".trend-practice")
                    hidden = '.hr-practice[data-concealed=true]'
                    wait(get(hidden)+"?.isConnected")
                    wait(get('.ix-list-item[aria-current=true]')+"?.dataset.handId==='BR160'")
                    assert not run(get('.ix-list-primary strong,.ix-list-secondary .cards,.hr-events [data-event-kind=collect]'))
                    assert not run(get('.hr-heading .btn.ml-auto'))
                    assert run("document.elementFromPoint(10,10).classList.contains('practice-backdrop')")
                    # BR160 is a UTG fold. Try an open raise, then revisit the difference.
                    click('[data-answer=yes]')
                    wait(get('.hr-differences')+"?.textContent.includes('1')")
                    wait(get('.hr-events [aria-current=step]')+"?.dataset.eventKind==='folds'")
                    click(".hr-neighbor:last-of-type")
                    wait(get('.ix-list-item[aria-current=true]')+"?.dataset.handId==='BR159'")
                    wait(get(hidden)+"?.isConnected")
                    click(".hr-differences")
                    wait(get('.ix-list-item[aria-current=true]')+"?.dataset.handId==='BR160'")
                    click('[data-answer=no]')
                    wait("!"+get(".hr-differences"))
                    click(".floating-replay-title button:last-child")
                    click(".trend-controls button[aria-expanded]")
                    assert run(get(".trend-table")+"?.querySelectorAll('tbody tr').length") == 2
                    assert run(get(".trend-mix")+".innerText.includes('BTN')")
                    capture("-contexts")
                    click('.trend-table tbody tr:first-child [data-period="1"]')
                    wait(get(".opportunity-hands .profile-hand-list header")+"?.innerText.includes('60')")
                    click(".opportunity-hands .profile-replay-start")
                    wait(get('.ix-list-item[aria-current=true]')+"?.dataset.handId==='BR159'")
                    click(".hr-neighbor:last-of-type")
                    wait(get('.ix-list-item[aria-current=true]')+"?.dataset.handId==='BR158'")
                    click(".floating-replay-title button:last-child")
                    wait("!"+get(".floating-replayer"))
                    assert run(get(".trend-table")+"?.isConnected")
                    run("(()=>{const e=document.querySelector('#trend-stat');e.value='Open push';"
                        "e.dispatchEvent(new Event('change',{bubbles:true}));return true;})()")
                    wait(get('.trend-panel')+"?.dataset.trend==='Open push'")
                click('[data-workspace="Sessions"]')
                wait(get('.session-detail .stats')+"?.isConnected")
                stat = '.session-detail [data-open-stat="RFI"]'
                if self.opts.baseline:
                    assert not run(get(stat))
                    assert run(get('.session-detail .stats')+".textContent.includes('RFI')")
                    print("Base: session frequency present without drilldown",flush=True)
                else:
                    click(stat)
                    wait(get('.session-detail .profile-hand-list header')+"?.innerText.includes('160')")
                    click('.opportunity-hands .profile-pages button:last-child')
                    wait(get('.profile-hand-id')+"?.textContent==='BR60'")
                    click('.opportunity-hands .profile-replay-start')
                    wait(get('.ix-list-item[aria-current=true]')+"?.dataset.handId==='BR60'")
                    click(".floating-replay-title button:last-child")
                    click('.opportunity-hands [role=group] button:last-of-type')
                    wait(get('.session-detail .profile-hand-list header')+"?.innerText.includes('80')")
                    click('.wb-heading-context .workspace-stages button:last-child')
                    wait("!"+get(".opportunity-hands"))
                    click('[data-workspace="Compare & practice"]')
                    wait(get(".trend-panel")+"?.dataset.trend==='Call direct push'")
                    assert not run(get('.trend-adjusted[data-matched=true]'))
                    click(".trend-controls button[aria-expanded]")
                    wait(get(".trend-table tbody td")+"?.textContent.includes('<10 BB')")
                    click(".trend-table tbody .link")
                    wait(get(hidden)+"?.isConnected")
                    wait(get('.ix-list-item[aria-current=true]')+"?.dataset.handId==='BR2000'")
                    assert not run(get('.ix-list-primary strong,.ix-list-secondary .cards,.hr-events [data-replay-street=flop]'))
                    assert not run(get('.hr-board .card,.hr-analyze'))
                    assert run(get('.hr-events [aria-current=step]')+"?.dataset.eventKind==='raises'")
                    capture("-final")
                    click('[data-answer=yes]')
                    wait(get('.hr-events [aria-current=step]')+"?.dataset.eventKind==='calls'")
                    assert not run(get('.hr-differences'))
                    click(".floating-replay-title button:last-child")
                    click(".trend-detail .trend-filter .link")
                    wait(get(".decision-review")+"?.isConnected")
                    click('[data-workspace="Compare & practice"]')
                    click('.wb-heading-context .workspace-stages button:first-child')
                    wait(get(".trend-panel")+"?.dataset.trend==='Open push'")
                    assert run(get("#trend-stat")+".value==='Open push'")
                print("PASS", self.opts.language, self.opts.width,flush=True)
                app.exit(0)
            except Exception:
                traceback.print_exc()
                print(run("document.body.innerText.slice(0,1600)"),flush=True)
                if self.opts.capture:
                    window.grab().save(str(self.opts.capture))
                app.exit(1)
        QTimer.singleShot(250,check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", choices=["ru","en"], default="ru")
    parser.add_argument("--width", type=int, default=1366)
    parser.add_argument("--height", type=int, default=768)
    parser.add_argument("--partial",choices=["summary","rush"])
    parser.add_argument("--reports",action="store_true")
    parser.add_argument("--topics",action="store_true")
    parser.add_argument("--empty",action="store_true")
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--timing-only", action="store_true")
    parser.add_argument("--baseline", action="store_true",help="Use with the original audit.3 dist")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        os.environ["LOCALAPPDATA"] = work
        import desktop
        if options.partial=="summary":
            from tests.test_financial import summary
            entry=Path(work)/"summary.txt"
            entry.write_text(summary(123,payout="$2"),encoding="utf-8")
            desktop.run("import",[entry])
        elif not options.empty:
            from tests.test_decision_trends import composition_fixture
            path = Path(work)/"mix.txt"
            composition_fixture(path)
            assert desktop.run("import",[path])[0] == {"rush":160}
            if not options.timing_only and not options.partial:
                from tests.test_financial import summary
                totals = []
                for i in range(40):
                    entry = Path(work)/f"summary-{i}.txt"
                    entry.write_text(summary(100+i, nominal="2.50", cost="$1.25+$0.25+$1",
                                             payout="$11" if i%4==0 else "$0"), encoding="utf-8")
                    totals.append(entry)
                desktop.run("import",totals)
                from tests.test_decision_state import archive, RUN
                final = archive({"D":500,"S":100,"Hero":300},
                                "D: folds\nS: raises 80 to 100 and is all-in\nHero: calls 80\n"+RUN,200)
                path = Path(work)/"push.txt"
                path.write_text(final.replace("BR9:", "BR2000:"), encoding="utf-8")
                assert desktop.run("import",[path])[0] == {"final":1}
        gate = Paths(options)
        gate.started = time.monotonic()
        raise SystemExit(desktop.main(soak=gate))

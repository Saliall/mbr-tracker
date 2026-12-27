"""One real QWebEngine/React/SQLite smoke. Used only in explicit CLI smoke mode."""
import json
from pathlib import Path
from time import perf_counter


FINAL_SMOKE = """Poker Hand #BR997: Tournament #77, Mystery Battle Royale $2.50 Hold'em No Limit - Level 7(10/20(0)) - 2026/01/01 00:00:00
Table '1' 9-max Seat #1 is the button
Seat 1: Hero (100 in chips)
Seat 2: V (100 in chips)
Hero: posts small blind 10
V: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Hero: calls 10
V: raises 80 to 100 and is all-in
Hero: calls 80 and is all-in
*** FLOP *** [2c 3s 4d]
*** TURN *** [2c 3s 4d] [9c]
*** RIVER *** [2c 3s 4d 9c] [Th]
Hero collected 200 from pot
*** SUMMARY ***
Total pot 200 | Rake 0
"""

RIVER_SMOKE = """Poker Hand #BR998: Tournament #78, Mystery Battle Royale $2.50 Hold'em No Limit - Level 7(10/20(0)) - 2026/01/01 00:01:00
Table '1' 9-max Seat #1 is the button
Seat 1: Hero (200 in chips)
Seat 2: V (200 in chips)
Hero: posts small blind 10
V: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Hero: calls 10
V: checks
*** FLOP *** [2c 3s 4d]
V: checks
Hero: checks
*** TURN *** [2c 3s 4d] [9c]
V: checks
Hero: checks
*** RIVER *** [2c 3s 4d 9c] [Th]
V: bets 180 and is all-in
Hero: calls 180 and is all-in
Hero collected 400 from pot
*** SUMMARY ***
Total pot 400 | Rake 0
"""

FOUR_SEAT_SMOKE = """Poker Hand #BR996: Tournament #79, Mystery Battle Royale $2.50 Hold'em No Limit - Level 7(10/20(0)) - 2026/01/01 00:02:00
Table '1' 9-max Seat #1 is the button
Seat 1: Hero (100 in chips)
Seat 2: F (79 in chips)
Seat 3: V (200 in chips)
Seat 4: T (101 in chips)
F: posts small blind 10
V: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [2c 3d]
T: calls 20
Hero: calls 20
F: folds
V: checks
*** FLOP *** [As Ks Qs]
V: bets 21
T: calls 21
Hero: calls 21
*** TURN *** [As Ks Qs] [Js]
V: bets 20
T: folds
Hero: calls 20
*** RIVER *** [As Ks Qs Js] [Ts]
V: bets 139 and is all-in
Hero: calls 39 and is all-in
Uncalled bet (100) returned to V
Hero collected 125 from pot
V collected 126 from pot
*** SUMMARY ***
Total pot 251 | Rake 0"""

def seed_recovery(fixture):
    """Seed the exact retained-file state on the isolated smoke catalogue."""
    from contextlib import closing
    import os
    from tempfile import TemporaryDirectory
    import database_manager as db
    import store

    with db.session() as manager:
        key = manager.create("Interrupted archive")
        original = Path(manager.get(key)["path"])
        with closing(manager.connect(key)) as connection:
            with TemporaryDirectory(prefix="mbr-smoke-fixture-") as directory:
                final = Path(directory) / "final.txt"
                final.write_text(FINAL_SMOKE+"\n"+RIVER_SMOKE+"\n"+FOUR_SEAT_SMOKE, encoding="utf-8")
                counts, errors = store.import_paths(connection, [fixture, final])
            if counts != {"rush": 1, "final": 3} or errors:
                raise RuntimeError("Invalid recovery smoke fixture")
            connection.execute("PRAGMA journal_mode=DELETE")
    os.link(original, db.retained_path(original))
    original.unlink()
    return db.retained_path(original)


def exercise(app, window, page, destination, version, retained, writes_pending):
    from PySide6.QtCore import QTimer

    def trace(message):
        with open(destination+'.trace','a',encoding='utf-8') as f:
            print(message,file=f)
    started = perf_counter()
    timer = QTimer(window)
    timer.setInterval(45)
    phase = 0
    busy = False
    saved = False

    def stop():
        trace(f'watchdog phase={phase}/{len(scripts)} saved={saved} busy={busy} visible={window.isVisible()} modal={bool(app.activeModalWidget())}')
        if not saved:
            timer.stop()
            Path(destination).write_text(json.dumps(dict(error="Qt scenario timeout", phase=phase)), encoding="utf-8")
            app.exit(3)

    def advance(value):
        nonlocal phase, busy, saved
        busy = False
        if not value:
            return
        trace(f'phase {phase} ok')
        phase += 1
        if phase != len(scripts):
            return
        # A lab may still be opening its SQLite library. Closing now would
        # deliberately open the production database-busy modal in a headless run.
        # Keep the watchdog armed until normal close has actually been accepted.
        finish()

    def finish():
        nonlocal saved
        if writes_pending():
            return
        timer.stop()
        trace('requesting normal close after database writes completed')
        if not window.close():
            Path(destination).write_text(json.dumps(dict(error="Window refused close", phase=phase)), encoding="utf-8")
            app.exit(3)
            return
        from contextlib import closing
        import sqlite3
        import store
        if paint_index is not None:
            with closing(sqlite3.connect(store.db_path().parent / 'strategy-library.sqlite3')) as db:
                row = db.execute("SELECT text FROM ranges WHERE name=?", ('Packaged smoke',)).fetchone()
            expected = json.loads(row[0])['combos'] if row else {}
            if not guard_checked or len(expected)!=6 or any(k[0]!='A' or k[2]!='A' or v!={'raise':100000000} for k,v in expected.items()):
                Path(destination).write_text(json.dumps(dict(error="Guarded strategy edit not persisted",phase=phase)),encoding="utf-8")
                app.exit(3)
                return
        result = dict(version=version, pending_write_close_refused=guard_checked, trainer_history_verified=paint_index is not None,
                      phase_count=len(scripts), normal_close_accepted=True, window_loaded=True, webchannel=True,
                      imported=1, replay=True, recovered=retained.is_file(), switched=True, analysis_cancelled=True, review_to_analysis=True, four_seat_equity=0.5, equity=1, icm_verified=True, graph_slice_verified=True, replay_rewind_and_analysis_return=True, research_round_trip=True, profile_popup_round_trip=True, language_switched=True, integrated_labs_verified=(("integrated-labs" in version or "-test." in version)), scenario_seconds=round(perf_counter()-started, 3))
        Path(destination).write_text(json.dumps(result), encoding="utf-8")
        saved = True
        trace('normal close accepted; result saved')

    scripts = [
        """(() => {
            if (!document.querySelector('[data-page="Overview"]')) return false;
            const button=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Import hands');
            if (!button || button.disabled) return false;
            button.click(); return true;
        })()""",
        """(() => {
            const modal=[...document.querySelectorAll('pre')].find(x=>x.textContent.includes('PokerCraft import'));
            if (!modal || !modal.textContent.includes('rush: 1')) return false;
            const esc = new KeyboardEvent('keydown', {key:'Escape'});
            window.dispatchEvent(esc);
            const button=document.querySelector('[data-workspace="Hands"]');
            if (!button || document.querySelector('[data-workspace="Replayer"]')) return false;
            button.click(); return true;
        })()""",
        """(() => {
            const b=document.querySelector('.history-grid .replay-shortcut');
            if(!b)return false;b.click();return true;
        })()""",
        """(() => {
            if (!document.querySelector('.floating-replayer .hr-felt') ||
                document.querySelectorAll('[data-replay-seat]').length !== 5) return false;
            const db=document.querySelector('button[title="Manage databases"]');
            if (!db || db.disabled) return false;
            db.click(); return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('[aria-label="Archive recovery"] button')]
                .find(x=>x.textContent.includes('Interrupted archive'));
            if (!b || b.disabled) return false;
            b.click(); return true;
        })()""",
        """(() => {
            const input=document.querySelector('input[placeholder="Database name"]');
            if (!input || input.disabled) return false;
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,'Recovered smoke');
            input.dispatchEvent(new Event('input',{bubbles:true})); return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('[role="dialog"] button')]
                .find(x=>x.textContent==='Confirm recovery');
            if (!b || b.disabled) return false;
            b.click(); return true;
        })()""",
        """(() => {
            if (!document.querySelector('[aria-label="Databases"] [role="status"]')?.textContent.includes('Safety copy kept')) return false;
            const b=[...document.querySelectorAll('[role="dialog"] button')].find(x=>x.textContent==='Switch');
            if (!b || b.disabled) return false;
            b.click(); return true;
        })()""",
        """(() => {
            if(document.querySelector('.workspace-database')?.title!=='Recovered smoke' ||
                document.querySelector('.floating-replayer')) return false;
            [...document.querySelectorAll('.workspace-stages button')].find(x=>x.textContent.trim()==='Final').click();
            document.querySelector('.wb-extra').click();
            const tool=document.querySelector('#wb-extra:popover-open [data-workspace="Decision Analysis"]');
            if(!tool||!tool.offsetWidth)return false;
            tool.click(); return true;
        })()""",
        """(() => {
            const field=document.querySelector('[aria-label="Archived Final hand"]');
            if(!field) return false;
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(field,'BR997');
            field.dispatchEvent(new Event('input',{bubbles:true}));return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.night-workbench button')].find(x=>x.textContent==='Load decision moments');
            if(!b || b.disabled) return false;
            b.click();return true;
        })()""",
        """(() => {
            const range=document.querySelector('[aria-label="Opponent range text"]');
            const samples=document.querySelector('.night-workbench input[max="50000"]');
            if(!range||!samples) return false;
            Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(range,'KK,QQ,JJ,TT,AKs');
            range.dispatchEvent(new Event('input',{bubbles:true}));
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(samples,'50000');
            samples.dispatchEvent(new Event('input',{bubbles:true}));return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.night-workbench button')].find(x=>x.textContent==='Compute range equity (heads-up)');
            if(!b || b.disabled) return false;
            b.click();
            const t=setInterval(()=>{
                const cancel=[...document.querySelectorAll('.night-workbench button')].find(x=>x.textContent==='Cancel calculation');
                if(cancel){clearInterval(t);cancel.click();}
            },3);
            return true;
        })()""",
        """(() => {
            if(!document.querySelector('.night-workbench [role="alert"]')?.textContent.includes('Cancelled')) return false;
            document.querySelector('.wb-extra').click();
            const tool=document.querySelector('#wb-extra:popover-open [data-workspace="Decision Review"]');
            if(!tool||!tool.offsetWidth)return false;
            tool.click(); return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Scan full archive');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const tr=[...document.querySelectorAll('tr')].find(r=>r.textContent.includes('BR996'));
            const b=tr&&[...tr.querySelectorAll('button')].find(x=>x.textContent.trim()==='Analyze decision');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const range=document.querySelector('[aria-label="Opponent range text"]');
            if(!range||document.querySelectorAll('.decision-seat').length!==4)return false;
            Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(range,'4c5d');
            range.dispatchEvent(new Event('input',{bubbles:true}));return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.night-workbench button')].find(x=>x.textContent==='Compute range equity (heads-up)');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            if(!document.querySelector('.night-workbench')?.textContent.includes('50.00%'))return false;
            document.querySelector('.wb-extra').click();
            const tool=document.querySelector('#wb-extra:popover-open [data-workspace="Decision Review"]');
            if(!tool||!tool.offsetWidth)return false;
            tool.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Scan full archive');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Open BR996 in replay');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.replay button')].find(x=>x.textContent.trim()==='Analyze Final decision');
            const board=document.querySelector('[aria-label="Board"]');
            if(!b||b.disabled||board?.querySelectorAll('.card').length!==5)return false;
            const first=document.querySelector('button[aria-label="First step"]');
            first.click(); return true;
        })()""",
        """(() => {
            if(document.querySelector('[aria-label="Board"]')?.querySelectorAll('.card').length!==0)return false;
            const b=[...document.querySelectorAll('.replay button')].find(x=>x.textContent.trim()==='Jump to supported decision');
            if(!b)return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.replay button')].find(x=>x.textContent.trim()==='Analyze Final decision');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Back to replayer');
            if(!b||document.querySelectorAll('.decision-seat').length!==4)return false;
            b.click();return true;
        })()""",
        """(() => {
            if(document.querySelector('[aria-label="Board"]')?.querySelectorAll('.card').length!==5)return false;
            document.querySelector('[aria-label="Close replayer"]').click();
            document.querySelector('.wb-extra').click();
            const tool=document.querySelector('#wb-extra:popover-open [data-workspace="Decision Review"]');
            if(!tool||!tool.offsetWidth)return false;
            tool.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Find saved reviews');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Resume saved settings');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const tr=[...document.querySelectorAll('tr')].find(r=>r.textContent.includes('BR998'));
            const b=tr&&[...tr.querySelectorAll('button')].find(x=>x.textContent.trim()==='Analyze decision');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const range=document.querySelector('[aria-label="Opponent range text"]');
            if(!range||document.querySelector('[aria-label="Hero decision"]')?.value!=='3')return false;
            Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(range,'KsKd');
            range.dispatchEvent(new Event('input',{bubbles:true}));return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.night-workbench button')].find(x=>x.textContent==='Compute range equity (heads-up)');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const root=document.querySelector('.night-workbench');
            if(!root?.textContent.includes('100.00%'))return false;
            const mode=root.querySelector('[aria-label="Rules profile"]');
            if(!mode)return false;
            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(mode,'custom');
            mode.dispatchEvent(new Event('change',{bubbles:true}));return true;
        })()""",
        """(() => {
            const root=document.querySelector('.night-workbench');
            const area=root?.querySelector('[aria-label="Custom rules JSON"]');
            if(!area)return false;
            Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(area,
                JSON.stringify({room:'Synthetic smoke',payouts:[4,3,2],outcomes:[[0.5,0.75],[2.5,0.25]]}));
            area.dispatchEvent(new Event('input',{bubbles:true}));
            for(const check of root.querySelectorAll('.result-pane input[type="checkbox"]')){
                const text=check.parentElement.textContent;
                if((text.includes('archive includes')||text.includes('Assume one bounty'))&&!check.checked)check.click();
            }
            return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.night-workbench button')].find(x=>x.textContent==='Compare fold and call');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const modeled=document.querySelector('.night-results');
            if(!modeled?.textContent.includes('45.00%')||!modeled.textContent.includes('$1.5500'))return false;
            document.querySelector('nav button[data-workspace="Graphs"]').click();
            return true;
        })()""",
        """(() => {
            const range=document.querySelector('[aria-label="Graph range"]');
            if(!range||!document.querySelector('.plotSvg'))return false;
            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(range,'-25');
            range.dispatchEvent(new Event('change',{bubbles:true}));return true;
        })()""",
        """(() => {
            const graph=document.querySelector('.graph-workbench');
            if(!document.querySelector('.plotSvg')||!graph?.textContent.includes('1 hands'))return false;
            document.querySelector('nav button[data-workspace="Positions"]').click();return true;
        })()""",
        """(() => {
            if(!document.querySelector('.position-grid'))return false;
            const s=document.querySelector('.research-panel>summary');
            if(!s)return false;
            s.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.research-matrix button')].find(x=>x.textContent.trim()==='AA');
            if(!b||b.offsetParent===null)return false;
            b.click();return true;
        })()""",
        """(() => {
            const label=[...document.querySelectorAll('.research-options label')].find(x=>x.textContent.startsWith('Players dealt in'));
            const s=label?.querySelector('select');
            if(!s)return false;
            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,'2');
            s.dispatchEvent(new Event('change',{bubbles:true}));return true;
        })()""",
        """(() => {
            const label=[...document.querySelectorAll('.research-options label')].find(x=>x.textContent.startsWith('Street seen'));
            const s=label?.querySelector('select');
            if(!s)return false;
            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,'river');
            s.dispatchEvent(new Event('change',{bubbles:true}));return true;
        })()""",
        """(() => {
            const label=[...document.querySelectorAll('.research-options label')].find(x=>x.textContent.startsWith('Postflop action'));
            const s=label?.querySelector('select');
            if(!s)return false;
            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,'calls');
            s.dispatchEvent(new Event('change',{bubbles:true}));return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Apply hand filters');
            if(!b)return false;
            b.click();return true;
        })()""",
        """(() => {
            const rows=document.querySelectorAll('.position-hands tbody tr');
            const total=document.querySelector('.position-grid tfoot tr td');
            if(rows.length!==1||!rows[0].textContent.includes('BR998')||total?.textContent.trim()!=='1')return false;
            rows[0].querySelector('[aria-label="Replay BR998"]').click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.replay button')].find(x=>x.textContent.trim()==='Jump to supported decision');
            if(!b)return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('.replay button')].find(x=>x.textContent.trim()==='Analyze Final decision');
            if(!b||b.disabled)return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Back to replayer');
            if(!b||document.querySelectorAll('.decision-seat').length!==2)return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=document.querySelector('.replay [aria-label="Back to Positions"]');
            if(!b||document.querySelectorAll('.hr-board .card').length!==5)return false;
            b.click();return true;
        })()""",
        """(() => {
            const rows=document.querySelectorAll('.position-hands tbody tr');
            if(rows.length!==1||!rows[0].textContent.includes('BR998'))return false;
            if(document.querySelectorAll('.research-active button').length!==4)return false;
            document.querySelector('nav button[data-workspace="Player Profile"]').click();return true;
        })()""",
        """(() => {
            const b=document.querySelector('[data-page="Player Profile"] button[aria-label^="Open shove · Total"]');
            if(!b||!b.getAttribute('aria-label').includes('0/1'))return false;
            b.click();return true;
        })()""",
        """(() => {
            const matrix=document.querySelector('.profile-detail-pane .stat-matrix');
            if(matrix?.querySelectorAll('button').length!==169)return false;
            const b=matrix.querySelector('[data-holding="AA"]');
            if(!b||b.dataset.frequency!=='0'||!b.dataset.leakStat)return false;
            b.click();return true;
        })()""",
        """(() => {
            const history=document.querySelector('.profile-detail-pane .profile-hand-list');
            if(!history||!history.querySelector('header b')?.textContent.trim().endsWith('0'))return false;
            const b=[...document.querySelectorAll('.profile-outcomes button')].find(x=>x.textContent.trim()==='Opportunities');
            if(!b||b.getAttribute('aria-pressed')!=='false')return false;
            b.click();return true;
        })()""",
        """(() => {
            const rows=document.querySelectorAll('.profile-detail-pane .profile-hand');
            const b=document.querySelector('.profile-detail-pane [aria-label="Replay BR998"]');
            if(rows.length!==1||!b||!document.querySelector('.profile-detail-pane .scope-strip'))return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=document.querySelector('.floating-replayer [aria-label="Back to Statistics"]');
            if(document.querySelector('.hr-report')||!document.querySelector('.hr-events [data-replay-street=river]'))return false;
            if(!b||document.querySelectorAll('[data-replay-seat]').length!==2||!document.querySelector('[data-page="Player Profile"]'))return false;
            b.click();return true;
        })()""",
        """(() => {
            const b=document.querySelector('.profile-detail-pane [aria-label="Replay BR998"]');
            if(!b||document.querySelectorAll('.research-active button').length!==4||document.querySelector('.floating-replayer'))return false;
            document.querySelector('nav button[data-workspace="Settings"]').click();return true;
        })()""",
        """(() => {
            const mode=document.querySelector('[aria-label="Language"]');
            if(!mode)return false;
            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(mode,'ru');
            mode.dispatchEvent(new Event('change',{bubbles:true}));return true;
        })()""",
        """Boolean(document.querySelector('[data-workspace="Settings"]')?.textContent.includes('Настройки'))""",
    ]

    paint_index = None
    hold = None
    guard_checked = False
    if ("integrated-labs" in version or "-test." in version):
        scripts += [
            """(() => {const b=document.querySelector('[data-workspace="Range Lab"]');if(!b)return false;b.click();return true})()""",
            """(() => {const w=document.querySelector('.rl-workspace');if(!w||w.querySelectorAll('.rl-matrix button').length!==169||!w.querySelector('.rl-totals b'))return false;w.querySelector('.rl-matrix [aria-label="AA"]').click();return true})()""",
            """(() => {const w=document.querySelector('.rl-workspace');const totals=w?.querySelectorAll('.rl-totals span b');if(!totals||totals.length!==2||Array.from(totals).some(b=>Number(b.textContent)!==6))return false;w.querySelector('.rl-player:nth-child(2) button').click();return true})()""",
            """(() => {const e=document.querySelector('.rl-matrix [aria-label="KK"]');if(!e||!document.querySelector('.rl-totals b'))return false;e.click();return true})()""",
            """(() => {if(!document.querySelector('.rl-eq-row strong'))return false;document.querySelector('.rl-matrix [aria-label="QQ"]').click();return true})()""",
            """(() => {if(Number(document.querySelector('.rl-totals b')?.textContent)!==12)return false;document.querySelector('.rl-boardgroup .rl-cardstrip').click();return true})()""",
            *[f"(() => {{const b=document.querySelector('.rl-deck [aria-label={json.dumps(card)}]');if(!b||b.disabled)return false;b.click();return true}})()" for card in ("Kh","8s","2c")],
            """(() => {return !document.querySelector('.rl-picker')&&document.querySelectorAll('.rl-boardgroup .rl-card').length===3})()""",
            """(() => {const b=document.querySelector('[data-category="made:pair"]');if(!b||!document.querySelector('.rl-eq-row strong'))return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.rl-apply-filter');if(!b||b.disabled)return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.rl-toggle-filter');if(!b||Number(document.querySelector('.rl-totals b')?.textContent)!==6||!document.querySelector('.rl-eq-row strong'))return false;b.click();return true})()""",
            """(() => {if(Number(document.querySelector('.rl-totals b')?.textContent)!==12)return false;document.querySelector('.rl-back').click();return true})()""",
            """(() => {if(document.querySelector('.rl-workspace'))return false;const b=document.querySelector('[data-workspace="Strategy Lab"]');if(!b)return false;b.click();return true})()""",
            """(() => {const b=[...document.querySelectorAll('.sl-create button')].find(x=>x.textContent.trim()==='+ Стратегия');if(!b||b.disabled)return false;b.click();return true})()""",
            """(() => {const e=document.querySelector('.sl-create-form input');if(!e)return false;Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'Packaged smoke');e.dispatchEvent(new Event('input',{bubbles:true}));return true})()""",
            """(() => {const b=document.querySelector('.sl-create-form button.primary');if(!b||b.disabled)return false;b.click();return true})()""",
            """(() => {const w=document.querySelector('.sl-workspace');if(w?.querySelector('.sl-current h3')?.textContent!=='Packaged smoke'||w.querySelectorAll('.sl-matrix button').length!==169||!w.querySelector('.sl-tree-node[data-strategy]'))return false;return true})()""",
        ]
        # Fixture writer below owns a RESERVED lock on this disposable strategy
        # DB. Paint a real class, then explicitly save it from the real editor.
        paint_index = len(scripts)
        scripts += [
            """(() => {const e=document.querySelector('.sl-matrix [aria-label="AA"]');if(!e||e.dataset.state!=='empty')return false;e.click();return true})()""",
            """(() => {const e=document.querySelector('.sl-matrix [aria-label="AA"]');if(e?.dataset.state!=='full')return false;document.querySelector('.sl-header-actions button').click();return true})()""",
            """(() => {const w=document.querySelector('.sl-workspace');if(w?.querySelector('.sl-save-state')?.textContent!=='Сохранено локально')return false;w.querySelector('.sl-train').click();return true})()""",
            """(() => {const start=document.querySelector('.ut-start'), e=document.querySelector('.ut-options input[type="number"]');if(!start||start.disabled||!e)return false;
              Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'1');e.dispatchEvent(new Event('input',{bubbles:true}));return true})()""",
            """(() => {const b=document.querySelector('.ut-start');if(!b||b.disabled||document.querySelector('.ut-options input[type="number"]').value!=='1')return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-play [data-answer="fold"]');if(!b||b.disabled||document.querySelectorAll('.ut-play .ut-hole .card').length!==2)return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-next');if(!b||!document.querySelector('.ut-reference[data-allowed="false"]')||!document.querySelector('.ut-choices [data-answer="raise"] small')?.textContent.startsWith('100%'))return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-retry');if(!b||b.disabled||b.closest('[inert]')||!document.querySelector('.ut-summary')?.textContent.includes('0 / 1'))return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-play [data-answer="raise"]');if(!b||b.disabled)return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-next');if(!b||!document.querySelector('.ut-reference[data-allowed="true"]'))return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-back');if(!b||b.disabled||!document.querySelector('.ut-summary')?.textContent.includes('1 / 1'))return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-history button');if(!b||!document.querySelector('.ut-setup'))return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-back');if(!b||b.disabled||!document.querySelector('.ut-results .ut-result-choice'))return false;b.click();return true})()""",
            """(() => {const b=document.querySelector('.ut-back');if(!b||!document.querySelector('.ut-setup'))return false;b.click();return true})()""",
            """(() => {const w=document.querySelector('.sl-workspace');if(!w||w.inert||document.querySelector('.ut-setup'))return false;w.querySelector('.sl-header-actions button:last-child').click();return true})()""",
            """!document.querySelector('.sl-workspace') && !document.querySelector('.rl-workspace')""",
        ]

    def exercise_close_guard():
        # This is the normal production window and its real modal. Only the
        # independent lock and the simulated OK click belong to the smoke test.
        from PySide6.QtWidgets import QMessageBox
        nonlocal hold, guard_checked
        assert hold is not None
        timer.stop()
        messages = []
        def dismiss():
            modal = app.activeModalWidget()
            if isinstance(modal, QMessageBox):
                messages.append(modal.text())
                modal.accept()
        QTimer.singleShot(0, dismiss)
        try:
            refused = not window.close()
        finally:
            hold.rollback()
            hold.close()
            hold = None
        guard_checked = refused and window.isVisible() and any(
            "Операция с базой" in msg or "database operation is still running" in msg for msg in messages)
        trace(f'close while real archive write pending: refused={refused} modal={bool(messages)} guard={guard_checked}')
        if not guard_checked:
            Path(destination).write_text(json.dumps(dict(error="Close/write guard failed",phase=phase)),encoding="utf-8")
            app.exit(3)
            return
        timer.start()

    def tick():
        nonlocal busy, hold
        if not busy and phase == paint_index and not hold:
            import sqlite3
            import store
            hold = sqlite3.connect(store.db_path().parent / "strategy-library.sqlite3", timeout=0)
            hold.execute("BEGIN IMMEDIATE")
        if hold and phase > paint_index and writes_pending():
            exercise_close_guard()
            return
        if phase == len(scripts):
            finish()
            return
        if busy:
            return
        busy = True
        page.runJavaScript(scripts[phase], advance)

    timer.timeout.connect(tick)
    QTimer.singleShot(30000, stop)
    timer.start()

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
                final.write_text(FINAL_SMOKE, encoding="utf-8")
                counts, errors = store.import_paths(connection, [fixture, final])
            if counts != {"rush": 1, "final": 1} or errors:
                raise RuntimeError("Invalid recovery smoke fixture")
            connection.execute("PRAGMA journal_mode=DELETE")
    os.link(original, db.retained_path(original))
    original.unlink()
    return db.retained_path(original)


def exercise(app, window, page, destination, version, retained):
    from PySide6.QtCore import QTimer

    started = perf_counter()
    timer = QTimer(window)
    timer.setInterval(45)
    phase = 0
    busy = False
    saved = False

    def stop():
        if not saved:
            timer.stop()
            Path(destination).write_text(json.dumps(dict(error="Qt scenario timeout", phase=phase)), encoding="utf-8")
            app.exit(3)

    def advance(value):
        nonlocal phase, busy, saved
        busy = False
        if not value:
            return
        phase += 1
        if phase != len(scripts):
            return
        timer.stop()
        result = dict(version=version, window_loaded=True, webchannel=True,
                      imported=1, replay=True, recovered=retained.is_file(), switched=True, analysis_cancelled=True, scenario_seconds=round(perf_counter()-started, 3))
        Path(destination).write_text(json.dumps(result), encoding="utf-8")
        saved = True
        window.close()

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
            const button=document.querySelector('button[title="Replayer"]');
            if (!button) return false;
            button.click(); return true;
        })()""",
        """(() => {
            if (!document.querySelector('[data-page="Replayer"] .hr-felt') ||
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
            if (!document.querySelector('[role="dialog"] [role="status"]')?.textContent.includes('Safety copy kept')) return false;
            const b=[...document.querySelectorAll('[role="dialog"] button')].find(x=>x.textContent==='Switch');
            if (!b || b.disabled) return false;
            b.click(); return true;
        })()""",
        """(() => {
            if(document.querySelector('.workspace-database')?.title!=='Recovered smoke' ||
                !document.querySelector('[data-page="Replayer"] .hr-felt')) return false;
            [...document.querySelectorAll('.workspace-stages button')].find(x=>x.textContent.trim()==='Final').click();
            document.querySelector('nav button[title="Decision Analysis"]').click(); return true;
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
        """Boolean(document.querySelector('.night-workbench [role="alert"]')?.textContent.includes('Cancelled'))""",
    ]

    def tick():
        nonlocal busy
        if busy or phase >= len(scripts):
            return
        busy = True
        page.runJavaScript(scripts[phase], advance)

    timer.timeout.connect(tick)
    QTimer.singleShot(30000, stop)
    timer.start()

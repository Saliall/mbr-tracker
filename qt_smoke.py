"""One real QWebEngine/React/SQLite smoke. Used only in explicit CLI smoke mode."""
import json
from pathlib import Path
from time import perf_counter


def exercise(app, window, page, destination, version):
    from PySide6.QtCore import QTimer

    started = perf_counter()
    timer = QTimer(window)
    timer.setInterval(125)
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
        if phase != 3:
            return
        timer.stop()
        result = dict(version=version, window_loaded=True, webchannel=True,
                      imported=1, replay=True, scenario_seconds=round(perf_counter()-started, 3))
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
        """Boolean(document.querySelector('[data-page="Replayer"] .hr-felt') &&
                   document.querySelectorAll('[data-replay-seat]').length === 5)""",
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

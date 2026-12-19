"""PySide6 host for the analysis UI. Local only: no HTTP server, no remote data.

The original Tk client (app.py) stays the packaged release target. This host is a
second, optional entry point that reuses the unchanged parser, storage, native
equity library and release manifest lookup.
"""
import json
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Event, Lock

import store  # noqa: F401  (re-exported for the UI layer)
import updater
import final_tables
import database_manager as databases

UI_VERSION = '0.3.0-alpha.1'
# Keep in step with app.py VERSION; the Qt build is not a release target.
ENGINE_VERSION = '0.1.0-alpha.2.1'
COMMANDS = ('status', 'report', 'import', 'replay', 'check', 'explore', 'database', 'night_context', 'night_model', 'night_range', 'night_equity', 'night_analyze', 'night_activity', 'night_stat_detail', 'night_review')


def overview(c):
    query, args = store.selection()
    return dict(
        totals=dict(c.execute('SELECT stage,count(*) FROM hands GROUP BY stage')),
        choices=[row[0] for row in c.execute(
            "SELECT DISTINCT buyin FROM hands WHERE stage IN ('rush','final') ORDER BY CAST(buyin AS REAL)")],
        path=c.execute('PRAGMA database_list').fetchone()[2],
        needs=store.needs_reanalysis(c),
        analysis=store.ANALYSIS_VERSION,
    )


def snapshot(c, filters):
    summary, stats = store.report(c, **filters)
    query, args = store.selection(**filters)
    sql = ('SELECT h.id,h.played,h.net,h.ev,h.ev_status,h.bb,h.board,h.buyin,h.level,'
           'p.position,p.effective_bb,p.cards')
    rows = []
    for row in c.execute(sql + query + ' ORDER BY h.played DESC,h.id DESC LIMIT 1000', args):
        item = dict(row)
        for key in ('cards', 'board'):
            item[key] = json.loads(item[key])
        rows.append(item)
    step = max(1, summary['n'] // 800)
    graph = [[min(index * step, summary['n']), actual, adjusted]
             for index, (actual, adjusted) in enumerate(store.graph(c, total=summary['n'], **filters))]
    volume = [row[0] for row in c.execute(
        'SELECT count(*)' + query + ' GROUP BY substr(h.played,1,10)'
        ' ORDER BY substr(h.played,1,10) DESC LIMIT 45', args)][::-1]
    return dict(final=final_tables.report(c), summary=summary, stats=stats, graph=graph, rows=rows, volume=volume, **overview(c))


def prepare(c, report):
    """alpha.2.1 raises ANALYSIS_VERSION; stored hands are recalculated once.

    Mirrors app.py: original histories, chip results and IDs are preserved, and
    reports stay unavailable until the recalculation finishes.
    """
    if store.needs_reanalysis(c):
        store.rebuild_analysis(c, progress=report)


def run(kind, payload, report=lambda event: None, cancelled=lambda:False):
    """Execute one command on the worker thread. Qt is imported only by main()."""
    if kind not in COMMANDS:
        raise ValueError('Unknown command')
    if kind == 'night_range':
        from night_ranges import status
        return status(payload["range"], payload["hero"], payload["board"])
    if kind == 'night_review':
        from night_review import fetch_page, review
        with databases.session() as manager, closing(manager.connect(migrate=False)) as c:
            c.execute('BEGIN')
            frozen = fetch_page(c, payload, database_id=manager.get()["id"])
        return review(frozen, payload, cancelled=cancelled, report=report)
    if kind in ('night_equity', 'night_analyze'):
        from night_archive import load_prefix
        from night_ranges import equity
        with databases.session() as manager, closing(manager.connect(migrate=False)) as c:
            c.execute('BEGIN')
            state = load_prefix(c, payload, database_id=manager.get()["id"])
        if kind == 'night_analyze':
            from night_analyzer import analyze
            return analyze(state, complete=payload["complete"], config=payload["profile"],
                           ranges=payload["ranges"], samples=payload["samples"], seed=payload["seed"],
                           odd_clockwise=payload.get("odd_clockwise"), future=payload.get("future"),
                           cancelled=cancelled)
        return equity(state["hole"] or [], state["board"], payload["ranges"],
                      samples=payload["samples"], seed=payload["seed"], cancelled=cancelled)
    if kind == 'check':
        # Informational only: this build never calls updater.install, so the
        # packaged Tk release and its assets are left untouched.
        release = updater.check(ENGINE_VERSION)
        return {'tag': release['tag_name']} if release else None
    if kind == 'database':
        return databases.command(payload)
    with databases.session() as manager, closing(manager.connect(migrate=False)) as c:
        if kind != 'status':
            prepare(c, report)
        if kind == 'status':
            # Reported before any recalculation so the UI can show pending work.
            return dict(overview(c), database=manager.get()['name'])
        if kind == 'import':
            databases.summary.cache_clear()
            # store.import_paths recalculates first and reports isolated per-file errors.
            return store.import_paths(c, payload, progress=report)
        if kind == 'replay':
            from hand_replay import load_replay
            c.execute('BEGIN')
            return load_replay(c, payload)
        c.execute('BEGIN')
        if kind == 'night_stat_detail':
            from night_stats import detail
            return detail(c, payload)
        if kind == 'night_activity':
            from night_stats import activity
            return activity(c, payload)
        if kind in ('night_context', 'night_model'):
            from night_archive import route
            return route(c, kind, payload, database_id=manager.get()["id"])
        if kind == 'explore':
            from explorer import explore
            return explore(c, payload)
        return dict(snapshot(c, payload), database=manager.get()['name'])


def asset():
    packaged = getattr(sys, 'frozen', False)
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)) / (
        'index.html' if packaged else 'dist/index.html')


def main():
    from PySide6.QtCore import QObject, Signal, Slot, QUrl
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage
    from PySide6.QtWebChannel import QWebChannel

    source = asset()
    if not source.exists():
        raise SystemExit('UI build not found: run "npm ci && npm run build" first')
    app = QApplication(sys.argv)
    try:
        lock = databases.instance_lock()
    except RuntimeError as error:
        QMessageBox.warning(None, 'MBR Tracker', str(error))
        return
    window = QWebEngineView()
    pool = ThreadPoolExecutor(max_workers=1)
    analysis_pool = ThreadPoolExecutor(max_workers=1)
    jobs = {}
    jobs_lock = Lock()
    url = QUrl.fromLocalFile(str(source))
    url.setFragment('desktop')

    class Page(QWebEnginePage):
        def acceptNavigationRequest(self, target, navigation, main_frame):
            return target == url

    class Bridge(QObject):
        result = Signal(str)
        progress = Signal(str)

        @Slot(str)
        def send(self, message):
            key, kind, payload = json.loads(message)

            if kind == 'night_cancel':
                with jobs_lock:
                    target = jobs.get(payload.get("token"))
                    if target is not None:
                        target.set()
                self.result.emit(json.dumps([key, bool(target), None]))
                return

            token = None
            event = Event()
            if kind in ('night_equity', 'night_analyze', 'night_review'):
                token = payload.get("token")
                with jobs_lock:
                    if not isinstance(token,str) or not 1<=len(token)<=100 or token in jobs or len(jobs)>=2:
                        self.result.emit(json.dumps([key, None, "Analysis queue is full or request token is invalid"]))
                        return
                    jobs[token] = event

            def emit(event):
                self.progress.emit(json.dumps(event, allow_nan=False, default=str))

            if kind == 'import':
                payload, _ = QFileDialog.getOpenFileNames(
                    window, 'Import PokerCraft', '',
                    'PokerCraft (*.txt *.zip *.TXT *.ZIP)')
                if not payload:
                    self.result.emit(json.dumps([key, None, None]))
                    return

            if kind == 'database' and payload['action'] in ('backup', 'open', 'restore'):
                save = payload['action'] == 'backup'
                choose = QFileDialog.getSaveFileName if save else QFileDialog.getOpenFileName
                path, _ = choose(window, 'Choose a new backup filename' if save else 'Open MBR database',
                                 '', 'SQLite (*.sqlite3 *.sqlite *.db);;All files (*)')
                if not path:
                    self.result.emit(json.dumps([key, 'cancelled', None]))
                    return
                payload['path'] = path

            def work():
                try:
                    output = json.dumps([key, run(kind, payload, emit, event.is_set), None],
                                        allow_nan=False, default=str)
                except Exception as error:
                    output = json.dumps([key, None, str(error)])
                if token is not None:
                    with jobs_lock:
                        jobs.pop(token, None)
                self.result.emit(output)
            (analysis_pool if token is not None else pool).submit(work)

    page = Page(window)
    window.setPage(page)
    bridge = Bridge()
    channel = QWebChannel(page)
    channel.registerObject('tracker', bridge)
    page.setWebChannel(channel)
    window.setWindowTitle('MBR Tracker %s (engine %s)' % (UI_VERSION, ENGINE_VERSION))
    window.resize(1440, 960)
    window.setMinimumSize(900, 620)
    window.load(url)
    window.show()
    app.exec()
    with jobs_lock:
        for event in jobs.values():
            event.set()
    analysis_pool.shutdown()
    pool.shutdown()
    lock.close()


def package_smoke(destination):
    """Packaging check only: run inside the bundled Windows process, no GUI/DB."""
    from mbr_math import icm
    from night_math import MODEL, profile
    from night_ranges import equity
    from night_analyzer import analyze as analyzer
    from night_review import review as review_engine
    from night_stats import detail as matrix

    rule = profile("1", {"official": "gg-eu-mbr-2026-12-19"})
    money = icm((100, 100), 1, rule["payouts"]).usd
    result = equity(["2c", "3d"], ["As", "Ks", "Qs", "Js", "Ts"], ["4c5d"])
    if (rule["mean"] != .945 or money != (3.5, 3.5) or result["equity"] != .5
            or not all(callable(f) for f in (analyzer, review_engine, matrix))):
        raise RuntimeError("Bundled math, native evaluator or rules failed the package smoke")
    Path(destination).write_text(json.dumps(dict(version=UI_VERSION, model=MODEL,
                                               native_equity=result["equity"], icm=money,
                                               rules=rule["id"], bundled=bool(getattr(sys,"frozen",False)))),
                                 encoding="utf-8")


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == "--package-smoke":
        package_smoke(sys.argv[2])
    else:
        main()

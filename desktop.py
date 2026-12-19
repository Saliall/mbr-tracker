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

import store  # noqa: F401  (re-exported for the UI layer)
import updater
import final_tables

UI_VERSION = '0.2.0-alpha.1'
# Keep in step with app.py VERSION; the Qt build is not a release target.
ENGINE_VERSION = '0.1.0-alpha.2.1'
COMMANDS = ('status', 'report', 'import', 'replay', 'check', 'explore')


def overview(c):
    query, args = store.selection()
    return dict(
        totals=dict(c.execute('SELECT stage,count(*) FROM hands GROUP BY stage')),
        choices=[row[0] for row in c.execute(
            "SELECT DISTINCT buyin FROM hands WHERE stage IN ('rush','final') ORDER BY CAST(buyin AS REAL)")],
        path=str(store.db_path()),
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
             for index, (actual, adjusted) in enumerate(store.graph(c, **filters))]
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


def run(kind, payload, report=lambda event: None):
    """Execute one command on the worker thread. Qt is imported only by main()."""
    if kind not in COMMANDS:
        raise ValueError('Unknown command')
    if kind == 'check':
        # Informational only: this build never calls updater.install, so the
        # packaged Tk release and its assets are left untouched.
        release = updater.check(ENGINE_VERSION)
        return {'tag': release['tag_name']} if release else None
    with closing(store.connect(migrate=False)) as c:
        if kind != 'status':
            prepare(c, report)
        if kind == 'status':
            # Reported before any recalculation so the UI can show pending work.
            return overview(c)
        if kind == 'import':
            # store.import_paths recalculates first and reports isolated per-file errors.
            return store.import_paths(c, payload, progress=report)
        if kind == 'replay':
            row = c.execute("SELECT raw,actions FROM hands WHERE id=? AND stage='rush'",
                            (payload,)).fetchone()
            if row is None:
                raise ValueError('No stored Rush hand with that ID')
            seats = [dict(item) for item in c.execute(
                'SELECT name,position,seat,stack,cards FROM players WHERE hand_id=? ORDER BY seat',
                (payload,))]
            for seat in seats:
                seat['cards'] = json.loads(seat.pop('cards'))
            hero = next(index for index, seat in enumerate(seats) if seat['name'] == 'Hero')
            return dict(raw=row['raw'], actions=json.loads(row['actions']),
                        seats=seats[hero:] + seats[:hero])
        c.execute('BEGIN')
        if kind == 'explore':
            from explorer import explore
            return explore(c, payload)
        return snapshot(c, payload)


def asset():
    packaged = getattr(sys, 'frozen', False)
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)) / (
        'index.html' if packaged else 'dist/index.html')


def main():
    from PySide6.QtCore import QObject, Signal, Slot, QUrl
    from PySide6.QtWidgets import QApplication, QFileDialog
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage
    from PySide6.QtWebChannel import QWebChannel

    source = asset()
    if not source.exists():
        raise SystemExit('UI build not found: run "npm ci && npm run build" first')
    app = QApplication(sys.argv)
    window = QWebEngineView()
    pool = ThreadPoolExecutor(max_workers=1)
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

            def emit(event):
                self.progress.emit(json.dumps(event, allow_nan=False, default=str))

            if kind == 'import':
                payload, _ = QFileDialog.getOpenFileNames(
                    window, 'Import PokerCraft', '',
                    'PokerCraft (*.txt *.zip *.TXT *.ZIP)')
                if not payload:
                    self.result.emit(json.dumps([key, None, None]))
                    return

            def work():
                try:
                    output = json.dumps([key, run(kind, payload, emit), None],
                                        allow_nan=False, default=str)
                except Exception as error:
                    output = json.dumps([key, None, str(error)])
                self.result.emit(output)
            pool.submit(work)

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
    pool.shutdown()


if __name__ == '__main__':
    main()

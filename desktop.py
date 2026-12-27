"""PySide6 host for the analysis UI. Local only: no HTTP server, no remote data.

The Qt application has its own Alpha update channel. The original Tk client
(app.py), its updater, and the mathematical and storage layers remain separate.
"""
import json
import sys
import os
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import closing

import store  # noqa: F401  (re-exported for the UI layer)
import updater
import final_tables
import database_manager as databases
from task_lane import Lane, Rejected

UI_VERSION = '0.3.0-beta.1-test.4'
# Keep in step with app.py VERSION; the Qt build is not a release target.
ENGINE_VERSION = '0.1.0-alpha.2.1'
COMMANDS = ('status', 'report', 'import', 'replay', 'check', 'explore', 'database', 'night_candidates', 'night_context', 'night_table', 'night_model', 'night_range', 'night_equity', 'night_analyze', 'night_activity', 'night_stat_detail', 'night_review', 'night_bulk', 'night_bulk_page', 'night_bulk_list', 'leak', 'range_lab', 'range_lab_equity', 'range_lab_rank', 'range_library', 'strategy_lab')


def overview(c):
    from financial import nominal
    from limit_key import limit_key
    choices=[row[0] for row in c.execute(
        "SELECT DISTINCT buyin FROM hands WHERE stage IN ('rush','final') ORDER BY CAST(buyin AS REAL)")]
    choices=list(dict.fromkeys(limit_key(v) for v in choices if nominal(v) is not None))
    seen={nominal(v) for v in choices}
    for (value,) in c.execute("SELECT DISTINCT json_extract(evidence,'$[0]') FROM pokercraft_finishes WHERE evidence IS NOT NULL"):
        number=nominal(value)
        if number is not None and number not in seen:
            choices.append(limit_key(value))
            seen.add(number)
    choices.sort(key=lambda v: nominal(v) or 0)
    blind_sizes={'rush':[],'final':[]}
    for stage,bb in c.execute("SELECT DISTINCT stage,bb FROM hands WHERE stage IN ('rush','final') AND bb>0 ORDER BY stage,bb"):
        blind_sizes[stage].append(bb)
    return dict(
        blind_sizes=blind_sizes,
        totals=dict(c.execute('SELECT stage,count(*) FROM hands GROUP BY stage')),
        choices=choices,
        path=c.execute('PRAGMA database_list').fetchone()[2],
        needs=store.needs_reanalysis(c),
        analysis=store.ANALYSIS_VERSION,
    )


def snapshot(c, filters, *, ui_shell=False, shell_lite=False):
    query, args = store.selection(**filters)
    sql = ('SELECT h.id,h.played,h.net,h.ev,h.ev_status,h.bb,h.board,h.buyin,h.level,'
           'p.position,p.effective_bb,p.cards')
    rows = []
    for row in c.execute(sql + query + ' ORDER BY h.played DESC,h.id DESC LIMIT ?', [*args,1 if ui_shell and shell_lite else 1000]):
        item = dict(row)
        for key in ('cards', 'board'):
            item[key] = json.loads(item[key])
        rows.append(item)
    if ui_shell:
        return dict(rows=rows, **overview(c))
    summary, stats = store.report(c, **filters)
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
    store.migrate_audit24(c)
    store.migrate_real_integrity(c,report)


def export_diagnostics(path, diagnostics):
    # Only aggregate counts from the active archive; no hand IDs or cards.
    try:
        with databases.session(lease_timeout=.35) as manager, closing(manager.connect()) as c:
            equity={'available':True, **store.ev_diagnostic_counts(c)}
    except (OSError,ValueError,RuntimeError,sqlite3.Error):
        equity={'available':False}
    return diagnostics.export(path,equity=equity)


def cancellable_query(connection, cancelled):
    if cancelled():
        raise RuntimeError("Cancelled")
    connection.set_progress_handler(lambda: int(cancelled()), 2000)


def mutates(kind, payload):
    return kind == 'import' or (kind in ('range_library','strategy_lab') and payload.get('action') not in ('get','model','parse','export_data')) or (kind=='leak' and payload.get('action') in ('create','edit','archive','restore','delete')) or (kind == 'database' and payload.get('action') not in ('list', 'page', 'recovery_list'))


def run(kind, payload, report=lambda event: None, cancelled=lambda:False, *, audit_import=False, archive_cache=None, import_context=None, import_cancel=lambda:False, archive_id=None):
    """Execute one command on the worker thread. Qt is imported only by main()."""
    if kind not in COMMANDS:
        raise ValueError('Unknown command')
    if archive_cache is not None and kind not in ("leak","range_library","strategy_lab") and mutates(kind, payload):
        archive_cache.clear()
    if kind == 'strategy_lab':
        from strategy_lab import command
        if payload.get('action') in ('range_library_list','range_library_get'):
            from range_library import command as ranges
            return ranges(store.db_path().parent/'range-library.sqlite3',{'action':'list' if payload['action']=='range_library_list' else 'get','id':payload.get('id')})
        return command(store.db_path().parent/'strategy-library.sqlite3',payload)
    if kind == 'range_library':
        from range_library import command
        return command(store.db_path().parent/'range-library.sqlite3',payload)
    if kind in ('range_lab','range_lab_equity','range_lab_rank'):
        from range_lab import calculate, distribution, export, parse, top, certain_blockers
        if kind == 'range_lab_equity':
            return calculate(payload['ranges'], payload['board'], payload['dead'],
                             payload.get('samples',20000), payload.get('seed',1), cancelled)
        if kind=='range_lab_rank':
            if cancelled():raise ValueError('Cancelled')
            value=export(top(float(payload['percent']),payload.get('criterion','chen'),payload.get('opponent','random')))
            if cancelled():raise ValueError('Cancelled')
            return value
        if payload.get('action')=='top':
            return export(top(float(payload['percent'])))
        if payload.get('action')=='normalize':
            return export(parse(payload['range']))
        blockers=certain_blockers(payload['ranges'],payload['active'],payload['board'],payload['dead']) if 'ranges' in payload else payload['dead']
        return distribution(payload['range'],payload['board'],blockers)
    if kind == 'night_range':
        from night_ranges import status
        return status(payload["range"], payload["hero"], payload["board"])
    if kind in ('night_bulk', 'night_bulk_page', 'night_bulk_list'):
        from night_bulk import list_saved, result_page, scan
        if kind == 'night_bulk':
            return scan(payload, cancelled=cancelled, report=report)
        return result_page(payload, archive_id=archive_id) if kind == 'night_bulk_page' else list_saved()
    if kind == 'night_review':
        from night_review import fetch_page, review
        with databases.session(lease_timeout=.35) as manager, closing(manager.connect(archive_id,migrate=False)) as c:
            cancellable_query(c, cancelled)
            c.execute('BEGIN')
            frozen = fetch_page(c, payload, database_id=manager.get(archive_id)["id"])
        return review(frozen, payload, cancelled=cancelled, report=report)
    if kind in ('night_equity', 'night_analyze'):
        from night_archive import equity_reason, load_prefix
        from night_ranges import equity
        with databases.session(lease_timeout=.35) as manager, closing(manager.connect(archive_id,migrate=False)) as c:
            cancellable_query(c, cancelled)
            c.execute('BEGIN')
            state = load_prefix(c, payload, database_id=manager.get(archive_id)["id"])
        if kind == 'night_analyze':
            from night_analyzer import analyze
            return analyze(state, complete=payload["complete"], config=payload["profile"],
                           ranges=payload["ranges"], samples=payload["samples"], seed=payload["seed"],
                           odd_clockwise=payload.get("odd_clockwise"), future=payload.get("future"),
                           cancelled=cancelled)
        if reason := equity_reason(state):
            raise ValueError(reason)
        return equity(state["hole"] or [], state["board"], payload["ranges"],
                      samples=payload["samples"], seed=payload["seed"], cancelled=cancelled)
    if kind == 'check':
        # Informational only: this build never calls updater.install, so the
        # packaged Tk release and its assets are left untouched.
        release = updater.check(ENGINE_VERSION)
        return {'tag': release['tag_name']} if release else None
    if kind == 'database':
        return databases.command(payload, report=report, lease_timeout=.35)
    with databases.session(lease_timeout=.35) as manager, closing(manager.connect(archive_id,migrate=False)) as c:
        if kind != 'status':
            prepare(c, report)
        if kind != 'import':
            cancellable_query(c, cancelled)
        if kind == 'status':
            # Reported before any recalculation so the UI can show pending work.
            return dict(overview(c), database=manager.get(archive_id)['name'],database_id=manager.get(archive_id)['id'])
        if kind == 'leak':
            from leak_tracker import command
            c.execute('BEGIN')
            return command(c,manager.db,manager.get(archive_id),payload,cache=archive_cache,cancelled=cancelled)
        if kind == 'import':
            databases.summary.cache_clear()
            # store.import_paths recalculates first and reports isolated per-file errors.
            if import_context is not None:
                db=manager.get(archive_id)
                import_context.update(path=db['path'],name=db['name'])
            substantial=import_context is not None and sum(Path(p).stat().st_size for p in payload if Path(p).is_file())>=256*1024
            return store.import_paths(c,payload,progress=report,detailed=audit_import,
                                      batch_size=64,workers=3 if substantial else 1,cancelled=import_cancel)
        if kind == 'replay':
            from hand_replay import load_replay
            cancellable_query(c, cancelled)
            c.execute('BEGIN')
            return load_replay(c, payload)
        if archive_cache is not None and kind in ('explore','report','night_stat_detail') and not payload.get('raw') and not payload.get('financial') and not payload.get('sessions') and not payload.get('session_detail'):
            from performance_indexes import ensure
            ensure(c, minimum=8192)
            if cancelled():
                raise RuntimeError("Cancelled")
        c.execute('BEGIN')
        def read():
            if kind == 'night_stat_detail':
                from night_stats import detail
                return detail(c, payload)
            if kind == 'night_activity':
                from night_stats import activity
                return activity(c, payload)
            if kind in ('night_candidates', 'night_context', 'night_table', 'night_model'):
                from night_archive import route
                return route(c, kind, payload, database_id=manager.get(archive_id)["id"])
            if kind == 'explore':
                from explorer import explore
                return explore(c, payload)
            filters = {k:v for k,v in payload.items() if k not in ('ui_shell','shell_lite')}
            return dict(snapshot(c, filters, ui_shell=payload.get('ui_shell') is True,
                                 shell_lite=payload.get('shell_lite') is True),database=manager.get(archive_id)['name'],database_id=manager.get(archive_id)['id'])

        if archive_cache is not None and (kind in ('night_stat_detail','report') or
                kind=='explore' and not payload.get('raw') and (not payload.get('transitions') or payload.get('transitions_summary'))):
            # Real path plus connection-observed revision; never share snapshots across bases.
            return archive_cache.get(manager.get(archive_id)['path'],kind,payload,read,cancelled)
        return read()



PREVIEW_COMMANDS={'status','report','explore','replay','night_stat_detail','night_activity'}

def read_import_snapshot(context,kind,payload,cancelled=lambda:False):
    """Pinned active database; SQLite read transaction sees committed batches only."""
    import sqlite3
    if kind not in PREVIEW_COMMANDS or not context.get('path'):
        raise RuntimeError("Import is preparing the archive")
    with closing(sqlite3.connect(databases.uri(context['path']),uri=True,timeout=.3)) as c:
        from line_filters import register
        from stack_analytics import register as register_stack
        register(c)
        register_stack(c)
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA query_only=ON')
        cancellable_query(c,cancelled)
        c.execute('BEGIN')
        if store.needs_reanalysis(c) and kind!='status':
            raise RuntimeError("Import is rebuilding analysis")
        if kind=='status':return dict(overview(c),database=context['name'])
        if kind=='report':
            filters={k:v for k,v in payload.items() if k not in ('ui_shell','shell_lite')}
            return dict(snapshot(c,filters,ui_shell=payload.get('ui_shell') is True,
                                 shell_lite=payload.get('shell_lite') is True),database=context['name'])
        if kind=='explore':
            from explorer import explore
            return explore(c,payload)
        if kind=='replay':
            from hand_replay import load_replay
            return load_replay(c,payload)
        from night_stats import detail,activity
        return (detail if kind=='night_stat_detail' else activity)(c,payload)


def asset():
    packaged = getattr(sys, 'frozen', False)
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)) / (
        'index.html' if packaged else 'dist/index.html')


def main(smoke=None, soak=None, update_token=None, integration=None):
    from PySide6.QtCore import QObject, Signal, Slot, QUrl, QTimer, Qt
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineScript, QWebEngineProfile
    from PySide6.QtWebChannel import QWebChannel

    def smoke_trace(stage):
        if smoke:
            with open(smoke[0]+'.trace','a',encoding='utf-8') as f:
                print(stage,file=f)
    smoke_trace('entry')
    source = asset()
    if not source.exists():
        raise SystemExit('UI build not found: run "npm ci && npm run build" first')
    app = QApplication(sys.argv)
    smoke_trace("QApplication")
    from ui_install import area_for, assert_idle, copy_atomic, pending_launch, prune, write_json
    from ui_updates import UpdateError
    from update_controller import Controller
    executable = Path(sys.executable).absolute() if os.name == 'nt' and getattr(sys, 'frozen', False) and not (smoke or soak) else None
    probation = None
    if executable:
        try:
            probation = pending_launch(executable, update_token)
        except (OSError,UpdateError) as exc:
            if str(exc) != 'busy':
                QMessageBox.warning(None, 'MBR Tracker', 'Не удалось восстановить обновление. Используйте предыдущую сборку. / Update recovery failed. Use the previous build.')
            return 2
        if probation == 'recovering':
            return 0
        if probation is not None and probation['new'] != UI_VERSION:
            return 3
    elif update_token:
        return 3
    updater_ui = Controller(UI_VERSION, executable, store.db_path().with_name("update-network-diagnostic.json") if "-test." in UI_VERSION else None)
    if executable and not probation:
        try:
            prune(area_for(executable))
        except OSError:
            pass
    try:
        lock = databases.instance_lock()
    except RuntimeError as error:
        QMessageBox.warning(None, 'MBR Tracker', str(error))
        return
    # Stable path and a disk-backed profile keep existing Qt UI preferences
    # across different PyInstaller extraction directories and EXE rollbacks.
    profile_root=store.db_path().parent/'qt-ui'
    if smoke or soak:
        # Keep the existing wide regression in an ephemeral profile. The
        # packaged update test separately starts two normal persistent profiles.
        shell=source
        web_profile=QWebEngineProfile.defaultProfile()
    else:
        profile_root.mkdir(exist_ok=True)
        shell=profile_root/'index.html'
        copy_atomic(source,shell)
        web_profile=QWebEngineProfile('MBRTrackerUI',app)
        web_profile.setPersistentStoragePath(str(profile_root/'storage'))
        web_profile.setCachePath(str(profile_root/'cache'))
    smoke_trace("profile and instance lock ready")
    if smoke:
        from qt_smoke import exercise, seed_recovery
        try:
            retained = seed_recovery(smoke[1])
        except BaseException:
            lock.close()
            raise
    from diagnostics import Diagnostics
    from night_math import MODEL
    import threading
    diagnostics = Diagnostics(store.db_path().with_name('diagnostics'), UI_VERSION, MODEL)
    diagnostics.record(command='app', status='startup')
    old_hook, old_thread_hook = sys.excepthook, threading.excepthook

    def app_error(kind, error, traceback):
        diagnostics.record(command='app', status='uncaught')
        old_hook(kind, error, traceback)

    def thread_error(args):
        diagnostics.record(command='app', status='uncaught')
        old_thread_hook(args)

    sys.excepthook, threading.excepthook = app_error, thread_error
    from archive_cache import ArchiveCache
    archive_cache=ArchiveCache()
    normal = Lane(12, "mbr-database")
    analysis = Lane(8, "mbr-analysis")
    preview = Lane(4, "mbr-import-read")
    import_context={}
    deferred_preview={}
    import_cancel=threading.Event()

    replay_windows = {}
    class Window(QWebEngineView):
        def closeEvent(self, event):
            smoke_trace(f'window close request writes={normal.metrics()["writes"]} installing={bridge.installing}')
            if bridge.installing and not bridge.restart_requested:
                event.ignore()
            elif normal.metrics()["writes"]:
                event.ignore()
                QMessageBox.information(self, "MBR Tracker", bridge.text(
                    "A database operation is still running. Close again once it has finished.",
                    "Операция с базой ещё выполняется. Дождитесь её завершения и снова закройте окно."))
            else:
                for child in list(replay_windows.values()):
                    child.close()
                super().closeEvent(event)

    window = Window()
    url = QUrl.fromLocalFile(str(shell))
    url.setFragment('desktop')

    class Page(QWebEnginePage):
        def acceptNavigationRequest(self, target, navigation, main_frame):
            return target == getattr(self, "allowed_url", url)

    class Bridge(QObject):
        result = Signal(str)
        progress = Signal(str)
        update_finished = Signal(bool)
        healthy = Signal()
        import_finished = Signal(int,object,object)
        importing = False
        installing = False
        restart_requested = False
        language = 'ru'

        def text(self, english, russian):
            return russian if self.language == 'ru' else english

        @Slot(str)
        def send(self, message):
            self.dispatch(message)

        def dispatch(self, message, owner=None, archive_id=None):
            key = None
            try:
                if len(message) > 1024 * 1024:
                    raise ValueError("Request is too large")
                key, kind, payload = json.loads(message)
                if type(key) is not int or not isinstance(kind, str):
                    raise ValueError("Invalid request")
                if payload is None:
                    payload = {}
                if not isinstance(payload, dict) and not (kind == 'replay' and isinstance(payload, str)):
                    raise ValueError("Invalid request payload")
                if kind == 'open_replay_window' and owner is None:
                    if self.installing: raise Rejected('An update is being installed.')
                    open_replay(payload)
                    self.reply(key, True)
                    return
                if kind == 'ui_locale':
                    language = payload.get('language')
                    if language in ('ru', 'en'):
                        self.language = language
                    self.reply(key, True)
                    return
                if kind == 'cancel_request':
                    target = payload.get("request")
                    found = type(target) is int and (deferred_preview.pop(target,None) is not None or normal.cancel(key=target) or analysis.cancel(key=target) or preview.cancel(key=target))
                    self.reply(key, found)
                    return
                if kind == 'night_cancel':
                    token = payload.get("token")
                    self.reply(key, isinstance(token, str) and analysis.cancel(tag=token))
                    return
                if kind=='import_cancel':
                    if self.importing:import_cancel.set()
                    self.reply(key,self.importing)
                    return
                if kind == 'ui_update':
                    self.update(key, payload.get("action"))
                    return
                # A child which has not passed startup must not write user data.
                if self.installing:
                    raise Rejected(self.text("An update is being installed.", "Сейчас устанавливается обновление."))
                if probation and kind!='status' and (area_for(executable)/'pending.json').exists():
                    if mutates(kind,payload) or kind=='night_bulk':
                        raise Rejected(self.text("An update is being installed.", "Сейчас устанавливается обновление."))
                    QTimer.singleShot(180,lambda: self.dispatch(message,owner,archive_id) if owner is None or owner.serial in replay_windows else None)
                    return
                if kind not in COMMANDS and kind != 'diagnostics':
                    raise ValueError("Unknown command")
                if self.importing:
                    if owner is not None: raise Rejected(self.text('Unavailable during import.','Недоступно во время импорта.'))
                    if kind not in PREVIEW_COMMANDS:
                        raise Rejected(self.text("Unavailable during import.","Недоступно во время импорта."))
                    if not import_context.get('path'):
                        if len(deferred_preview)>=12:
                            raise Rejected(self.text("Import is preparing the archive.","Импорт подготавливает архив."))
                        deferred_preview[key]=message
                        def retry():
                            pending=deferred_preview.pop(key,None)
                            if pending is not None:self.send(pending)
                        QTimer.singleShot(100,retry)
                        return
                    context=dict(import_context)
                    preview.submit(key, lambda cancelled:read_import_snapshot(context,kind,payload,cancelled),
                                   lambda value,error,*_:self.reply(key,value,error))
                    return
                self.admit(key, kind, payload, owner, archive_id)
            except (ValueError, TypeError, Rejected) as exc:
                if type(key) is int:
                    self.reply(key, error=str(exc))

        def update(self, key, action):
            if action == 'status':
                self.reply(key, updater_ui.snapshot())
                return
            if probation and (area_for(executable)/'pending.json').exists():
                self.reply(key, {"error":"busy"})
                return
            try:
                if action == 'check':
                    updater_ui.check()
                elif action == 'download':
                    updater_ui.download()
                elif action in ('install','rollback'):
                    if self.importing:raise UpdateError('busy')
                    assert_idle(normal.metrics(),analysis.metrics(),preview.metrics())
                    state=updater_ui.snapshot()
                    version=state['rollback'] if action=='rollback' else state['available']
                    if not version or (action=='install' and state['state']!='ready'):
                        raise UpdateError("not_ready")
                    prompt=self.text(
                        f"Install {version} and restart? Databases and settings will be kept.",
                        f"Установить {version} и перезапустить приложение? Базы и настройки сохранятся.")
                    box=QMessageBox.StandardButton
                    if QMessageBox.question(window,"MBR Tracker",prompt,box.Yes|box.No,box.No)!=box.Yes:
                        self.reply(key,updater_ui.snapshot())
                        return
                    assert_idle(normal.metrics(),analysis.metrics(),preview.metrics())
                    self.installing=True
                    try:
                        updater_ui.install(action=='rollback',self.update_finished.emit)
                    except UpdateError:
                        self.installing=False
                        raise
                else:
                    raise UpdateError("metadata")
            except UpdateError as exc:
                self.reply(key,{"error":str(exc)})
                return
            self.reply(key,updater_ui.snapshot())

        @Slot(bool)
        def finish_update(self,ready):
            if ready:
                self.restart_requested=True
                QTimer.singleShot(100,app.quit)
            else:
                self.installing=False

        def reply(self, key, value=None, error=None):
            if soak:
                from time import perf_counter, time_ns
                began = perf_counter()
            try:
                envelope = json.dumps([key, value, error], allow_nan=False, default=str)
            except (ValueError, TypeError, RecursionError):
                envelope = json.dumps([key, None, "Could not encode the operation result"])
            if soak:
                soak.serialize((perf_counter()-began)*1000, len(envelope.encode()))
                envelope = envelope[:-1]+","+str(time_ns()//1000000)+"]"
            self.result.emit(envelope)

        @Slot(int,object,object)
        def finish_import(self,key,result,error):
            preview.cancel(all_reads=True)
            self.importing=False
            import_context.clear()
            self.reply(key,result,error)

        def admit(self, key, kind, payload, owner=None, archive_id=None):
            tag = None
            if kind in ('night_equity', 'night_analyze', 'night_review', 'night_bulk', 'range_lab_equity', 'range_lab_rank'):
                tag = payload.get("token")
                if not isinstance(tag, str) or not 1 <= len(tag) <= 100:
                    raise ValueError("Invalid analysis request token")

            if kind in ('range_library','strategy_lab') and payload.get('action') in ('import_file','export_file'):
                save=payload['action']=='export_file'
                payload.pop('path',None)
                choose=QFileDialog.getSaveFileName if save else QFileDialog.getOpenFileName
                title=self.text('Export range library','Экспорт диапазонов') if save else self.text('Import ranges','Импорт диапазонов')
                filename=('StrategyLibrary.json' if kind=='strategy_lab' else 'RangeLibrary.json') if save else ''
                path,_=choose(owner or window,title,filename,'Strategy (*.json)' if kind=='strategy_lab' else 'Range library (*.json *.txt)' if not save else 'Range library (*.json)')
                if not path:
                    self.reply(key,'cancelled');return
                payload['path']=path
            action = payload.get('action') if kind == 'database' else None
            if kind == 'import':
                if smoke or soak:
                    payload = [smoke[1] if smoke else soak.fixture]
                else:
                    payload, _ = QFileDialog.getOpenFileNames(
                        window, self.text('Import PokerCraft', 'Импорт из PokerCraft'), '',
                        'PokerCraft (*.txt *.zip *.TXT *.ZIP)')
                if not payload:
                    self.reply(key)
                    return

            if kind == 'diagnostics':
                path, _ = QFileDialog.getSaveFileName(window, self.text('Export local diagnostics', 'Экспорт локальной диагностики'),
                                                      'MBR-diagnostics.json', 'JSON (*.json)')
                if not path:
                    self.reply(key, 'cancelled')
                    return
            else:
                path = None

            if action == 'classify_copy':
                # Files are selected by the user, never arbitrary paths sent by the renderer.
                payload.pop('summaries', None)
                if payload.get('with_summaries') is True:
                    selected_summaries, _ = QFileDialog.getOpenFileNames(
                        window, self.text('Select original PokerCraft tournament summaries',
                                          'Выберите оригинальные итоги турниров PokerCraft'),
                        '', 'PokerCraft (*.txt *.zip *.TXT *.ZIP)')
                    if not selected_summaries:
                        self.reply(key, 'cancelled')
                        return
                    payload['summaries'] = selected_summaries

            if action in ('backup', 'open', 'restore'):
                save = action == 'backup'
                choose = QFileDialog.getSaveFileName if save else QFileDialog.getOpenFileName
                title = self.text('Choose a new backup filename', 'Имя файла резервной копии') if save else (
                    self.text('Restore MBR database', 'Восстановление базы MBR') if action == 'restore' else
                    self.text('Open MBR database', 'Открытие базы MBR'))
                path, _ = choose(window, title, '', self.text(
                    'SQLite (*.sqlite3 *.sqlite *.db);;All files (*)',
                    'SQLite (*.sqlite3 *.sqlite *.db);;Все файлы (*)'))
                if not path:
                    self.reply(key, 'cancelled')
                    return
                payload['path'] = path

            if action in ('switch', 'open', 'create', 'restore'):
                normal.cancel(all_reads=True)
                analysis.cancel(all_reads=True)

            def emit(event):
                self.progress.emit(json.dumps(event, allow_nan=False, default=str))

            def finished(result, error, queued, elapsed):
                if probation and kind=='status' and error is None:
                    # Signals from the worker enter Qt in the main thread.
                    self.healthy.emit()
                diagnostics.record(command=kind, request=key, error=error,
                                   queued=queued, backend=elapsed, result=result)
                if soak:
                    soak.response(kind, error, queued, elapsed)
                if kind=='import':
                    self.import_finished.emit(key,result,error)
                else:self.reply(key, result, error)

            if kind=='import':
                self.importing=True
                import_context.clear()
                import_cancel.clear()
                analysis.cancel(all_reads=True)
            try:
                (analysis if tag is not None else normal).submit(
                key, lambda cancelled: export_diagnostics(path,diagnostics) if kind == 'diagnostics'
                else run(kind, payload, emit, cancelled, audit_import=kind=='import',
                         archive_cache=archive_cache if tag is None else None,
                         import_context=import_context if kind=='import' else None,
                         import_cancel=import_cancel.is_set, archive_id=archive_id), finished,
                mutates=kind == 'diagnostics' or mutates(kind, payload), tag=tag)
            except Rejected:
                if kind=='import':self.importing=False
                raise


    page = Page(web_profile,window)
    window.setPage(page)
    bridge = Bridge()
    bridge.update_finished.connect(bridge.finish_update)
    bridge.import_finished.connect(bridge.finish_import)
    if probation:
        def mark_ready():
            if not bridge.installing:
                # The renderer called the real backend and received valid local
                # metadata. This cannot be emitted by a failed WebEngine start.
                work=area_for(executable)
                write_json(work/f"ready-{update_token}.json",{"version":UI_VERSION,"token":update_token})
        bridge.healthy.connect(mark_ready)

    # Each window has its own WebChannel and client request space. The delegates
    # translate request IDs into negative process-wide IDs; main uses positive IDs.
    # Shared writer/analysis lanes and updater retain one application-wide guard.
    from itertools import count
    window_ids = count(1)
    child_requests = count(-1, -1)

    class ReplayBridge(QObject):
        result = Signal(str)
        progress = Signal(str)

        def __init__(self, view, archive_id):
            super().__init__(view)
            self.view, self.archive_id = view, archive_id
            self.pending = {}
            self.local = {}
            self.writes = set()
            bridge.result.connect(self.receive)

        @Slot(str)
        def receive(self, message):
            reply = json.loads(message)
            self.writes.discard(reply[0])
            request = self.pending.pop(reply[0], None)
            if request is not None:
                self.local.pop(request, None)
                reply[0] = request
                self.result.emit(json.dumps(reply, ensure_ascii=False))

        @Slot(str)
        def send(self, message):
            key = None
            try:
                if len(message) > 1024 * 1024:
                    raise ValueError('Request is too large')
                key, kind, payload = json.loads(message)
                if type(key) is not int or key <= 0 or key in self.local:
                    raise ValueError('Invalid request ID')
                if kind == 'close_replay_window':
                    QTimer.singleShot(0,self.view.close)
                    return
                if kind == 'ui_locale':
                    return
                if kind not in {'cancel_request','night_cancel','replay','explore','night_bulk_page','night_candidates','night_context','night_model','night_equity','night_analyze','night_range','range_lab','range_lab_rank','range_lab_equity','range_library'}:
                    raise ValueError('Unavailable in replay window')
                if kind == 'cancel_request':
                    payload = {'request':self.local.get((payload or {}).get('request'), 0)}
                if kind in {'night_cancel','night_equity','night_analyze','range_lab_equity','range_lab_rank'} and isinstance(payload,dict) and isinstance(payload.get('token'),str):
                    payload={**payload,'token':str(self.view.serial)+':'+payload['token']}
                remote = next(child_requests)
                self.local[key],self.pending[remote]=remote,key
                if mutates(kind,payload or {}):self.writes.add(remote)
                bridge.dispatch(json.dumps([remote,kind,payload]), self.view, self.archive_id)
            except (TypeError, ValueError) as error:
                if type(key) is int:
                    self.result.emit(json.dumps([key,None,str(error)]))

        def dispose(self):
            bridge.result.disconnect(self.receive)
            pending=list(self.pending)
            self.pending.clear()
            self.local.clear()
            self.writes.clear()
            for remote in pending:
                deferred_preview.pop(remote,None)
                normal.cancel(key=remote)
                analysis.cancel(key=remote)
                preview.cancel(key=remote)

    class ReplayWindow(QWebEngineView):
        def closeEvent(self,event):
            if normal.metrics()['writes'] and self.delegate.writes:
                event.ignore()
                QMessageBox.information(self,'MBR Tracker',bridge.text('A database operation is still running.','Операция с базой ещё выполняется.'))
                return
            self.delegate.dispose()
            replay_windows.pop(self.serial,None)
            super().closeEvent(event)

    def inject(page, code):
        script=QWebEngineScript()
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setSourceCode(code)
        page.scripts().insert(script)

    def open_replay(payload):
        if not isinstance(payload.get('id'),str) or not payload['id'].startswith('BR') or not payload['id'][2:].isdigit() or type(payload.get('databaseId')) is not int:
            raise ValueError('Invalid replay window context')
        serial=next(window_ids)
        child=ReplayWindow()
        child.serial=serial
        child.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        child.setWindowModality(Qt.WindowModality.NonModal)
        child_page=Page(web_profile,child)
        child_url=QUrl(url)
        child_url.setFragment('desktop-replay-'+str(serial))
        child_page.allowed_url=child_url
        child.setPage(child_page)
        child.delegate=ReplayBridge(child,payload['databaseId'])
        child.channel=QWebChannel(child_page)
        child.channel.registerObject('tracker',child.delegate)
        child_page.setWebChannel(child.channel)
        inject(child_page,'window.mbrReplayStart='+json.dumps(payload,ensure_ascii=True)+';')
        child.titleChanged.connect(child.setWindowTitle)
        usable=window.screen().availableGeometry()
        width,height=min(1120,usable.width()-32),min(700,usable.height()-64)
        child.setMinimumSize(min(600,width),min(420,height))
        child.resize(width,height)
        shift=28*((serial-1)%5)
        child.move(usable.x()+min(shift+12,max(0,usable.width()-width-16)),usable.y()+min(shift+32,max(0,usable.height()-height-32)))
        replay_windows[serial]=child
        child.load(child_url)
        child.show()
        child.raise_()
        child.activateWindow()

    # Existing historical single-document smoke/soak suites exercise their old
    # inline path; the separate packaged native-window gate uses normal startup.
    if not (smoke or soak or integration):
        inject(page,'window.mbrNativeReplay=true;')

    channel = QWebChannel(page)
    channel.registerObject('tracker', bridge)
    page.setWebChannel(channel)
    if smoke or soak:
        fixture_language = getattr(soak, 'language', 'en')
        language_script = QWebEngineScript()
        language_script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        language_script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        language_script.setSourceCode(
            "try { localStorage.setItem('mbr-language', " + json.dumps(fixture_language) + "); } catch (_) {}")
        page.scripts().insert(language_script)
    window.setWindowTitle('MBR Tracker %s (engine %s)' % (UI_VERSION, ENGINE_VERSION))
    # Qt reports logical available geometry (excludes the Windows taskbar).
    # Leave room for non-client borders/title bar and permit scaled laptops.
    usable = app.primaryScreen().availableGeometry()
    width, height = max(320, usable.width() - 24), max(300, usable.height() - 56)
    window.setMinimumSize(min(680, width), min(420, height))
    window.resize(min(1440, width), min(960, height))
    window.load(url)
    window.show()
    smoke_trace("window shown")
    if executable and not probation:
        def auto_check():
            try:
                if updater_ui.channel=='test':
                    updater_ui.check_if_idle()
                else:
                    updater_ui.check()
            except UpdateError:
                pass
        QTimer.singleShot(1500,auto_check)
    if smoke:
        import faulthandler
        stack_log=open(smoke[0]+'.stack','w',encoding='utf-8')
        faulthandler.dump_traceback_later(20, repeat=True, file=stack_log)
        page.loadFinished.connect(lambda ok: smoke_trace(f'loadFinished={ok}'))
        app.lastWindowClosed.connect(lambda: smoke_trace('lastWindowClosed'))
        exercise(app, window, page, smoke[0], UI_VERSION, retained, lambda: normal.metrics()["writes"])
    if soak:
        soak.start(app, window, page, bridge, normal, analysis)
    if integration:
        integration(app, page, bridge, normal)
    try:
        return app.exec()
    finally:
        if smoke:
            faulthandler.cancel_dump_traceback_later()
            stack_log.close()
        smoke_trace("event loop finished")
        updater_ui.close()
        preview.close()
        analysis.close()
        normal.close()
        archive_cache.close()
        sys.excepthook, threading.excepthook = old_hook, old_thread_hook
        diagnostics.close()
        # Explicit destruction flushes Qt's persistent localStorage before the
        # next process opens the same profile.
        from shiboken6 import delete
        if not (smoke or soak):
            for child in list(replay_windows.values()):
                child.close()
            from PySide6.QtCore import QCoreApplication, QEvent
            QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
            delete(window)
            delete(web_profile)
        lock.close()
        smoke_trace("shutdown finished")


def package_smoke(destination):
    """Packaging check only: run inside the bundled Windows process, no GUI/DB."""
    from mbr_math import icm
    from night_math import MODEL, profile
    from night_ranges import equity
    from night_analyzer import analyze as analyzer
    from night_review import review as review_engine
    from night_stats import detail as matrix

    from preflop_table import lookup, table, BOARDS, DIGEST
    import ev
    # Ensure the actual packaged resource is present and that its exact
    # counts match the exhaustive evaluator, not merely a fallback.
    import ctypes
    h=(48,49,44,45)
    counts=lookup(h)
    if table() is None or counts is None:
        raise RuntimeError("Bundled preflop table missing or invalid")
    expected=ev.library().exact_payout(2,(ctypes.c_int*4)(*h),0,(ctypes.c_int*0)(),
                                     1,(ctypes.c_int*1)(3),(ctypes.c_int*1)(2))
    if (2*counts[0]+counts[1])/BOARDS != expected:
        raise RuntimeError("Bundled preflop counts differ from native enumeration")
    rule = profile("1", {"official": "gg-eu-mbr-2026-12-19"})
    money = icm((100, 100), 1, rule["payouts"]).usd
    result = equity(["2c", "3d"], ["As", "Ks", "Qs", "Js", "Ts"], ["4c5d"])
    if (rule["mean"] != .945 or money != (3.5, 3.5) or result["equity"] != .5
            or not all(callable(f) for f in (analyzer, review_engine, matrix))):
        raise RuntimeError("Bundled math, native evaluator or rules failed the package smoke")
    Path(destination).write_text(json.dumps(dict(version=UI_VERSION, model=MODEL,
                                               native_equity=result["equity"], preflop_digest=DIGEST, preflop_counts=counts, icm=money,
                                               rules=rule["id"], bundled=bool(getattr(sys,"frozen",False)))),
                                 encoding="utf-8")


def cli():
    if len(sys.argv)==2 and sys.argv[1] in ('--ui-update-helper','--ui-update-recover'):
        from ui_install import helper_main
        return helper_main(sys.argv[1]=='--ui-update-recover')
    if len(sys.argv)==3 and sys.argv[1]=='--ui-update-health':
        return main(update_token=sys.argv[2])
    if len(sys.argv)==4 and sys.argv[1]=='--qt-layout-smoke':
        if os.environ.get('MBR_LAYOUT_ALPHA25'):
            from alpha25_qt_smoke import Layout
        else:
            from ui_layout_smoke import Layout
        result=str(Path(sys.argv[2]).resolve())
        fixture=str(Path(sys.argv[3]).resolve(strict=True))
        with TemporaryDirectory(prefix='mbr-layout-isolated-',ignore_cleanup_errors=True) as isolated:
            os.environ['LOCALAPPDATA']=isolated
            counts, errors = run("import", [fixture])
            expected = 15 if os.environ.get("MBR_LAYOUT_ALPHA25") else 12 if os.environ.get("MBR_LAYOUT_ALPHA242") else 5
            if errors or sum(counts.values()) != expected:
                raise RuntimeError("Layout fixture import failed")
            if os.environ.get("MBR_LAYOUT_ALPHA24"):
                # Isolated QA only: simulate legacy numeric EV absence while
                # retaining the known actual result. Never modify a user DB.
                with databases.session() as manager, closing(manager.connect()) as conn, conn:
                    conn.execute("UPDATE hands SET ev=NULL WHERE id='BR2'")
            return main(soak=Layout(result))
    if len(sys.argv)==4 and sys.argv[1]=='--qt-import-smoke':
        from import_qt_smoke import exercise
        result=str(Path(sys.argv[2]).resolve())
        fixture=str(Path(sys.argv[3]).resolve(strict=True))
        with TemporaryDirectory(prefix='mbr-import-isolated-',ignore_cleanup_errors=True) as isolated:
            os.environ['LOCALAPPDATA']=isolated
            return main(integration=exercise(result,fixture))
    if len(sys.argv) == 3 and sys.argv[1] == "--package-smoke":
        package_smoke(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == '--qt-smoke':
        result=str(Path(sys.argv[2]).resolve())
        try:
            with TemporaryDirectory(prefix='mbr-qt-isolated-',ignore_cleanup_errors=True) as isolated:
                os.environ['LOCALAPPDATA'] = isolated
                return main((result,str(Path(sys.argv[3]).resolve())))
        except Exception:
            import traceback
            with open(result+'.trace','a',encoding='utf-8') as report:
                traceback.print_exc(file=report)
            return 2
    else:
        return main()


if __name__ == '__main__':
    # The manual Windows test build must never auto-open the regular catalogue.
    if getattr(sys, 'frozen', False) and os.name == 'nt' and '-test.' in UI_VERSION:
        from test_channel_profile import configure
        try:
            configure()
        except (RuntimeError, OSError, UnicodeError) as error:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, str(error), 'MBR Tracker — test profile', 0x10)
            sys.exit(2)
    elif getattr(sys, 'frozen', False) and os.name == 'nt' and '-ux.' in UI_VERSION:
        os.environ['LOCALAPPDATA'] = str(Path(os.environ['LOCALAPPDATA']) / ('MBRTrackerRangeLab' if 'range-lab' in UI_VERSION or 'strategy-lab' in UI_VERSION or 'integrated-labs' in UI_VERSION else 'MBRTrackerUX'))
    sys.exit(cli())

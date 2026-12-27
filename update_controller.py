"""Small thread-safe update state machine, independent of the database workers."""
from pathlib import Path
import threading
import shutil
from datetime import datetime, timezone

import ui_install as install
import ui_updates as updates


class Controller:
    def __init__(self,current,exe=None,diagnostic_path=None):
        self.current=current
        self.channel=updates.channel_for(current)
        self.exe=Path(exe).absolute() if exe else None
        self.directory=install.area_for(self.exe) if self.exe else None
        self._lock=threading.RLock()
        self.stopped=threading.Event()
        self.release=None
        self.downloaded=None
        self.status="idle"
        self.error=""
        self.diagnostic=None
        self.diagnostic_path=Path(diagnostic_path) if diagnostic_path else None
        self.progress={"received":0,"total":0}

    def snapshot(self):
        with self._lock:
            backup=install.read_json(self.directory/"previous.json") if self.directory else {}
            result=install.read_json(self.directory/"result.json") if self.directory else {}
            return {"current":self.current,"channel":{"alpha":"Alpha","test":"Test"}.get(self.channel,"Manual"),
                    "enabled":self.exe is not None and self.channel is not None,
                    "available":self.release.version if self.release else None,
                    "notes":self.release.notes if self.release else "",
                    "state":self.status,"error":self.error,"diagnostic":self.diagnostic,**self.progress,
                    "rollback":backup.get("version") if self.channel and updates.key(backup.get("version"),self.channel) else None,
                    "last":result.get("state")}

    def _begin(self,status,operation):
        with self._lock:
            if not self.channel:
                raise updates.UpdateError("manual_channel")
            if not self.exe:
                raise updates.UpdateError("disabled")
            if self.status in ("checking","downloading","installing"):
                raise updates.UpdateError("busy")
            self.status=status
            self.error=""
            self.diagnostic=None

        def run():
            try:
                operation()
            except (updates.UpdateError,OSError) as exc:
                with self._lock:
                    self.status="error"
                    self.error=str(exc) if isinstance(exc,updates.UpdateError) else "permission"
                    if self.channel=="test":
                        self.diagnostic=getattr(exc,"detail",None) or {"phase":status,"kind":self.error}
                        if self.diagnostic_path:
                            try:
                                install.write_json(self.diagnostic_path,{"utc":datetime.now(timezone.utc).isoformat(),"version":self.current,"error":self.error,**self.diagnostic})
                            except OSError:
                                pass
        threading.Thread(target=run,name="mbr-update",daemon=True).start()

    def check_if_idle(self):
        # The delayed startup check must never restart a manually initiated
        # check or replace a release that the user is about to download.
        with self._lock:
            if self.status!="idle":
                return False
            self.check()
            return True

    def check(self):
        def run():
            try:
                release=updates.check_test_channel(self.current) if self.channel=="test" else updates.check(self.current,channel=self.channel)
            except Exception:
                with self._lock:
                    self.release=self.downloaded=None
                raise
            with self._lock:
                self.downloaded=None
                self.release=release
                self.status="available" if release else "current"

        self._begin("checking",run)

    def download(self):
        if not self.channel:
            raise updates.UpdateError("manual_channel")
        with self._lock:
            release=self.release
            if release is None:
                raise updates.UpdateError("metadata")
            self.progress={"received":0,"total":release.size}

        def emit(progress):
            with self._lock:
                self.progress=progress

        def run():
            if shutil.disk_usage(self.exe.parent).free < release.size+2*self.exe.stat().st_size+32*1024**2:
                raise updates.UpdateError("space")
            downloaded=updates.download(release,self.directory,emit,cancelled=self.stopped.is_set,channel=self.channel)
            with self._lock:
                self.downloaded=downloaded
                self.status="ready"

        self._begin("downloading",run)

    def install(self,rollback,completed):
        """Database admission is already closed by the Qt thread."""
        def run():
            prepared=False
            try:
                if rollback:
                    previous=install.read_json(self.directory/"previous.json")
                    version=previous.get("version")
                    digest=previous.get("sha")
                    prior=self.directory/"previous.exe"
                    if not updates.key(version,self.channel) or not prior.is_file() or updates.file_digest(prior)!=digest:
                        raise updates.UpdateError("integrity")
                    download=self.directory/"rollback-candidate.exe"
                    if shutil.disk_usage(self.directory).free<prior.stat().st_size+32*1024**2:
                        raise updates.UpdateError("space")
                    install.copy_atomic(prior,download)
                else:
                    with self._lock:
                        if not self.downloaded or not self.release:
                            raise updates.UpdateError("not_ready")
                        version,digest,download=self.release.version,self.release.digest,self.downloaded
                helper=install.prepare(self.exe,download,self.current,version,digest)
                prepared=True
                install.start(helper,"--ui-update-helper")
            except (updates.UpdateError,OSError) as exc:
                if prepared:
                    try:
                        install.recover(self.directory)
                    except (updates.UpdateError,OSError):
                        pass
                completed(False)
                raise exc
            completed(True)
        self._begin("installing",run)

    def close(self):
        self.stopped.set()

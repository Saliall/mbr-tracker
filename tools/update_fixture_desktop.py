"""CI-only packaged predecessor. Production packaging never imports this file."""
if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()

from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import time

import desktop
import ui_updates as u

payload=Path(os.environ["MBR_TEST_UPDATE_EXE"])
advertised=os.environ.get("MBR_TEST_UPDATE_VERSION","0.3.0-alpha.12")
verdict=os.environ.get("MBR_TEST_UPDATE_MODE","normal")
desktop.UI_VERSION=os.environ.get("MBR_TEST_FUTURE_VERSION","0.3.0-alpha.14") if verdict=="manual-rollback" else os.environ.get("MBR_TEST_BASE_VERSION","0.3.0-alpha.12")

def fixture_check(_):
    if verdict=="offline":
        raise u.UpdateError("network")
    if verdict in ("current","manual-rollback"):
        return None
    return u.Release(advertised,"Packaged Windows update fixture",payload.stat().st_size,
                     u.file_digest(payload),f"https://github.com/{u.REPO}/releases/download/{u.PREFIX}{advertised}/{u.EXE}")

def fixture_download(release,path,emit,*,cancelled):
    real=original
    if verdict=="corrupt":
        release=replace(release,digest="0"*64)
    if verdict=="interrupted":
        opener=lambda _: payload.open("rb")
        return real(release,path,emit,opener=opener,cancelled=lambda:True)
    return real(release,path,emit,opener=lambda _: payload.open("rb"),cancelled=cancelled)

original=u.download
u.check=fixture_check
u.download=fixture_download
oldmain=desktop.main

def hook(app,page,bridge,normal):
    # Expose only in this test build. The real Bridge admission/confirmation/
    # drain code and the real native EXE replacement are otherwise unchanged.
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.question=lambda *_args:QMessageBox.StandardButton.Yes
    if verdict=="busy":
        def record(sig):
            request,value,error=json.loads(sig)
            if request==9876:
                Path(os.environ["MBR_TEST_BUSY_RESULT"]).write_text(json.dumps(value),encoding="utf-8")
        bridge.result.connect(record)
        from PySide6.QtWidgets import QFileDialog
        testfile=Path(os.environ["MBR_TEST_BUSY_RESULT"]).parent/"test.txt"
        QFileDialog.getOpenFileNames=lambda *_:([str(testfile)],"")
        run_import=desktop.run
        def delayed_import(kind,*args,**kwargs):
            if kind=="import":
                time.sleep(8)
            return run_import(kind,*args,**kwargs)
        desktop.run=delayed_import
        bridge.send(json.dumps([8765,"import",{}]))
        QTimer.singleShot(1000,lambda:bridge.send(json.dumps([9876,"ui_update",{"action":"install"}])))

def with_fixture(*args,**kwargs):
    return oldmain(*args,**kwargs,integration=hook)

desktop.main=with_fixture
if __name__=="__main__":
    sys.exit(desktop.cli())

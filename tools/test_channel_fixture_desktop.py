"""CI-only test-channel predecessor. Production packaging never imports this file."""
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
desktop.UI_VERSION=os.environ["MBR_TEST_FUTURE_VERSION"] if verdict=="manual-rollback" else os.environ["MBR_TEST_BASE_VERSION"]

def fixture_check(_, *, channel):
    assert channel == 'test'
    if verdict=="offline":
        raise u.UpdateError("network")
    if verdict in ("current","manual-rollback"):
        return None
    return u.Release(advertised,"Packaged Windows update fixture",payload.stat().st_size,
                     u.file_digest(payload),u.asset_url(advertised,channel))

def fixture_download(release,path,emit,*,cancelled,channel):
    assert channel == 'test'
    real=original
    if verdict=="corrupt":
        release=replace(release,digest="0"*64)
    if verdict=="interrupted":
        opener=lambda _: payload.open("rb")
        return real(release,path,emit,opener=opener,cancelled=lambda:True,channel=channel)
    return real(release,path,emit,opener=lambda _: payload.open("rb"),cancelled=cancelled,channel=channel)

original=u.download
u.check=fixture_check
u.check_test_channel=lambda current: fixture_check(current,channel="test")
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
        # Do not start a hidden import before the main UI's initial report.
        # That races startup and Settings fails to mount, unrelated to the
        # installer busy guard. Wait for the real Settings surface first.
        def when_ready(ready):
            if not ready:
                QTimer.singleShot(100,probe)
                return
            bridge.send(json.dumps([8765,"import",{}]))
            QTimer.singleShot(1000,lambda:bridge.send(json.dumps([9876,"ui_update",{"action":"install"}])))
        def probe():
            page.runJavaScript("!!document.querySelector('.update-settings')",when_ready)
        QTimer.singleShot(100,probe)

def with_fixture(*args,**kwargs):
    return oldmain(*args,**kwargs,integration=hook)

desktop.main=with_fixture
if __name__=="__main__":
    from test_channel_profile import configure
    configure()
    sys.exit(desktop.cli())

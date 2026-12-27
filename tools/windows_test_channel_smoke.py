"""Exercise the actual packaged UI, using a local deterministic release fixture."""
from contextlib import contextmanager, closing
import json
import os
from pathlib import Path
from shutil import copy2
import socket
import sqlite3
import subprocess
import sys
import time
from urllib.request import urlopen

from websocket import WebSocketException, create_connection

import store
from tests.fixtures import walk
from ui_install import area_for, write_json
from ui_updates import file_digest
from desktop import UI_VERSION

# Fixture represents immediately prior test-channel version; the candidate is unmodified production EXE.
PREFIX, serial = UI_VERSION.rsplit('.',1)
PREVIOUS=f'{PREFIX}.{int(serial)-1}'
FUTURE=f'{PREFIX}.{int(serial)+1}'
assert PREFIX.endswith('-test') and int(serial)>1


def db_snapshot(conn):
    rows=[tuple(row) for row in conn.execute("SELECT id,CAST(raw AS BLOB) FROM hands ORDER BY id")]
    return rows,conn.execute("PRAGMA user_version").fetchone()[0]


def wait(fn,seconds=75):
    end=time.monotonic()+seconds
    last=None
    while time.monotonic()<end:
        try:
            v=fn()
            if v:
                return v
        except (OSError,ValueError, KeyError) as exc:
            last=type(exc).__name__
        time.sleep(.25)
    raise RuntimeError(f"Timed out: {fn!r}; last={last}")


def listeners():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        return s.getsockname()[1]


def probe(port):
    with urlopen(f"http://127.0.0.1:{port}/json/list",timeout=1) as r:
        return next((v["webSocketDebuggerUrl"] for v in json.load(r) if v.get("type")=="page"),None)


def js(port,expr):
    url=probe(port)
    if not url:
        return None
    try:
        with closing(create_connection(url,suppress_origin=True,timeout=2)) as r:
            r.send(json.dumps(dict(id=1,method="Runtime.evaluate",
                    params=dict(expression=expr,returnByValue=True))))
            while True:
                answer=json.loads(r.recv())
                if answer.get("id")==1:
                    return answer.get("result",{}).get("result",{}).get("value")
    except (OSError,ValueError,WebSocketException):
        return None


def settings(port):
    wait(lambda:js(port,"!!document.querySelector('[data-workspace=Settings]')"))
    js(port,"document.querySelector('[data-workspace=Settings]').click()")
    wait(lambda:js(port,"!!document.querySelector('.update-settings')"))


def state(port,expected):
    return wait(lambda:js(port,"document.querySelector('.update-settings')?.dataset.updateState")==expected)


def click(port,words):
    if not js(port,f"""(() => {{
      const b=[...document.querySelectorAll('.update-buttons button')].find(x=>x.textContent.includes({json.dumps(words)})&&!x.disabled);
      if(!b)return false;b.click();return true;}})()"""):
        raise RuntimeError("Update button not clickable: "+words)


def kill(proc):
    if proc.poll() is None:
        subprocess.run(["taskkill","/PID",str(proc.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
        proc.wait(timeout=15)


@contextmanager
def install_fixture(root,mode,production,predecessor,version=UI_VERSION):
    folder=root/mode
    folder.mkdir()
    target=folder/"MBR Tracker UI.exe"
    copy2(predecessor,target)
    user=folder/"User Data"
    port=listeners()
    env=dict(os.environ,LOCALAPPDATA=str(user),QTWEBENGINE_REMOTE_DEBUGGING=f"127.0.0.1:{port}",
             QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu",
             MBR_TEST_UPDATE_EXE=str(production), MBR_TEST_UPDATE_VERSION=version,MBR_TEST_UPDATE_MODE=mode,MBR_TEST_BASE_VERSION=PREVIOUS,MBR_TEST_FUTURE_VERSION=FUTURE,
             MBR_TEST_BUSY_RESULT=str(folder/"busy.json"))
    (user/"MBRTrackerRangeLab"/"MBRTracker").mkdir(parents=True)
    with closing(store.connect(user/"MBRTrackerRangeLab"/"MBRTracker"/"tracker.sqlite3")) as conn:
        fixture=folder/"test.txt"
        fixture.write_text(walk(871),encoding="utf-8")
        assert not store.import_paths(conn,[fixture])[1]
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        database_snapshot=db_snapshot(conn)
        assert len(database_snapshot[0])==1 and database_snapshot[0][0][0]=="BR871"
    if mode=="manual-rollback":
        backup=area_for(target)
        backup.mkdir()
        copy2(production,backup/"previous.exe")
        write_json(backup/"previous.json",{"version":UI_VERSION,"sha":file_digest(production)})
    app=subprocess.Popen([str(target)],env=env,cwd=folder)
    try:
        yield target,user,port,app,database_snapshot
    finally:
        try:
            js(port,"window.close()")
        except Exception:
            pass
        kill(app)


def outcome(target,expected):
    def done():
        p=area_for(target)/"result.json"
        if p.exists():
            row=json.loads(p.read_bytes())
            return row if row.get("state")==expected else None
    return wait(done,110)


def screenshot(port,path):
    import base64
    with closing(create_connection(wait(lambda:probe(port)),suppress_origin=True,timeout=4)) as r:
        r.send(json.dumps(dict(id=1,method="Page.captureScreenshot",params={"format":"png"})))
        while True:
            m=json.loads(r.recv())
            if m.get("id")==1:
                path.write_bytes(base64.b64decode(m["result"]["data"]))
                return


def actual_migration(production, legacy, root):
    """Run the exact older published EXE, then the production candidate, with
    a shared isolated profile and a persisted UI setting. Never reimport."""
    folder=root/'actual-migration'
    folder.mkdir()
    user=folder/'User Data'
    profile=user/'MBRTrackerRangeLab'/'MBRTracker'
    profile.mkdir(parents=True)
    with closing(store.connect(profile/'tracker.sqlite3')) as conn:
        fixture=folder/'fixture.txt'
        fixture.write_text(walk(871),encoding='utf-8')
        assert not store.import_paths(conn,[fixture])[1]
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        expected=db_snapshot(conn)
    port=listeners()
    env=dict(os.environ,LOCALAPPDATA=str(user),QTWEBENGINE_REMOTE_DEBUGGING=f"127.0.0.1:{port}",
             QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu")
    def close_app(proc):
        ws=wait(lambda:probe(port))
        try:
            with closing(create_connection(ws,suppress_origin=True,timeout=3)) as c:
                c.send(json.dumps(dict(id=1,method="Browser.close")))
        except Exception:
            pass
        proc.wait(timeout=45)
        assert proc.returncode==0
    before=subprocess.Popen([str(legacy)],env=env,cwd=folder)
    try:
        settings(port)
        assert js(port,"localStorage.setItem('dense','1'); localStorage.setItem('mbr-research-presets-v1','[{\\\"name\\\":\\\"migration-check\\\",\\\"filters\\\":{}}]'); true")
        close_app(before)
    finally:
        kill(before)
    after=subprocess.Popen([str(production)],env=env,cwd=folder)
    try:
        settings(port)
        assert js(port,"localStorage.getItem('dense')")=="1"
        assert "migration-check" in js(port,"localStorage.getItem('mbr-research-presets-v1')")
        with closing(sqlite3.connect(profile/'tracker.sqlite3')) as conn:
            assert db_snapshot(conn)==expected
            assert conn.execute("PRAGMA quick_check").fetchone()[0]=="ok"
        assert not (user/'MBRTracker').exists()
        screenshot(port,root/'actual-migration.png')
        close_app(after)
    finally:
        kill(after)
    print("MBR_ACTUAL_LEGACY_EXE_MIGRATION PASS",flush=True)


def main(production,predecessor,output,legacy):
    output.mkdir(parents=True,exist_ok=True)
    actual_migration(production,legacy,output)
    results={"actual_previous_exe_migration":True}
    for mode,expected in [("offline","error"),("current","current"),("busy","available"),("interrupted","available"),("corrupt","available")]:
        with install_fixture(output,mode,production,predecessor) as (exe,user,port,app,snapshot):
            settings(port)
            state(port,expected)
            if mode=="busy":
                assert wait(lambda:(exe.parent/"busy.json").exists())
                assert json.loads((exe.parent/"busy.json").read_bytes())=={"error":"busy"}
            if mode in ("interrupted","corrupt"):
                click(port,"Скачать")
                state(port,"error")
                assert not list(area_for(exe).glob("*.part"))
                assert file_digest(exe)==file_digest(predecessor)
            results[mode]=True
            print("MBR_UI_UPDATE_CASE",mode,"passed",flush=True)
    for mode,version in [("normal",UI_VERSION),("failed",FUTURE),("manual-rollback",UI_VERSION)]:
        with install_fixture(output,mode,production,predecessor,version) as (exe,user,port,app,snapshot):
            settings(port)
            state(port,"current" if mode=="manual-rollback" else "available")
            if mode=="normal":
                assert js(port,"localStorage.setItem('dense','1'); localStorage.setItem('mbr-research-presets-v1','[{\"name\":\"update-check\",\"filters\":{}}]'); true")
                screenshot(port,output/"update-settings.png")
            if mode=="manual-rollback":
                click(port,"Откатиться на")
            else:
                click(port,"Скачать")
                state(port,"ready")
                click(port,"Установить и перезапустить")
            app.wait(timeout=90)
            o=outcome(exe,"restored" if mode=="failed" else "installed")
            settings(port)
            assert file_digest(exe)==file_digest(predecessor if mode=="failed" else production)
            assert o["version"]==(PREVIOUS if mode=="failed" else UI_VERSION)
            with closing(sqlite3.connect(user/"MBRTrackerRangeLab"/"MBRTracker"/"tracker.sqlite3")) as conn:
                # Compare the bytes read from the database, not the pre-import
                # fixture string: Windows writes CRLF in the synthetic TXT.
                actual=db_snapshot(conn)
                assert actual==snapshot, "Raw database contents or schema changed after replacement"
                assert conn.execute("PRAGMA quick_check").fetchone()[0]=="ok"
            if mode=="normal":
                assert js(port,"localStorage.getItem('dense')")=="1"
                assert "update-check" in js(port,"localStorage.getItem('mbr-research-presets-v1')")
                assert (area_for(exe)/"previous.exe").is_file()
                screenshot(port,output/"update-after.png")
            # Deliberately close the installed window via its CDP browser, not
            # by process name, to leave all unrelated processes alone.
            ws=wait(lambda:probe(port))
            with closing(create_connection(ws,suppress_origin=True,timeout=3)) as c:
                c.send(json.dumps(dict(id=1,method="Browser.close")))
            results[mode]=True
            print("MBR_UI_UPDATE_CASE",mode,"passed",flush=True)
    (output/"update-smoke.json").write_text(json.dumps(results),encoding="utf-8")
    print("MBR_UI_UPDATE_SMOKE",json.dumps(results),flush=True)


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))

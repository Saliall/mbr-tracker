"""Exercise the actual packaged UI, using a local deterministic release fixture."""
from contextlib import contextmanager, closing
import json
import ctypes
import psutil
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
from tools.test_channel_data_fixture import seed, check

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
    def enter():
        return js(port,"(()=>{if(document.querySelector('.update-settings'))return true;const button=document.querySelector('[data-workspace=Settings]');if(button&&!button.disabled)button.click();return false})()")
    try:
        wait(enter)
    except RuntimeError:
        print("SETTINGS NOT MOUNTED",js(port,"document.body?.innerText.slice(0,1200)"),flush=True)
        raise


def state(port,expected):
    def read():
        observed=js(port,"document.querySelector('.update-settings')?.dataset.updateState")
        if expected=="ready" and observed=="error":
            raise RuntimeError("Download failed: "+str(js(port,"document.querySelector('.update-settings')?.innerText")))
        return observed==expected
    try:
        return wait(read)
    except RuntimeError:
        print("UPDATE STATE EXPECTED",expected,"OBSERVED",js(port,"document.querySelector('.update-settings')?.innerText"),flush=True)
        raise


def checked(port,expected):
    # The settings panel can be mounted before desktop's automatic check
    # starts; exercise the real manual check button, not a stale UI snapshot.
    def check_now():
        status=js(port,"document.querySelector('.update-settings')?.dataset.updateState")
        if status==expected:
            return True
        return js(port,"(() => {const b=document.querySelector('.update-buttons button'); if (!b || b.disabled) return false; b.click();return true;})()")
    wait(check_now)
    try:
        state(port,expected)
    except RuntimeError:
        print("UPDATE STATE EXPECTED",expected,"OBSERVED",js(port,"document.querySelector('.update-settings')?.innerText"),flush=True)
        raise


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
    runtime=folder/"runtime-temp"
    runtime.mkdir()
    port=listeners()
    env=dict(os.environ,LOCALAPPDATA=str(user),TEMP=str(runtime),TMP=str(runtime),QTWEBENGINE_REMOTE_DEBUGGING=f"127.0.0.1:{port}",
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
    if mode in ('normal','failed','manual-rollback'):
        # Replace the minimal fixture with an independently seeded profile.
        from shutil import rmtree
        rmtree(user/'MBRTrackerRangeLab')
        database_snapshot=seed(user,count=100)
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
        # Each fixture deploys a 226MB binary and expands Qt to a temporary
        # directory. Keeping all prior cases could exhaust the runner drive and
        # invalidate the real updater free-space check. Evidence lives outside.
        from shutil import rmtree,disk_usage
        print("UPDATE FIXTURE",mode,"free bytes",disk_usage(folder).free,flush=True)
        rmtree(folder,ignore_errors=True)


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


def close_windows(exe):
    """Send normal WM_CLOSE only to visible windows of this exact isolated executable."""
    wanted=os.path.normcase(str(exe.resolve()))
    def processes():
        found=[]
        for proc in psutil.process_iter(['exe']):
            if proc.info.get('exe') and os.path.normcase(proc.info['exe'])==wanted:
                found.append(proc)
        return found
    pids={p.pid for p in processes()}
    assert pids
    user32=ctypes.windll.user32
    callback_type=ctypes.WINFUNCTYPE(ctypes.c_bool,ctypes.c_void_p,ctypes.c_void_p)
    from ctypes import wintypes
    user32.GetWindowThreadProcessId.argtypes=(wintypes.HWND,ctypes.POINTER(wintypes.DWORD))
    user32.IsWindowVisible.argtypes=(wintypes.HWND,)
    user32.PostMessageW.argtypes=(wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM)
    windows=[]
    @callback_type
    def callback(hwnd,_):
        pid=wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            windows.append(hwnd)
        return True
    user32.EnumWindows(callback,0)
    assert windows
    for hwnd in windows:
        user32.PostMessageW(hwnd,0x0010,0,0)
    wait(lambda:not processes(),seconds=45)


def actual_migration(production, legacy, root):
    """Run the exact older published EXE, then the production candidate, with
    a shared isolated profile and a persisted UI setting. Never reimport."""
    folder=root/'actual-migration'
    folder.mkdir()
    user=folder/'User Data'
    profile=user/'MBRTrackerRangeLab'/'MBRTracker'
    profile.mkdir(parents=True)
    expected=seed(user, count=75000)
    port=listeners()
    env=dict(os.environ,LOCALAPPDATA=str(user),QTWEBENGINE_REMOTE_DEBUGGING=f"127.0.0.1:{port}",
             QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu")
    def close_app(proc, exe):
        close_windows(exe)
        proc.wait(timeout=45)
        assert proc.returncode==0
    before=subprocess.Popen([str(legacy)],env=env,cwd=folder)
    try:
        settings(port)
        assert js(port,"localStorage.setItem('dense','1'); localStorage.setItem('mbr-research-presets-v1','[{\\\"name\\\":\\\"migration-check\\\",\\\"filters\\\":{}}]'); true")
        close_app(before,legacy)
        check(user,'MBRTrackerRangeLab',expected)
    finally:
        kill(before)
    after=subprocess.Popen([str(production)],env=env,cwd=folder)
    try:
        settings(port)
        assert js(port,"localStorage.getItem('dense')")=="1"
        assert "migration-check" in js(port,"localStorage.getItem('mbr-research-presets-v1')")
        check(user,'MBRTrackerRangeLab',expected)
        assert not (user/'MBRTracker').exists()
        screenshot(port,root/'actual-migration.png')
        close_app(after,production)
    finally:
        kill(after)
    from shutil import rmtree
    rmtree(folder,ignore_errors=True)
    print("MBR_ACTUAL_LEGACY_EXE_MIGRATION PASS",flush=True)


def main(production,predecessor,output,legacy):
    output.mkdir(parents=True,exist_ok=True)
    actual_migration(production,legacy,output)
    results={"actual_previous_exe_migration":True}
    for mode,expected in [("offline","error"),("current","current"),("busy","available"),("interrupted","available"),("corrupt","available")]:
        with install_fixture(output,mode,production,predecessor) as (exe,user,port,app,snapshot):
            settings(port)
            checked(port,expected)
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
            checked(port,"current" if mode=="manual-rollback" else "available")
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
            check(user,'MBRTrackerRangeLab',snapshot)
            if mode=="normal":
                assert js(port,"localStorage.getItem('dense')")=="1"
                assert "update-check" in js(port,"localStorage.getItem('mbr-research-presets-v1')")
                assert (area_for(exe)/"previous.exe").is_file()
                screenshot(port,output/"update-after.png")
            close_windows(exe)
            results[mode]=True
            print("MBR_UI_UPDATE_CASE",mode,"passed",flush=True)
    (output/"update-smoke.json").write_text(json.dumps(results),encoding="utf-8")
    print("MBR_UI_UPDATE_SMOKE",json.dumps(results),flush=True)


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))

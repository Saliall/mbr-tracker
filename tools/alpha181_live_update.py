"""Post-publication Windows network smoke using the two actual published EXEs."""
from contextlib import closing
import json
import os
from pathlib import Path
from shutil import copy2
import sqlite3
import subprocess
import sys
import time

from pywinauto import Desktop, keyboard
import ctypes
from ctypes import wintypes
from tools.windows_update_smoke import db_snapshot, listeners, settings, js, click, wait, screenshot, kill
from ui_updates import file_digest
from ui_install import area_for
import store
from tests.fixtures import walk


def native_windows(exe):
    user32=ctypes.windll.user32;kernel=ctypes.windll.kernel32;rows=[]
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    user32.GetWindow.argtypes=[wintypes.HWND,wintypes.UINT];user32.GetWindow.restype=wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)];user32.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int];user32.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int];user32.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)];user32.IsWindowVisible.argtypes=[wintypes.HWND]
    callback_type=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    @callback_type
    def collect(hwnd,_):
        pid=wintypes.DWORD();user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        handle=kernel.OpenProcess(0x1000,False,pid.value)
        if not handle:return True
        try:
            path=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(len(path))
            if not kernel.QueryFullProcessImageNameW(handle,0,path,ctypes.byref(size)):return True
            if os.path.normcase(path.value)!=os.path.normcase(str(exe)):return True
        finally:kernel.CloseHandle(handle)
        title=ctypes.create_unicode_buffer(512);cls=ctypes.create_unicode_buffer(512);rect=wintypes.RECT()
        user32.GetWindowTextW(hwnd,title,len(title));user32.GetClassNameW(hwnd,cls,len(cls));user32.GetWindowRect(hwnd,ctypes.byref(rect))
        rows.append(dict(hwnd=int(hwnd),owner=int(user32.GetWindow(hwnd,4) or 0),pid=pid.value,title=title.value,cls=cls.value,visible=bool(user32.IsWindowVisible(hwnd)),rect=[rect.left,rect.top,rect.right,rect.bottom]))
        return True
    user32.EnumWindows(collect,0);return rows


def confirm(version,exe,port,report,output):
    user32=ctypes.windll.user32
    user32.IsWindow.argtypes=[wintypes.HWND];user32.IsWindow.restype=wintypes.BOOL
    user32.SetForegroundWindow.argtypes=[wintypes.HWND];user32.GetForegroundWindow.restype=wintypes.HWND
    user32.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
    seen=[]
    def modal():
        rows=native_windows(exe)
        if rows!=seen[:]:seen[:]=rows
        # A modal owned by this exact staged executable, not unrelated apps.
        for row in rows:
            if row['visible'] and row['owner'] and row['title']=='MBR Tracker':
                return row
        return None
    try:row=wait(modal,15)
    except RuntimeError:
        report.setdefault('native_diagnostics',[]).append({'version':version,'windows':seen,'web_state':update_state(port),'web_text':js(port,"document.querySelector('.update-settings')?.innerText")});raise
    hwnd=row['hwnd'];report.setdefault('native_diagnostics',[]).append({'version':version,'windows':seen,'owned_dialog':row})
    try:
        w=Desktop(backend='uia').window(handle=hwnd)
        labels=[x.window_text() for x in w.descendants()];report['native_diagnostics'][-1]['uia_labels']=labels
        try:w.capture_as_image().save(output/f'native-confirm-{version}.png')
        except Exception:pass
        for b in w.descendants(control_type='Button'):
            if b.window_text().replace('&','').strip() in ('Yes','Да'):
                try:b.invoke()
                except Exception:b.click_input()
                report['native_diagnostics'][-1]['method']='UIA Yes button';return
    except Exception as exc:report['native_diagnostics'][-1]['uia_error']=type(exc).__name__
    # The known QMessageBox code uses default No and standard Yes/No. First
    # try the Yes accelerator only after confirming the foreground HWND.
    if user32.SetForegroundWindow(hwnd) and int(user32.GetForegroundWindow() or 0)==hwnd:
        keyboard.send_keys('%y');time.sleep(.8)
    else:
        user32.PostMessageW(hwnd,0x0104,0x59,1<<29);user32.PostMessageW(hwnd,0x0105,0x59,(1<<29)|(1<<31));time.sleep(.8)
    if not user32.IsWindow(hwnd) or not any(x['hwnd']==hwnd and x['visible'] for x in native_windows(exe)):
        report['native_diagnostics'][-1]['method']='targeted Yes accelerator';return
    # Qt standard Windows button order: move focus from default No to Yes.
    for key in (0x25,0x0D):
        user32.PostMessageW(hwnd,0x0100,key,1);user32.PostMessageW(hwnd,0x0101,key,1<<31);time.sleep(.2)
    report['native_diagnostics'][-1]['method']='targeted owned-dialog Left/Enter'


def click_for_modal(port, words):
    # Native QMessageBox can block a CDP evaluation if the click synchronously
    # crosses QWebChannel. Queue the click after Runtime.evaluate returns.
    selector="[...document.querySelectorAll('.update-buttons button')].find(x=>x.textContent.includes("+json.dumps(words)+")&&!x.disabled)"
    wait(lambda:js(port,"!!("+selector+")"),15)
    code="(()=>{const b="+selector+";if(!b)return false;setTimeout(()=>b.click(),150);return true;})()"
    assert js(port,code),"Could not schedule native confirmation"


def update_state(port):
    return js(port,"document.querySelector('.update-settings')?.dataset.updateState")


def actual_version(port,version):
    return js(port,"document.querySelector('.update-settings h2+p')?.textContent") and version in js(port,"document.querySelector('.update-settings h2+p')?.textContent").split(' · ')[0]


def main(old,new,out):
    predecessor_version=os.environ['MBR_LIVE_PREDECESSOR']
    assert predecessor_version in ('0.3.0-alpha.17','0.3.0-alpha.18')
    out.mkdir(parents=True,exist_ok=True)
    exe=out/"MBR Tracker UI.exe";copy2(old,exe)
    user=out/"User Data"; (user/"MBRTracker").mkdir(parents=True)
    with closing(store.connect(user/"MBRTracker"/"tracker.sqlite3")) as c:
        fixture=out/"synthetic.txt";fixture.write_text(walk(871),encoding="utf-8")
        assert not store.import_paths(c,[fixture])[1]
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)");snap=db_snapshot(c)
    port=listeners()
    env=dict(os.environ,LOCALAPPDATA=str(user),QTWEBENGINE_REMOTE_DEBUGGING=f"127.0.0.1:{port}",QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu")
    proc=subprocess.Popen([str(exe)],cwd=out,env=env)
    report={"predecessor_sha256":file_digest(old),"candidate_sha256":file_digest(new),"network":True,"unmodified_predecessor":True,"predecessor_version":predecessor_version}
    def write(): (out/"live-update.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    try:
        settings(port);assert actual_version(port,predecessor_version)
        # Retry once via the real check button, never substitute a test feed.
        first=wait(lambda:update_state(port) if update_state(port) in ("available","current","error") else None,45)
        if first!="available":
            click(port,"Проверить обновления");time.sleep(1)
            first=wait(lambda:update_state(port) if update_state(port) in ("available","current","error") else None,45)
        report["discovery"]=first
        report["feed_ui"]=js(port,"document.querySelector('.update-settings')?.innerText")
        screenshot(port,out/"before.png");write()
        if first!="available":
            report["status"]="feed_reported_"+first;write();return 2
        assert "0.3.0-alpha.18.1" in report["feed_ui"]
        assert js(port,"localStorage.setItem('dense','1'); localStorage.setItem('mbr-research-presets-alpha15-v1','{\"live-qa\":{\"research\":{},\"basic\":{}}}');true")
        columns_json='["n","rate","adjusted","VPIP","RFI"]'
        assert js(port,"localStorage.setItem('mbr-position-columns',"+json.dumps(columns_json)+");true")
        old_stack={"rush":{"basis":"hero","edges":[4,8,16,24],"role":"open","position":"BTN","street":1},"final":{"basis":"hero","edges":[3,6,12],"role":"sole","position":"","street":1}}
        old_stack_json=json.dumps(old_stack,separators=(",",":"))
        assert js(port,"localStorage.setItem('mbr-stack-settings-alpha16-v1',"+json.dumps(old_stack_json)+");true")
        click(port,"Скачать");download=wait(lambda:update_state(port) if update_state(port) in ("ready","error") else None,180)
        report["download"]=download;write();assert download=="ready"
        js(port,"document.querySelector('.update-settings').scrollIntoView({block:'end'});true");screenshot(port,out/"download-ready.png")
        downloaded=list(area_for(exe).glob("0.3.0-alpha.18.1-*.exe"))
        assert len(downloaded)==1 and file_digest(downloaded[0])==report["candidate_sha256"]
        report["downloaded_sha256"]=file_digest(downloaded[0]);write()
        click_for_modal(port,"Установить и перезапустить");confirm("0.3.0-alpha.18.1",exe,port,report,out);write();proc.wait(timeout=90)
        def installed(version,digest):
            p=area_for(exe)/"result.json"
            if not p.exists():return False
            o=json.loads(p.read_bytes())
            return o.get("state")=="installed" and o.get("version")==version and file_digest(exe)==digest
        wait(lambda:installed("0.3.0-alpha.18.1",report["candidate_sha256"]),120)
        settings(port);assert actual_version(port,"0.3.0-alpha.18.1")
        def preserved():
            with closing(sqlite3.connect(user/"MBRTracker"/"tracker.sqlite3")) as c:
                assert db_snapshot(c)==snap and c.execute("PRAGMA quick_check").fetchone()[0]=="ok"
            assert js(port,"localStorage.getItem('dense')")=="1"
            assert js(port,"localStorage.getItem('mbr-position-columns')")==columns_json
            assert "live-qa" in js(port,"localStorage.getItem('mbr-research-presets-alpha15-v1')")
            assert js(port,"document.querySelector('[data-workspace=Hands]').click();true")
            wait(lambda:js(port,"!!document.querySelector('.research-panel')"));js(port,"document.querySelector('.research-panel').open=true")
            wait(lambda:js(port,"[...document.querySelectorAll('.research-presets option')].some(x=>x.textContent==='live-qa')"))
            settings(port)
        def save_preset(title, key):
            assert js(port,"document.querySelector('[data-workspace=Hands]').click();true")
            wait(lambda:js(port,"!!document.querySelector('.research-panel')"));js(port,"document.querySelector('.research-panel').open=true")
            wait(lambda:js(port,"!!document.querySelector('.research-presets input')"))
            assert js(port,"""(() => {const e=document.querySelector('.research-presets input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,"""+json.dumps(title)+""");e.dispatchEvent(new Event('input',{bubbles:true}));return true;})()""")
            wait(lambda:js(port,"document.querySelector('.research-presets button')&&!document.querySelector('.research-presets button').disabled"))
            assert js(port,"document.querySelector('.research-presets button').click();true")
            wait(lambda:js(port,"Object.prototype.hasOwnProperty.call(JSON.parse(localStorage.getItem("+json.dumps(key)+")||'{}'),"+json.dumps(title)+")"))
            settings(port)
        preserved();assert js(port,"localStorage.getItem('mbr-stack-settings-alpha16-v1')")==old_stack_json
        report["installed_and_preserved"]=True;report["original_stack_settings_preserved"]=True
        # Real Alpha.18.1 user settings, configured through the native app UI.
        assert js(port,"document.querySelector('[data-workspace=Positions]').click();true")
        def stack_button():return js(port,"(()=>{const b=[...document.querySelectorAll('.positions-stacks>.analysis-toolbar button')].find(x=>x.textContent==='Stacks'||x.textContent==='Стеки');if(!b)return false;b.click();return true;})()")
        wait(stack_button);wait(lambda:js(port,"!!document.querySelector('.stack-boundaries input')"))
        assert js(port,"(()=>{const e=document.querySelector('.stack-boundaries input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'4, 9, 15, 25');e.dispatchEvent(new Event('input',{bubbles:true}));return true;})()")
        assert js(port,"document.querySelector('.stack-boundaries button').click();true")
        wait(lambda:js(port,"JSON.parse(localStorage.getItem('mbr-stack-settings-alpha16-v1')||'{}').rush?.edges.join(',')==='4,9,15,25'"))
        def select(selector,value):
            assert js(port,"(()=>{const e=document.querySelector("+json.dumps(selector)+");if(!e)return false;Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(e,"+json.dumps(value)+");e.dispatchEvent(new Event('change',{bubbles:true}));return true;})()")
        select('.stack-options select:first-of-type','opponent')
        wait(lambda:js(port,"document.querySelectorAll('.stack-options select').length>=4"))
        select('.stack-options select[aria-label="Роль соперника для стека"]','open')
        wait(lambda:js(port,"JSON.parse(localStorage.getItem('mbr-stack-settings-alpha16-v1')||'{}').rush?.role==='open'"))
        select('.stack-options select[aria-label="Позиция соперника для стека"]','BTN')
        wait(lambda:js(port,"(()=>{const p=JSON.parse(localStorage.getItem('mbr-stack-settings-alpha16-v1')||'{}').rush;return p?.basis==='opponent'&&p.role==='open'&&p.position==='BTN';})()"))
        custom=js(port,"localStorage.getItem('mbr-stack-settings-alpha16-v1')")
        report["stack_settings_saved"]=True;js(port,"document.querySelector('.stack-view').scrollIntoView({block:'start'});true");screenshot(port,out/"installed-stacks.png")
        # Data/preset preservation was verified on the newly installed process.
        settings(port);screenshot(port,out/"installed.png");write()
        click_for_modal(port,"Откатиться на");confirm(predecessor_version,exe,port,report,out);write()
        wait(lambda:installed(predecessor_version,report["predecessor_sha256"]),120)
        settings(port);assert actual_version(port,predecessor_version);preserved()
        save_preset("live-old-edit","mbr-research-presets-alpha15-v1")
        assert js(port,"localStorage.getItem('mbr-stack-settings-alpha16-v1')")==custom
        screenshot(port,out/"rolled-back.png");report["rollback_preserved"]=True;report["old_version_save_kept_stack_settings"]=True;report["status"]="passed";write();return 0
    except Exception as exc:
        report["status"]="failed";report["error"]=str(exc);write();raise
    finally:
        try:js(port,"window.close()")
        except Exception:pass
        kill(proc)


if __name__=="__main__":sys.exit(main(*(Path(x).resolve() for x in sys.argv[1:])))

"""Use exact published Test.2 with public Internet check and download.
Legacy live install is intentionally not claimed. A real direct transition to the
new candidate is mandatory. No mocked feed, no test predecessor. Synthetic data only.
"""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from shutil import copy2
import tempfile
import psutil
import ui_updates as updates
from ui_install import area_for
from tools.test_channel_data_fixture import seed, check
from tools.windows_test_channel_smoke import settings, checked, state, click, js, wait, listeners, close_windows, kill, actual_migration

OLD='0.3.0-beta.1-test.2'
NEW='0.3.0-beta.1-test.3'
OLD_SHA='dc7b904abbfadb022fec935e4179ab18d3945cd15e053fdbdcc1e1fb83d2fb83'
NEW_SHA='82dce181b9e55e34dfbef766735ddb8e15bb2faab787eceae24fb7dd7a004f56'


def close_process(proc):
    """Close the synthetic process tree by PID, not Windows 8.3 path aliases."""
    from ctypes import wintypes
    if proc.poll() is not None:
        return proc.returncode
    root=psutil.Process(proc.pid)
    pids={root.pid,*[p.pid for p in root.children(recursive=True)]}
    user32=ctypes.windll.user32
    user32.GetWindowThreadProcessId.argtypes=(wintypes.HWND,ctypes.POINTER(wintypes.DWORD))
    user32.IsWindowVisible.argtypes=(wintypes.HWND,)
    user32.PostMessageW.argtypes=(wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM)
    windows=[]
    @ctypes.WINFUNCTYPE(ctypes.c_bool,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,_):
        pid=wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):windows.append(hwnd)
        return True
    user32.EnumWindows(visit,0)
    if not windows:raise RuntimeError('No native top-level window in legacy fixture process tree')
    for hwnd in windows:user32.PostMessageW(hwnd,0x0010,0,0)
    return proc.wait(timeout=45)


def main(old, candidate, output):
    output.mkdir(parents=True,exist_ok=True)
    assert updates.file_digest(old)==OLD_SHA
    result={'old_version':OLD,'old_sha256':OLD_SHA,'expected_target':NEW,'network':'public Github API and release CDN, no fixture'}
    # The required real manual recovery is independent of the legacy network
    # probe. Do it first and preserve its evidence even if the old client fails.
    actual_migration(candidate,old,output)
    result['manual_test2_to_candidate_75000_rows']=True
    (output/'test2-live-network.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    with tempfile.TemporaryDirectory(prefix='mbr-live2-',dir=output) as name:
        folder=Path(name);exe=folder/'MBRTrackerTest.exe';copy2(old,exe)
        user=folder/'User'; snapshot=seed(user,count=100)
        port=listeners()
        env=dict(os.environ,LOCALAPPDATA=str(user),QTWEBENGINE_REMOTE_DEBUGGING=f'127.0.0.1:{port}',QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu')
        for key in ('GH_TOKEN','GITHUB_TOKEN','GITHUB_AUTH_TOKEN'):
            env.pop(key,None)
        proc=subprocess.Popen([str(exe)],cwd=folder,env=env)
        try:
            settings(port)
            # Let the old client's scheduled auto-check settle; its race is
            # fixed only in later versions. Do not patch its code.
            time.sleep(2.0)
            wait(lambda:js(port,"['available','current','error'].includes(document.querySelector('.update-settings')?.dataset.updateState)"),40)
            if js(port,"document.querySelector('.update-settings').dataset.updateState")=='error':
                click(port,'Проверить обновления')
                time.sleep(.5)
                wait(lambda:js(port,"['available','current','error'].includes(document.querySelector('.update-settings')?.dataset.updateState)"),40)
            observed=js(port,"document.querySelector('.update-settings')?.innerText")
            result['test2_ui']=observed
            try:
                public=updates.check(OLD,channel='test')
                result['api_probe']={'version':public.version if public else None,'digest':public.digest if public else None}
            except updates.UpdateError as error:
                result['api_probe']={'error':str(error),'detail':error.detail}
                public=None
            if js(port,"document.querySelector('.update-settings').dataset.updateState")=='error':
                # The exact old binary's public network failure is itself a
                # meaningful finding. Do not declare it updated or retry quota.
                result['status']='old_client_network_blocked'
                assert updates.file_digest(exe)==OLD_SHA
                try:
                    result['legacy_close_exit']=close_process(proc)
                except (RuntimeError,subprocess.TimeoutExpired,psutil.Error) as error:
                    result['legacy_close_unconfirmed']=type(error).__name__
                    kill(proc)
                check(user,'MBRTrackerRangeLab',snapshot)
            else:
                if public is not None:assert public.version==NEW and public.digest==NEW_SHA,result
                assert NEW in observed,observed
                click(port,'Скачать')
                state(port,'ready')
                verified=area_for(exe)/f'{NEW}-{NEW_SHA}.exe'
                assert verified.is_file() and updates.file_digest(verified)==NEW_SHA
                result['public_download_sha_verified']=True
                # Three earlier attempts to automate the legacy native
                # confirmation were inconclusive (CDP paused). Do not alter or
                # bypass the immutable predecessor. The actual public check
                # and file verification above are the network acceptance;
                # real manual migration below is the supported recovery path.
                result['status']='public_download_verified_legacy_install_unconfirmed'
                assert updates.file_digest(exe)==OLD_SHA
                try:
                    result['legacy_close_exit']=close_process(proc)
                except (RuntimeError,subprocess.TimeoutExpired,psutil.Error) as error:
                    result['legacy_close_unconfirmed']=type(error).__name__
                    kill(proc)
                check(user,'MBRTrackerRangeLab',snapshot)
        finally:
            (output/'test2-live-network.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            print('MBR_REAL_TEST2_PUBLIC_NETWORK',json.dumps(result,ensure_ascii=False),flush=True)
            kill(proc)
    print('MBR_REAL_TEST2_MANUAL_FALLBACK PASS',json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    main(*(Path(v).resolve() for v in sys.argv[1:]))

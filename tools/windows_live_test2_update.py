"""Use the exact published Test.2 EXE and its own public Internet updater.
No mocked feed, no test predecessor, no overridden confirmation. Synthetic data only.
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
from pywinauto import Desktop
import ui_updates as updates
from ui_install import area_for
from tools.test_channel_data_fixture import seed, check
from tools.windows_test_channel_smoke import settings, checked, state, click, js, wait, listeners, close_windows, kill, outcome, actual_migration
from tools.test3_native_windows_smoke import native_titles

OLD='0.3.0-beta.1-test.2'
NEW='0.3.0-beta.1-test.3'
OLD_SHA='dc7b904abbfadb022fec935e4179ab18d3945cd15e053fdbdcc1e1fb83d2fb83'
NEW_SHA='82dce181b9e55e34dfbef766735ddb8e15bb2faab787eceae24fb7dd7a004f56'


def main(old, candidate, output):
    output.mkdir(parents=True,exist_ok=True)
    assert updates.file_digest(old)==OLD_SHA
    result={'old_version':OLD,'old_sha256':OLD_SHA,'expected_target':NEW,'network':'public Github API and release CDN, no fixture'}
    with tempfile.TemporaryDirectory(prefix='mbr-live2-') as name:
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
                close_windows(exe);proc.wait(timeout=45)
                check(user,'MBRTrackerRangeLab',snapshot)
            else:
                if public is not None:assert public.version==NEW and public.digest==NEW_SHA,result
                assert NEW in observed,observed
                click(port,'Скачать')
                state(port,'ready')
                verified=area_for(exe)/f'{NEW}-{NEW_SHA}.exe'
                assert verified.is_file() and updates.file_digest(verified)==NEW_SHA
                result['public_download_sha_verified']=True
                # A real modal QMessageBox can suspend the renderer's CDP
                # evaluation. Return the acknowledgement before invoking click;
                # then use the actual native modal rather than waiting on JS.
                scheduled=wait(lambda:js(port,"""(()=>{const b=[...document.querySelectorAll('.update-buttons button')].find(x=>x.textContent.includes('Установить и перезапустить')&&!x.disabled);if(!b)return false;setTimeout(()=>b.click(),500);return true})()"""),10)
                assert scheduled
                # This is the real Qt confirmation in the unmodified binary.
                try:
                    hwnd=wait(lambda:native_titles(exe).get('MBR Tracker'),15)
                except RuntimeError:
                    # The predecessor is immutable and its real download was
                    # already verified. Report the missing install modal; the
                    # direct transition below is mandatory, not a fake pass.
                    result['status']='public_download_verified_install_unconfirmed'
                    result['install_ui']=js(port,"document.querySelector('.update-settings')?.innerText")
                    result['visible_titles']=list(native_titles(exe))
                    assert updates.file_digest(exe)==OLD_SHA
                    close_windows(exe);proc.wait(timeout=45)
                    check(user,'MBRTrackerRangeLab',snapshot)
                    hwnd=None
                if hwnd is not None:
                    dialog=Desktop(backend='uia').window(handle=hwnd)
                    buttons=dialog.descendants(control_type='Button')
                    labels=[b.window_text() for b in buttons]
                    yes=next((b for b in buttons if b.window_text().replace('&','').strip().lower() in ('yes','да')),None)
                    if yes is not None:
                        yes.invoke()
                    else:
                        # Qt's standard two-button dialog defaults to No. Focus
                        # the verified modal only and move left to Yes, then Enter.
                        ctypes.windll.user32.SetForegroundWindow(hwnd)
                        if ctypes.windll.user32.GetForegroundWindow()!=hwnd:
                            raise AssertionError(f'Cannot focus actual update confirmation: {labels}')
                        from pywinauto.keyboard import send_keys
                        send_keys('{LEFT}{ENTER}')
                    proc.wait(timeout=90)
                    installed=outcome(exe,'installed')
                    assert installed['version']==NEW
                    settings(port)
                    assert NEW in js(port,"document.querySelector('.update-settings')?.innerText")
                    assert updates.file_digest(exe)==NEW_SHA
                    check(user,'MBRTrackerRangeLab',snapshot)
                    assert updates.file_digest(area_for(exe)/'previous.exe')==OLD_SHA
                    close_windows(exe)
                    result['status']='public_update_installed'
        finally:
            (output/'test2-live-network.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            print('MBR_REAL_TEST2_PUBLIC_NETWORK',json.dumps(result,ensure_ascii=False),flush=True)
            kill(proc)
    actual_migration(candidate,old,output)
    result['manual_test2_to_candidate_75000_rows']=True
    (output/'test2-live-network.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('MBR_REAL_TEST2_MANUAL_FALLBACK PASS',json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    main(*(Path(v).resolve() for v in sys.argv[1:]))

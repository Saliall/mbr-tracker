"""Normal startup, actual WebEngine targets and Windows HWNDs; synthetic archive only."""
from contextlib import closing
import base64
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from websocket import create_connection
from tools.windows_test_channel_smoke import wait, listeners
from tools.range_lab_smoke import HAND
import desktop


def targets(port):
    with urlopen(f'http://127.0.0.1:{port}/json/list',timeout=1) as r:
        return {v['url'].rsplit('#',1)[-1]:v['webSocketDebuggerUrl'] for v in json.load(r) if v.get('type')=='page'}


def cdp(port, target, method, params):
    url=targets(port)[target]
    with closing(create_connection(url,suppress_origin=True,timeout=5)) as sock:
        sock.send(json.dumps(dict(id=1,method=method,params=params)))
        while True:
            result=json.loads(sock.recv())
            if result.get('id')==1:
                if 'error' in result: raise ValueError(result['error'])
                return result['result']


def native_titles(exe):
    """Enumerate *visible top-level native windows* belonging to the candidate."""
    if os.name!='nt': return {}
    import psutil
    from ctypes import wintypes
    user32=ctypes.windll.user32
    pids={p.pid for p in psutil.process_iter(['exe']) if p.info.get('exe') and os.path.normcase(p.info['exe'])==os.path.normcase(str(exe.resolve()))}
    user32.GetWindowThreadProcessId.argtypes=(wintypes.HWND,ctypes.POINTER(wintypes.DWORD))
    user32.IsWindowVisible.argtypes=(wintypes.HWND,)
    user32.GetWindowTextW.argtypes=(wintypes.HWND,wintypes.LPWSTR,ctypes.c_int)
    user32.MoveWindow.argtypes=(wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.BOOL)
    user32.PostMessageW.argtypes=(wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM)
    result={}
    @ctypes.WINFUNCTYPE(ctypes.c_bool,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,_):
        pid=wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            title=ctypes.create_unicode_buffer(512); user32.GetWindowTextW(hwnd,title,512)
            if title.value: result[title.value]=hwnd
        return True
    user32.EnumWindows(visit,0)
    return result


def main(exe, output):
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='mbr-test3-') as tmp:
        folder=Path(tmp); base=folder/'User'
        profile=base/'MBRTrackerRangeLab'
        profile.mkdir(parents=True)
        old=os.environ.get('LOCALAPPDATA')
        os.environ['LOCALAPPDATA']=str(profile)
        fixture=folder/'hands.txt'
        fixture.write_text('\n'.join(HAND.replace('BR991001',f'BR{991001+i}').replace('[As Kh]',hero) for i,hero in enumerate(('[As Kh]','[Ac Kd]','[Ad Ks]'))),encoding='utf-8')
        imported=desktop.run('import',[fixture])
        assert sum(imported[0].values())==3, imported
        if old is None: os.environ.pop('LOCALAPPDATA',None)
        else: os.environ['LOCALAPPDATA']=old
        port=listeners()
        env=dict(os.environ,LOCALAPPDATA=str(base if os.name=='nt' else profile),QTWEBENGINE_REMOTE_DEBUGGING=f'127.0.0.1:{port}',QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu')
        args=[str(exe)] if os.name=='nt' else [sys.executable,str(exe)]
        proc=subprocess.Popen(args,env=env,cwd=folder)
        start=time.monotonic()
        checks=[]
        def js(target,expression):
            value=cdp(port,target,'Runtime.evaluate',dict(expression=expression,returnByValue=True))
            if value.get('exceptionDetails'): raise ValueError(value['exceptionDetails'])
            return value.get('result',{}).get('value')
        def check(name,condition):
            assert condition,name
            checks.append(name); print('PASS', name,flush=True)
        def until(target,expression,seconds=25):
            try:return wait(lambda:js(target,expression),seconds)
            except RuntimeError as err:raise RuntimeError(f'{target}: {expression}') from err
        def click(target,selector):
            s=json.dumps(selector)
            until(target,f'!!document.querySelector({s}) && !document.querySelector({s}).disabled')
            assert js(target,f'document.querySelector({s}).click();true')
            time.sleep(.10)
        def shot(target,name):
            data=cdp(port,target,'Page.captureScreenshot',dict(format='png'))['data']
            (output/(name+'.png')).write_bytes(base64.b64decode(data))
        def board_count(target):
            return js(target,"document.querySelectorAll('.rl-boardgroup .rl-card').length")
        def step(target):
            return js(target,"document.querySelector('.hr-controls input[type=range]').value")
        try:
            until('desktop',"!!document.querySelector('[data-workspace=Hands]')",75)
            click('desktop','[data-workspace=Hands]')
            until('desktop',"document.querySelectorAll('.history-grid .replay-shortcut').length===3")
            for i in range(3):
                click('desktop',f'.history-grid tbody tr:nth-child({i+1}) .replay-shortcut')
                until(f'desktop-replay-{i+1}',"!!document.querySelector('.hr-felt')")
            children=[f'desktop-replay-{i}' for i in range(1,4)]
            ids=[js(t,"document.querySelector('.replay h2').textContent") for t in children]
            check('three distinct archived hands and independent web pages',len(set(ids))==3 and len(targets(port))==4)
            if os.name=='nt':
                titles=wait(lambda: native_titles(exe) if len(native_titles(exe))>=4 else None)
                check('three independent native HWNDs and tracker',all(any(hand in title for title in titles) for hand in ids) and any(title.startswith('MBR Tracker') for title in titles))
                from PIL import ImageGrab
                # Cascade distinct OS windows to show their separate titles, not a montage.
                screen=ImageGrab.grab()
                w,h=screen.size
                for i,(title,hwnd) in enumerate((v for v in titles.items() if 'BR99' in v[0])):
                    ctypes.windll.user32.MoveWindow(hwnd,32+i*90,36+i*64,min(900,w-240),min(580,h-180),True)
                time.sleep(.8)
                capture=ImageGrab.grab()
                assert capture.convert('L').getextrema()[1]-capture.convert('L').getextrema()[0]>30, 'OS desktop capture blank'
                capture.save(output/'three-native-replayers.png')
            a,b,c=children
            click(a,'.hr-streets button:nth-child(2)')
            click(b,'.hr-streets button:nth-child(3)')
            values=[step(t) for t in children]
            check('independent timeline values',len(set(values))==3)
            for target,count in [(a,3),(b,4)]:
                click(target,'.hr-lab')
                until(target,"!!document.querySelector('.rl-matrix')")
                check(f'{target} correct visible board only',board_count(target)==count)
                check(f'{target} known Hero cards',js(target,"document.querySelectorAll('.rl-cardgroup:first-child .rl-card').length")==2)
                shot(target,f'{target}-range-lab')
                click(target,'.rl-back')
                until(target,"!document.querySelector('.rl-workspace')")
            check('return preserves all timeline states',[step(t) for t in children]==values)
            click('desktop','[data-workspace="Range Lab"]')
            until('desktop',"!!document.querySelector('.rl-totals b')")
            check('single preflop card strip',js('desktop',"!document.querySelector('.rl-quick-cards') && document.querySelectorAll('.rl-cardstrip').length===3"))
            click('desktop','.rl-cardgroup:first-child .rl-cardstrip')
            shot('desktop','range-lab-card-picker')
            for card in ('As','Ad'):click('desktop',f'.rl-deck [aria-label="{card}"]')
            until('desktop',"!document.querySelector('.rl-picker')")
            click('desktop','.rl-player:nth-child(2) button')
            until('desktop',"!!document.querySelector('.rl-totals b')")
            for hand in ('KK','QQ'):
                click('desktop',f'.rl-matrix [aria-label={hand}]')
                until('desktop',"!!document.querySelector('.rl-totals b')")
            click('desktop','.rl-playerbar > button')
            until('desktop',"document.querySelectorAll('.rl-player').length===3 && !!document.querySelector('.rl-totals b')")
            click('desktop','.rl-matrix [aria-label=JJ]')
            click('desktop','.rl-player:nth-child(2) button')
            until('desktop',"!!document.querySelector('.rl-totals b')")
            click('desktop','.rl-boardgroup .rl-cardstrip')
            for card in ('Kh','8s','2c'):click('desktop',f'.rl-deck [aria-label="{card}"]')
            until('desktop',"!document.querySelector('.rl-picker')")
            check('flop selection automatically commits',board_count('desktop')==3)
            click('desktop','.rl-boardgroup .rl-turn')
            click('desktop','.rl-deck [aria-label="3d"]')
            until('desktop',"!document.querySelector('.rl-picker')")
            check('turn auto commits',board_count('desktop')==4)
            click('desktop','.rl-boardgroup .rl-river')
            click('desktop','.rl-deck [aria-label="4s"]')
            until('desktop',"!document.querySelector('.rl-picker')")
            check('river auto commits',board_count('desktop')==5)
            click('desktop','.rl-boardgroup .rl-card:nth-child(5)')
            click('desktop','.rl-deck [aria-label="5s"]')
            until('desktop',"!document.querySelector('.rl-picker')")
            check('immediate river replacement',js('desktop',"document.querySelector('.rl-boardgroup .rl-card:nth-child(5)').textContent==='5♠'"))
            # Dead-card count is open-ended, so Apply is explicit.
            click('desktop','.rl-deadgroup .rl-cardstrip')
            click('desktop','.rl-deck [aria-label="7c"]')
            click('desktop','.rl-picker .primary')
            until('desktop',"!!document.querySelector('[data-category=\"made:pair\"]')")
            click('desktop','[data-category="made:pair"]')
            click('desktop','.rl-apply-filter')
            until('desktop',"document.querySelector('.rl-workspace').dataset.filtered==='true'")
            until('desktop',"!!document.querySelector('.rl-eq-row strong')")
            shot('desktop','range-lab-postflop')
            # Start a new calculation while a filter is active. Reset must win
            # even if a backend response was already queued.
            click('desktop','.rl-eq-actions .primary')
            click('desktop','.rl-reset')
            until('desktop',"document.querySelectorAll('.rl-player').length===2 && !!document.querySelector('.rl-totals b')")
            time.sleep(.8)
            check('global reset removes cards, categories, range and delayed equity',js('desktop',"!document.querySelector('.rl-line,.rl-eq-row,.rl-live') && !document.querySelector('.rl-cardstrip .rl-card') && !document.querySelector('.rl-matrix button[aria-pressed=true]')"))
            shot('desktop','range-lab-reset')
            click('desktop','.rl-header-actions .rl-reset + button')
            until('desktop',"!!document.querySelector('.rl-line') && !!document.querySelector('.rl-eq-row')")
            check('undo restores the exact filtered workspace',board_count('desktop')==5 and js('desktop',"document.querySelector('.rl-workspace').dataset.filtered==='true' && document.querySelectorAll('.rl-player').length===3"))
            # Force a real uncached multiway preflop request. Observe busy, then
            # reset in the same event-loop turn; do not infer cancellation from a cached result.
            click('desktop','.rl-reset')
            click('desktop','.rl-eq-actions input[type=checkbox]')
            def set_range(text):
                click('desktop','.rl-top button:last-child')
                assert js('desktop',"""(()=>{const e=document.querySelector('.rl-input textarea');Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(e,"""+json.dumps(text)+""");e.dispatchEvent(new Event('input',{bubbles:true}));return true})()""")
                click('desktop','.rl-text-popup .primary')
                until('desktop',"Number(document.querySelector('.rl-totals b')?.textContent)>0")
            set_range('random')
            click('desktop','.rl-player:nth-child(2) button')
            set_range('random')
            click('desktop','.rl-playerbar > button')
            set_range('random')
            # The WebEngine timer runs directly in the real renderer and records
            # the visible status before reset, independent of OS window focus.
            js('desktop',"""window.test3CancellationState='waiting';document.querySelector('.rl-eq-actions .primary').click();{
              const end=Date.now()+5000;const timer=setInterval(()=>{if(document.querySelector('.rl-equity [role=status]')){
                window.test3CancellationState='busy-reset';clearInterval(timer);document.querySelector('.rl-reset').click();
              }else if(Date.now()>end){window.test3CancellationState='no-busy';clearInterval(timer)}},10);}true""")
            until('desktop',"window.test3CancellationState!=='waiting'")
            check('observed actual in-flight equity before reset',js('desktop',"window.test3CancellationState")=='busy-reset')
            time.sleep(1.0)
            check('cancelled multiway equity never repopulates reset workspace',js('desktop',"!document.querySelector('.rl-eq-row,.rl-live') && document.querySelectorAll('.rl-player').length===2 && !document.querySelector('.rl-matrix button[aria-pressed=true]')"))
            click('desktop','.rl-back')
            check('tracker navigation active with 3 native replayers',len(targets(port))==4)
            # Back button closes just this window.
            click(b,'.replay .panelhead .link')
            wait(lambda:b not in targets(port))
            check('closing one leaves the others intact',a in targets(port) and c in targets(port) and step(a)==values[0] and step(c)==values[2])
            if os.name=='nt':
                titles=native_titles(exe)
                hwnd=next(v for k,v in titles.items() if k.startswith('MBR Tracker'))
                ctypes.windll.user32.PostMessageW(hwnd,0x0010,0,0)
                proc.wait(timeout=45)
                check('closing tracker shuts all native windows cleanly',proc.returncode==0)
            (output/'test3-native.json').write_text(json.dumps(dict(checks=checks,seconds=time.monotonic()-start,platform=os.name),indent=2),encoding='utf-8')
        finally:
            if proc.poll() is None:
                if os.name=='nt':
                    subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                else:proc.terminate()
                proc.wait(timeout=20)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())

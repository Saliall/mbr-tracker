"""Opt-in release update. Only packaged Windows builds can self-update."""
import hashlib,json,os,re,subprocess,sys,tempfile,urllib.request,urllib.error,sqlite3
from pathlib import Path
REPO='Saliall/mbr-tracker'
ASSET='MBRTracker.exe'
def version(v):
    m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-alpha\.(\d+)(?:\.(\d+))?)?',v)
    if not m: raise ValueError('unsupported version')
    return (*map(int,m.groups()[:3]),int(m[4]) if m[4] else 10**9,int(m[5] or 0))
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'MBRTracker','Accept':'application/vnd.github+json'})
    return urllib.request.urlopen(req,timeout=25)
def check(current):
    # Static public manifest avoids the unauthenticated GitHub REST API quota.
    url='https://raw.githubusercontent.com/'+REPO+'/main/update.json'
    with get(url) as r: manifest=json.loads(r.read(4096))
    tag=manifest['tag']
    if version(tag)<=version(current): return None
    if not tag.startswith('v'): raise ValueError('invalid release tag')
    prefix='https://github.com/'+REPO+'/releases/download/'+tag+'/'
    # The source commit precedes CI publication; an absent checksum means the
    # release has not finished building. Do not offer an incomplete update.
    try:
        with get(prefix+ASSET+'.sha256') as r:
            checksum=r.read(1024).decode('ascii').split()[0].lower()
        if not re.fullmatch('[0-9a-f]{64}',checksum): raise ValueError('invalid checksum')
    except urllib.error.HTTPError as e:
        if e.code==404: return None
        raise
    return {'tag_name':tag,'assets':[{'name':n,'browser_download_url':prefix+n}
                                      for n in (ASSET,ASSET+'.sha256')]}
def install(release):
    if os.name!='nt' or not getattr(sys,'frozen',False):raise RuntimeError('Self-update requires packaged Windows EXE')
    tag=release['tag_name']; version(tag)
    assets={a['name']:a for a in release['assets']}
    prefix='https://github.com/'+REPO+'/releases/download/'+tag+'/'
    urls={n:assets[n]['browser_download_url'] for n in (ASSET,ASSET+'.sha256')}
    if any(url!=prefix+n for n,url in urls.items()):raise RuntimeError('Unexpected release asset URL')
    with get(urls[ASSET+'.sha256']) as r: expected=r.read(1024).decode('ascii').split()[0].lower()
    if not re.fullmatch('[0-9a-f]{64}',expected):raise RuntimeError('Invalid checksum')
    target=Path(sys.executable).resolve(); fd,tmp=tempfile.mkstemp(prefix='MBRTracker-',suffix='.download',dir=target.parent); os.close(fd); tmp=Path(tmp)
    try:
        sha=hashlib.sha256();size=0
        with get(urls[ASSET]) as r,tmp.open('wb') as f:
            while chunk:=r.read(1024*1024):
                size+=len(chunk)
                if size>200_000_000:raise RuntimeError('Update too large')
                sha.update(chunk);f.write(chunk)
        if sha.hexdigest()!=expected:raise RuntimeError('Checksum mismatch')
        # Back up the live database (including WAL) before swapping the EXE.
        from store import db_path
        db=db_path()
        if db.exists():
            src=sqlite3.connect(db); dst=sqlite3.connect(db.with_name('tracker.pre-update.sqlite3'))
            try:src.backup(dst)
            finally:src.close();dst.close()
        # Paths are passed as environment variables, not interpolated commands.
        ps='''$ErrorActionPreference='Stop'; $p=$env:MBR_TARGET; $n=$env:MBR_NEW; $b=$p+'.previous'; $env:PYINSTALLER_RESET_ENVIRONMENT='1'; try { Wait-Process -Id ([int]$env:MBR_PID) -Timeout 45 -ErrorAction SilentlyContinue; if(Test-Path $b){Remove-Item -LiteralPath $b -Force}; $moved=$false; for($i=0;$i -lt 30;$i++){try{Move-Item -LiteralPath $p -Destination $b -Force;$moved=$true;break}catch{Start-Sleep -Milliseconds 500}}; if(-not $moved){throw 'Executable is locked'}; try {Move-Item -LiteralPath $n -Destination $p -Force; Start-Process -FilePath $p} catch {if(Test-Path $p){Remove-Item -LiteralPath $p -Force}; Move-Item -LiteralPath $b -Destination $p -Force; Start-Process -FilePath $p; throw} } catch { Add-Content -LiteralPath ($p+'.update-error.txt') -Value $_; if(Test-Path $n){Remove-Item -LiteralPath $n -Force} }'''
        env=dict(os.environ,MBR_TARGET=str(target),MBR_NEW=str(tmp),MBR_PID=str(os.getpid())); subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-WindowStyle','Hidden','-Command',ps],env=env,creationflags=subprocess.CREATE_NO_WINDOW)
    except Exception:
        tmp.unlink(missing_ok=True);raise

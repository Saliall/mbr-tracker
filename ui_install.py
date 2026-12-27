"""Transactional replacement of the portable Windows Qt EXE; never touches user data."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

from ui_updates import UpdateError, file_digest, compatible_versions


def area_for(target):
    target=Path(target).absolute()
    name=hashlib.sha256(target.name.casefold().encode()).hexdigest()[:16]
    return target.parent/f".mbr-ui-update-{name}"


def read_json(path):
    try:
        if path.stat().st_size>32768:
            return {}
        value=json.loads(path.read_bytes())
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError):
        return {}


def write_json(path,value):
    temp=path.with_suffix(".tmp")
    with open(temp,"w",encoding="utf-8") as f:
        json.dump(value,f,separators=(",",":"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp,path)


def copy_atomic(source,dest):
    temp=None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent,suffix=".copy",delete=False) as out, open(source,"rb") as src:
            temp=Path(out.name)
            shutil.copyfileobj(src,out,1024**2)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp,dest)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def assert_idle(*lanes):
    if any(v.get("queued") or v.get("running") for v in lanes):
        raise UpdateError("busy")


def prepare(target,payload,old,new,digest):
    """Call only after user confirmation and after stopping new app requests."""
    target=Path(target).absolute()
    work=area_for(target)
    if not compatible_versions(old,new) or old==new or target.suffix.lower()!=".exe" or target.is_symlink():
        raise UpdateError("metadata")
    work.mkdir(exist_ok=True)
    if work.is_symlink() or (work/"pending.json").exists():
        raise UpdateError("busy")
    if shutil.disk_usage(work).free<2*target.stat().st_size+32*1024**2:
        raise UpdateError("space")
    if file_digest(payload)!=digest:
        raise UpdateError("integrity")
    token=secrets.token_hex(16)
    # Unique helper path avoids sharing violations with a still-exiting helper.
    helper=work/f"helper-{token}.exe"
    copy_atomic(target,helper)
    os.replace(payload,work/"incoming.exe")
    (work/"prior.exe").unlink(missing_ok=True)
    write_json(work/"pending.json",{"target":target.name,"old":old,"new":new,
               "old_sha":file_digest(target),"new_sha":digest,"token":token})
    return helper


def transaction(work):
    if work.is_symlink():
        raise UpdateError("source")
    p=read_json(work/"pending.json")
    name=p.get("target")
    if (not isinstance(name,str) or not name.lower().endswith(".exe") or
        any(x in name for x in ('/', '\\', ':', '\x00')) or
        area_for(work.parent/name)!=work or not compatible_versions(p.get("old"),p.get("new"))):
        raise UpdateError("journal")
    if not all(isinstance(p.get(k),str) and re.fullmatch(pattern,p[k])
               for k,pattern in (("token",r"[0-9a-f]{32}"),("old_sha",r"[0-9a-f]{64}"),("new_sha",r"[0-9a-f]{64}"))):
        raise UpdateError("journal")
    target=work.parent/name
    if target.is_symlink():
        raise UpdateError("source")
    return p,target


def replace_when_closed(source,target,seconds=25):
    end=time.monotonic()+seconds
    while True:
        try:
            os.replace(source,target)
            return
        except PermissionError:
            if time.monotonic()>=end:
                raise
            time.sleep(.2)


def finish(work,state,version):
    write_json(work/"result.json",{"state":state,"version":version})
    (work/"pending.json").unlink(missing_ok=True)
    for name in ("incoming.exe","prior.exe"):
        (work/name).unlink(missing_ok=True)


def recover(work):
    p,target=transaction(work)
    prior=work/"prior.exe"
    present=file_digest(target)
    if present!=p["old_sha"]:
        # Never overwrite binaries placed there by the user after interruption.
        if present!=p["new_sha"] or not prior.is_file() or file_digest(prior)!=p["old_sha"]:
            raise UpdateError("integrity")
        replace_when_closed(prior,target)
    finish(work,"restored",p["old"])
    return target


def run_transaction(work, launch):
    p,target=transaction(work)
    incoming=work/"incoming.exe"
    prior=work/"prior.exe"
    if file_digest(target)!=p["old_sha"] or file_digest(incoming)!=p["new_sha"]:
        raise UpdateError("integrity")
    copy_atomic(target,prior)
    if file_digest(prior)!=p["old_sha"]:
        raise UpdateError("integrity")
    try:
        replace_when_closed(incoming,target)
        if not launch(target,p["new"],p["token"]):
            recover(work)
            return False
    except Exception:
        recover(work)
        raise
    # The new binary is now running. Keep prior.exe until the commit marker is
    # cleared, so a failed backup write or a power cut can still be recovered.
    copy_atomic(prior,work/"previous.exe")
    write_json(work/"previous.json",{"version":p["old"],"sha":p["old_sha"]})
    finish(work,"installed",p["new"])
    return True


@contextmanager
def install_lock(work):
    """Process-scoped exclusive lock; a crash releases it automatically."""
    import msvcrt
    with open(work/"install.lock","a+b") as f:
        if f.tell()==0:
            f.write(b"0")
            f.flush()
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as exc:
            raise UpdateError("busy") from exc
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)


def start(executable,*args):
    env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT="1")
    return subprocess.Popen([str(executable),*args],cwd=executable.parent,env=env,
                            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def helper_main(recovery=False):
    """Run only as the trusted, copied executable in its own update folder."""
    helper=Path(sys.executable).absolute()
    work=helper.parent
    if not getattr(sys,"frozen",False) or os.name!="nt" or not re.fullmatch(r"helper-[a-f0-9]{32}\.exe",helper.name):
        return 2
    try:
        with install_lock(work):
            if not (work/"pending.json").is_file():
                return 0
            p,target=transaction(work)
            marker=work/f"ready-{p['token']}.json"

            def launch(actual,version,token):
                marker.unlink(missing_ok=True)
                child=start(actual,"--ui-update-health",token)
                end=time.monotonic()+75
                while time.monotonic()<end:
                    if read_json(marker)=={"version":version,"token":token}:
                        return True
                    if child.poll() is not None:
                        return False
                    time.sleep(.25)
                # Probation allows only reads. Stop this known process tree so
                # Windows lets us restore; never terminate an existing user's app.
                if child.poll() is None:
                    kill=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/taskkill.exe"
                    subprocess.run([str(kill),"/PID",str(child.pid),"/T","/F"],timeout=10,
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
                    child.wait(timeout=15)
                return False

            # Wait for the old app and database lock before replacing. The app
            # never releases that lock before all its workers have drained.
            import database_manager as db
            wait_until=time.monotonic()+30
            while True:
                try:
                    guard=db.instance_lock()
                    break
                except RuntimeError:
                    if time.monotonic()>=wait_until:
                        raise UpdateError("busy")
                    time.sleep(.25)
            guard.close()
            try:
                if recovery:
                    recover(work)
                    start(target)
                elif not run_transaction(work,launch):
                    start(target)
            except (OSError,UpdateError,subprocess.SubprocessError):
                if (work/"pending.json").exists():
                    recover(work)
                    start(target)
                return 1
            finally:
                marker.unlink(missing_ok=True)
    except (OSError,UpdateError,subprocess.SubprocessError):
        return 1
    return 0


def pending_launch(target, token=None):
    """Return probation data for a valid candidate; restart recovery otherwise."""
    work=area_for(target)
    if not (work/"pending.json").exists():
        if token:
            raise UpdateError("journal")
        return None
    p,_=transaction(work)
    if token is not None:
        if p["token"]!=token:
            raise UpdateError("journal")
        return p
    with install_lock(work):
        helper=work/f"helper-{p['token']}.exe"
        if not helper.is_file() or file_digest(helper)!=p["old_sha"]:
            raise UpdateError("journal")
        start(helper,"--ui-update-recover")
    return "recovering"


def prune(work):
    """Remove only our obsolete temporary files, never a backup or live transaction."""
    if not work.is_dir() or work.is_symlink() or (work/"pending.json").exists():
        return
    for p in work.iterdir():
        if re.fullmatch(r"helper-[a-f0-9]{32}\.exe|ready-[a-f0-9]{32}\.json|tmp[A-Za-z0-9_]+\.(part|copy)",p.name):
            try:
                p.unlink()
            except OSError:
                # The finishing helper can still have an open image. Next
                # startup retries without disrupting the application.
                pass

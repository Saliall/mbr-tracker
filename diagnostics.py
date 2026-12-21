"""Opt-in export of bounded local operational metadata, without raw request data."""
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import time
from collections import deque


COMMANDS=frozenset("""app status report explore database import replay check night_range night_context
 night_analyze night_equity night_review night_bulk night_bulk_list night_bulk_page
 night_model night_stat_detail night_activity diagnostics""".split())
STATUS=frozenset(("startup","ok","failed","cancelled","sqlite","import_errors","uncaught"))
KEEP=7*24*3600


class SafeHandler(RotatingFileHandler):
    def handleError(self, record):
        # A full/locked volume cannot make a diagnostic error recursive.
        pass


class Diagnostics:
    def __init__(self, directory, version, model, *, size=256*1024):
        self.directory=Path(directory)
        self.version=version
        self.model=model
        self.logger=logging.Logger("mbr-diagnostics",level=logging.INFO)
        self.available=False
        try:
            self.directory.mkdir(parents=True,exist_ok=True)
            if self.directory.is_symlink() or getattr(self.directory,"is_junction",lambda:False)():
                return
            for path in self.paths():
                if path.is_symlink():
                    return
                if path.is_file() and time.time()-path.stat().st_mtime>KEEP:
                    path.unlink()
            handler=SafeHandler(self.directory/"tracker.log",maxBytes=size,backupCount=3,encoding="utf-8")
            self.logger.addHandler(handler)
            self.available=True
        except (OSError,ValueError):
            pass

    def paths(self):
        return [self.directory/("tracker.log"+(f".{i}" if i else "")) for i in range(3,-1,-1)]

    def record(self, *, command, request=0, error=None, queued=0, backend=0, result=None, status=None):
        if not self.available or command not in COMMANDS:
            return
        try:
            if status not in STATUS:
                if error:
                    text=str(error).lower()
                    status=("cancelled" if "cancelled" in text else
                            "sqlite" if any(word in text for word in ("sqlite","database","locked","disk i/o")) else "failed")
                elif command=="import" and isinstance(result,(tuple,list)) and len(result)==2 and result[1]:
                    status="import_errors"
                else:
                    status="ok"
            if command!="app" and status=="ok" and backend<.1:
                return
            self.logger.info(json.dumps(dict(t=int(time.time()),command=command,
                request=request if type(request) is int else 0,status=status,
                queue_ms=round(max(0.,queued)*1000,3),backend_ms=round(max(0.,backend)*1000,3)),
                allow_nan=False,separators=(",",":")))
        except Exception:
            pass

    def snapshot(self):
        events=deque(maxlen=256)
        cutoff=int(time.time())-KEEP
        for path in self.paths() if self.available else ():
            try:
                if path.is_symlink():
                    continue
                with path.open(encoding="utf-8",errors="replace") as stream:
                    for raw in stream:
                        try:
                            in_=json.loads(raw)
                            t,b,q,r=(in_[k] for k in ("t","backend_ms","queue_ms","request"))
                            if (type(t) is int and t>=cutoff and type(r) is int and
                                    all(type(v) in (int,float) and 0<=v<86400000 for v in (b,q)) and
                                    in_["command"] in COMMANDS and in_["status"] in STATUS):
                                events.append(dict(t=t,backend_ms=b,queue_ms=q,request=r,
                                                   command=in_["command"],status=in_["status"]))
                        except (ValueError,TypeError,KeyError):
                            continue
            except OSError:
                continue
        return dict(format=1,available=self.available,version=self.version,model=self.model,events=list(events))

    def export(self, target, *, equity=None):
        target=Path(target)
        with target.open("x",encoding="utf-8") as file:
            data=self.snapshot()
            if equity is not None: data["equity_award_diagnostics"]=equity
            json.dump(data,file,indent=2,allow_nan=False)
        return True

    def close(self):
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
            handler.close()

"""Bounded private read-result cache; never persist results or assume only one writer."""
from collections import OrderedDict
import json
from pathlib import Path
import sqlite3


class ArchiveCache:
    def __init__(self, limit=20, max_bytes=8*1024*1024):
        self.limit=limit
        self.max_bytes=max_bytes
        self.items=OrderedDict()
        self.bytes=0
        self.path=None
        self.identity=None
        self.observer=None
        self.version=None
        self.hits=0

    def clear(self):
        self.items.clear()
        self.bytes=0
        if self.observer is not None:
            self.observer.close()
        self.path=self.identity=self.observer=self.version=None

    close=clear

    @staticmethod
    def _identity(path):
        st=path.stat()
        return st.st_dev,st.st_ino,st.st_ctime_ns if st.st_ino==0 else 0

    def _revision(self,path):
        identity=self._identity(path)
        if path!=self.path or identity!=self.identity:
            self.clear()
            self.observer=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=.25,check_same_thread=False)
            self.path,self.identity=path,identity
        version=self.observer.execute("PRAGMA data_version").fetchone()[0]
        if self.version!=version:
            self.items.clear()
            self.bytes=0
            self.version=version
        return path,identity,version

    def get(self,path,kind,request,compute,cancelled):
        if cancelled():
            return compute()
        path=Path(path).absolute()
        try:
            revision=self._revision(path)
            key=(kind,json.dumps(request,sort_keys=True,separators=(",",":"),allow_nan=False))
        except (sqlite3.Error,OSError,ValueError,TypeError):
            self.clear()
            return compute()
        if key in self.items:
            self.hits+=1
            self.items.move_to_end(key)
            return json.loads(self.items[key])
        value=compute()
        if cancelled():
            return value
        try:
            if self._revision(path)!=revision:
                return value
            encoded=json.dumps(value,separators=(",",":"),allow_nan=False).encode()
        except (sqlite3.Error,OSError,ValueError,TypeError):
            self.clear()
            return value
        if len(encoded)>self.max_bytes:
            return value
        while self.items and (len(self.items)>=self.limit or self.bytes+len(encoded)>self.max_bytes):
            _,old=self.items.popitem(last=False)
            self.bytes-=len(old)
        self.items[key]=encoded
        self.bytes+=len(encoded)
        return value

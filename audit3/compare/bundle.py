"""Deterministic, safe audit-record bundles; excludes user DB, local state and logs by default."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile
from auditio import digest,writej


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('dest',type=Path);p.add_argument('--chunk',type=int,default=300000);a=p.parse_args();a.dest.mkdir(parents=True,exist_ok=False)
    files=sorted(f for f in a.source.rglob('*') if f.is_file() and (f.name.endswith('.json') or f.name.endswith('.gz')) and not {'isolated','private','node_modules'}.intersection(f.relative_to(a.source).parts))
    if not files:raise ValueError('no audit evidence')
    archive=a.dest/'evidence.tar.xz';summary={}
    with tarfile.open(archive,'w:xz',preset=3) as t:
        for f in files:
            name=f.relative_to(a.source).as_posix();summary[name]=digest(f);info=tarfile.TarInfo(name);info.size=f.stat().st_size
            with f.open('rb') as b:t.addfile(info,b)
    chunks={}
    with archive.open('rb') as f:
        while data:=f.read(a.chunk):
            c=a.dest/('part%03d'%len(chunks));c.write_bytes(data);chunks[c.name]=digest(c)
    writej(a.dest/'manifest.json',dict(archive=archive.name,sha256=digest(archive),size=archive.stat().st_size,parts=chunks,files=summary));print(len(files),'artifacts',archive.stat().st_size,'bytes',len(chunks),'parts')

if __name__=='__main__':main()

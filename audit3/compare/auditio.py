"""Deterministic audit artifacts; no imports from the product."""
import contextlib
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path


@contextlib.contextmanager
def gzwrite(path):
    with Path(path).open('xb') as f, gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as g, io.TextIOWrapper(g,encoding='utf8',newline='') as t:
        yield t


def jsonl(path, rows):
    with gzwrite(path) as out:
        for row in rows:
            out.write(json.dumps(row,separators=(',',':'),sort_keys=True,allow_nan=False,ensure_ascii=False)+'\n')


def readj(path):
    with gzip.open(path,'rt',encoding='utf8') as f:
        for line in f:
            yield json.loads(line)


def readcsv(path):
    with gzip.open(path,'rt',encoding='utf8',newline='') as f:
        yield from csv.DictReader(f)


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def writej(path,obj):
    with Path(path).open('x',encoding='utf8') as f:
        json.dump(obj,f,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False);f.write('\n')


def freeze(path,root):
    gate=json.loads(path.read_text(encoding='utf8'));root=root.resolve()
    if gate.get('status')!='AUTHORIZED' or not {'generator','stats','math','sets','qa'}<=set(gate.get('commits',{})):
        raise ValueError('Missing signed-off freeze records: refuse product execution')
    if not gate.get('files') or not gate.get('native_inputs'):raise ValueError('Missing protected input manifest')
    for name,value in gate['files'].items():
        p=(root/name).resolve()
        if not p.is_relative_to(root) or not p.is_file() or digest(p)!=value:raise ValueError('Frozen bytes changed: '+name)
    if not set(gate['native_inputs'])<=gate['files'].keys():raise ValueError('Unfrozen native inputs')
    return gate

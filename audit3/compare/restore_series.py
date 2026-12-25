"""Verify every published part, archive and member; reconstruct a named evidence series.
Requires an empty output path. Never opens a tracker database or executes archived files.
"""
import argparse,hashlib,json,shutil,tarfile,tempfile
from pathlib import Path,PurePosixPath
from auditio import digest
def safe(s):
 p=PurePosixPath(s)
 if not s or p.is_absolute() or any(v in ('.','..') for v in p.parts) or p.as_posix()!=s:raise ValueError('unsafe path: '+s)
 return s
def unpack(source,dest):
 m=json.loads((source/'manifest.json').read_text());want=m['files'];seen=set();f=tempfile.SpooledTemporaryFile(max_size=1<<20);check=hashlib.sha256();size=0
 try:
  for name,expected in sorted(m['parts'].items()):
   if not name.startswith('part') or not name[4:].isdigit():raise ValueError(name)
   data=(source/name).read_bytes();assert hashlib.sha256(data).hexdigest()==expected,(source,name);check.update(data);size+=len(data);f.write(data)
  assert size==m['size'] and check.hexdigest()==m['sha256'],source
  f.seek(0)
  with tarfile.open(fileobj=f,mode='r:xz') as ar:
   for item in ar:
    name=safe(item.name);assert name in want and name not in seen and item.isfile(),name;seen.add(name)
    out=dest/name;out.parent.mkdir(parents=True,exist_ok=True)
    with ar.extractfile(item) as src,out.open('xb') as write:shutil.copyfileobj(src,write)
    assert digest(out)==want[name],name
  assert seen==set(want),source
 finally:f.close()
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--repo-dir',type=Path,required=True,help='audit3/compare directory, containing baseline/, candidate1/, candidate2/, …');a.add_argument('--series',default='baseline');a.add_argument('--out',type=Path,required=True);x=a.parse_args();d=x.out.resolve();d.mkdir(parents=True,exist_ok=False)
 if x.series!='baseline' and not x.series.isidentifier():raise ValueError(x.series)
 with tempfile.TemporaryDirectory() as t:
  cache={};chain=[];label=x.series
  while label!='baseline':
   if not label.isidentifier() or label in cache:raise ValueError('invalid series chain')
   tmp=Path(t)/label;unpack(x.repo_dir/label,tmp);meta=json.loads((tmp/'series.json').read_text());chain.append(label);cache[label]=(tmp,meta);label=meta['base']
  for family in ('capture','checks'):unpack(x.repo_dir/'baseline'/family,d/family)
  for label in reversed(chain):
   tmp,m=cache[label];files={safe(n):h for n,h in m['files'].items()}
   assert set(m['inherit'])|set(m['changed'])==set(files) and not set(m['inherit'])&set(m['changed']),label
   for n in m['remove']:(d/safe(n)).unlink()
   for n in m['changed']:
    p=d/safe(n);p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(tmp/n,p)
   observed={p.relative_to(d).as_posix():digest(p) for p in d.rglob('*') if p.is_file()};assert observed==files,label
 print(x.series,':',sum(1 for p in d.rglob('*') if p.is_file()),'verified files')
if __name__=='__main__':main()

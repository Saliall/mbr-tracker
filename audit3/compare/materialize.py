"""Build a machine-verifiable freeze from pinned remote Git objects only. Never invokes product."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
from auditio import digest,writej


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',required=True,type=Path);p.add_argument('--pins',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--manifest',required=True,type=Path);a=p.parse_args();d=json.loads(a.pins.read_text());root=a.out.resolve();root.mkdir(parents=True,exist_ok=False)
    files={};pins=d['commits']
    if set(pins)!={'generator','stats','math','sets','qa'}:raise ValueError('missing or unexpected role')
    for role,sha in pins.items():
        data=subprocess.check_output(['git','-C',str(a.repo),'ls-tree','-r','-z',sha,'--','audit3/'+role]);rows=[s.split(b'\t',1) for s in data.split(b'\0') if s];assert rows,role
        # All files in all five isolated namespaces, including sources, manifests, tests and original oracle artifacts.
        for meta,name in rows:
            mode,typ,blob=meta.split();assert typ==b'blob' and mode in (b'100644',b'100755');name=name.decode();out=root/name;out.parent.mkdir(parents=True,exist_ok=True)
            with out.open('xb') as f:subprocess.run(['git','-C',str(a.repo),'cat-file','blob',blob.decode()],stdout=f,check=True)
            check=subprocess.check_output(['git','hash-object',str(out)]).decode().strip();assert check==blob.decode(),name;files[name]=digest(out)
    gen=root/'audit3/generator';frozen=gen/'frozen'
    for line in (frozen/'PARTS.sha256').read_text().splitlines():
        sha,name=line.split();assert digest(frozen/name)==sha,name
    for prefix in ('input','witness'):
        f=frozen/(prefix+'.tar.xz');parts=sorted(frozen.glob(f.name+'.part*'));assert parts
        with f.open('xb') as w:
            for part in parts:w.write(part.read_bytes())
        files[f.relative_to(root).as_posix()]=digest(f)
    for line in (frozen/'ARCHIVES.sha256').read_text().splitlines():
        sha,name=line.split();assert digest(frozen/name)==sha,name
        with tarfile.open(frozen/name,'r:xz') as ar:
            for member in ar.getmembers():
                assert member.isfile() or member.isdir(),member.name
                assert (gen/member.name).resolve().is_relative_to(gen.resolve())
            ar.extractall(gen,filter='data')
    w=gen/'corpus-witness';hh=gen/'corpus/hands.txt';ss=sorted((gen/'corpus/summaries').glob('*.txt'))
    assert len(ss)==612 and digest(hh)=='873ad703bd795a6018fc8a2067a9180e072252336cacf96d332f7c51a58efa6b'
    for line in (w/'SHA256SUMS').read_text().splitlines():
        sha,name=line.split(None,1);f=gen/name.strip();assert digest(f)==sha,name
    for folder in (w,gen/'corpus'):
        for f in folder.rglob('*'):
            if f.is_file():files[f.relative_to(root).as_posix()]=digest(f)
    inputs=[f.relative_to(root).as_posix() for f in [hh,*ss]]
    # File must be re-created under renewed coordinator authorization after any disputed oracle amendment.
    writej(a.manifest,dict(status=d['status'],coordinator_decision=d['coordinator_decision'],commits=pins,files=files,native_inputs=inputs));print(len(files),'hashes;',len(inputs),'native inputs; state:',d['status'])
if __name__=='__main__':main()

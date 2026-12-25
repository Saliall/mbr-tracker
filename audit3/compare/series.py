"""Pack only changed evidence between two exact local native runs; retain all source digests.
A full run can be reconstructed by applying an incremental bundle to its named base.
DBs and local state are excluded; commits in series.json identify sources precisely.
"""
import argparse,json,shutil,tempfile
from pathlib import Path
from auditio import digest,writej
from bundle import main as unused
import subprocess,sys

def inputs(c,d):
    for ns,root in [('capture',c),('checks',d)]:
        for p in sorted(root.rglob('*')):
            rel=p.relative_to(root)
            if p.is_file() and ('isolated' not in rel.parts) and p.name.endswith(('.json','.gz')):
                yield ns+'/'+rel.as_posix(),p
def main():
    a=argparse.ArgumentParser(description=__doc__)
    for x in ('capture','checks','base-capture','base-checks','out'):a.add_argument('--'+x,type=Path,required=True)
    for x in ('base-label','product','base-product'):a.add_argument('--'+x,required=True)
    c=a.parse_args();base={n:digest(p) for n,p in inputs(c.base_capture,c.base_checks)}
    assert (c.capture/'capture.json').exists() and (c.checks/'surfaces/summary.json').exists()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);current={};changed=[]
        for n,p in inputs(c.capture,c.checks):
            sig=digest(p);current[n]=sig
            if sig==base.get(n):continue
            local=root/n;local.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,local);changed.append(n)
        writej(root/'series.json',dict(product=c.product,base_product=c.base_product,base=c.base_label,changed=changed,remove=sorted(base.keys()-current.keys()),inherit=sorted(current.keys()-set(changed)),files=current))
        subprocess.run([sys.executable,str(Path(__file__).with_name('bundle.py')),str(root),str(c.out)],check=True)
if __name__=='__main__':main()

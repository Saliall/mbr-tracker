#!/usr/bin/env python3
"""EV-dependent selections derived exclusively from committed raw and independent math goldens."""
import argparse,gzip,json
from fractions import Fraction as Q
from pathlib import Path
from run import sha, output
from selections import sorted_rows,queryplan,test
from collections import Counter

def records(path):
    with gzip.open(path,'rt') as f:
        yield from map(json.loads,f)
def roll(rs):
    known=[r for r in rs if r['ev'] is not None];n=len(rs);k=len(known);e=sum((r['ev'] for r in known),Q());b=sum((r['ev_bb'] for r in known),Q())
    return dict(n=n,known=k,unknown=n-k,ev_known=e if k else None,ev_strict=e if k==n and k else None,ev_bb100_known=100*b/k if k else None,
                ev_bb100_strict=100*b/n if n and k==n else None,status=dict(Counter(r['status'] for r in rs)))
def main(base,math,out):
    if out.exists() and any(out.iterdir()):raise ValueError('existing separate freeze refused')
    out.mkdir(exist_ok=True,parents=True);m=json.loads((base/'MANIFEST.json').read_text())
    for name in ('hands.jsonl.gz','selections.jsonl.gz','graphs.jsonl.gz'):
        if sha(base/name)!=m['output_sha256'][name]:raise ValueError('base checksum changed: '+name)
    rows={r['id']:r for r in records(base/'hands.jsonl.gz')};seen=set()
    for v in records(math):
        h=rows[v['id']]
        if v['id'] in seen or Q(str(h['net']))!=Q(str(v['net'])) or Q(str(h['bb']))!=Q(str(v['bb'])):raise ValueError('ID/net/BB conflict '+v['id'])
        seen.add(v['id']);q=lambda k:None if v[k] is None else Q(str(v[k]))
        h['ev']=q('ev_net');h['ev_bb']=q('ev_bb');h['status']=v['ev_status']
        h['delta']=h['ev']-h['net'] if h['ev'] is not None else None
        h['delta_bb']=h['ev_bb']-Q(str(h['net_bb'])) if h['ev_bb'] is not None else None
    if seen!=set(rows):raise ValueError('different ID scope')
    with output(out/'selections.jsonl.gz') as emit:
        for key,tree,order in queryplan(list(rows.values()),True):
            rs=sorted_rows([h for h in rows.values() if test(h,tree)],order)
            emit(dict(key=key,where=tree,order=order,ids=[h['id'] for h in rs],aggregate=roll(rs)))
    with output(out/'by-base-selection.jsonl.gz') as emit:
        for s in records(base/'selections.jsonl.gz'):emit(dict(key=s['key'],aggregate=roll([rows[i] for i in s['ids']])))
    states={}
    with output(out/'graphs.jsonl.gz') as emit:
        for g in records(base/'graphs.jsonl.gz'):
            h=rows[g['id']];state=states.setdefault(g['scope'],[0,0,Q(),Q()]);state[0]+=1
            if h['ev'] is not None:state[1]+=1;state[2]+=h['ev'];state[3]+=h['ev_bb']
            n,k,e,b=state
            emit(dict(scope=g['scope'],i=n,id=g['id'],known=k,unknown=n-k,ev=e if n==k else None,ev_bb=b if n==k else None,
                      known_chips=e if k else None,known_bb=b if k else None))
    manifest=dict(base_sha256=sha(base/'MANIFEST.json'),math_sha256=sha(math),program_sha256=sha(Path(__file__)),
                  math_status=dict(Counter(r['status'] for r in rows.values())),output_sha256={p.name:sha(p) for p in sorted(out.glob('*.gz'))})
    (out/'MANIFEST.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print(manifest)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('base',type=Path);p.add_argument('math',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();main(a.base,a.math,a.out)

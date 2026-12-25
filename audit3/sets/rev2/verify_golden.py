#!/usr/bin/env python3
"""Independent invariants of the frozen bundle, not a tracker comparison."""
from collections import Counter,defaultdict
from datetime import datetime
from fractions import Fraction as Q
import hashlib,gzip,json,sys
from pathlib import Path
def read(p):
    with gzip.open(p,'rt') as f:yield from map(json.loads,f)
def check(test,label):
    if not test:raise ValueError(label)
def verify(base,ev):
    for p in (base,ev):
        m=json.loads((p/'MANIFEST.json').read_text())
        for n,s in m['output_sha256'].items():check(hashlib.sha256((p/n).read_bytes()).hexdigest()==s,n)
    rows={r['id']:r for r in read(base/'hands.jsonl.gz')};ordered=sorted(rows,key=lambda i:(rows[i]['played'],i))
    keys={r['key']:r for r in read(base/'selections.jsonl.gz')}
    def cat(keys_):
        ids=[i for k in keys_ for i in keys[k]['ids']]
        check(Counter(ids)==Counter(ordered),keys_[:2])
    check(keys['all']['ids']==ordered,'chronology'); cat(['stage:Rush','stage:Final'])
    cat([k for k in keys if k.startswith('holding:')]);cat([k for k in keys if k.startswith('matrix:')])
    cat([k for k in keys if k.startswith('cross:')]);cat([k for k in keys if k.startswith('outcome:')])
    for key,r in keys.items():
        ids=r['ids'];check(len(ids)==len(set(ids))==r['aggregate']['n'],key+' duplicate/count')
        check(r['aggregate']['net']==sum(rows[i]['net'] for i in ids),key+' chips')
        if key.endswith(':forward'):check(ids==keys[key.removesuffix('forward')+'reverse']['ids'],key+' commute')
    pp=defaultdict(list)
    for r in read(base/'profiles-by-hand.jsonl.gz'):pp[r['id']].append(r)
    for i,rs in pp.items():
        check(len(rs)==len(set(r['player'] for r in rs))==rows[i]['seats'],i+' player identities')
        check(sum(r['net'] for r in rs)==0,i+' chip conservation')
        check([r['net'] for r in rs if r['player']=='Hero']==[rows[i]['net']],i+' Hero identity')
    sp=list(read(base/'sessions.jsonl.gz'))
    for b in ('gt','ge'):
        rs=[r for r in sp if r['rule']==b];check([i for r in rs for i in r['ids']]==ordered,'session partition '+b)
        ends={r['ids'][0] for r in rs[1:]}
        for old,new in zip(ordered,ordered[1:]):
            gap=(datetime.fromisoformat(rows[new]['played'])-datetime.fromisoformat(rows[old]['played'])).total_seconds()
            check((new in ends)==(gap>1800 if b=='gt' else gap>=1800),'gap inequality '+new)
    states={}
    for g in read(base/'graphs.jsonl.gz'):
        net,bb,sd,nd=states.get(g['scope'],(0,Q(),0,0));h=rows[g['id']]
        net+=h['net'];bb+=Q(str(h['net_bb']));sd+=h['net'] if h['showdown'] else 0;nd+=0 if h['showdown'] else h['net']
        check((net,bb,sd,nd)==(g['chips'],Q(str(g['bb'])),g['showdown'],g['nonshowdown']),g['id']+' cumulative')
        states[g['scope']]=net,bb,sd,nd
    ts=list(read(base/'tournaments.jsonl.gz'));check(Counter(i for t in ts for i in t['ids'])==Counter(ordered),'tournament partition')
    money=list(read(base/'finances.jsonl.gz'));tot=next(r for r in money if r['model']=='group' and r['key']=='all')
    nets=lambda ls:sum(Q(str(r['net'])) for r in ls)
    for f in ('last_observed_day','session_last_observed'):
        gs=[r for r in money if r['model']==f];check(nets(gs)==Q(str(tot['net'])),f+' net')
        check(Counter(t for r in gs for t in r['tournaments'])==Counter(tot['tournaments']),f+' once')
    joined=list(read(ev/'by-base-selection.jsonl.gz'));check({r['key'] for r in joined}==set(keys),'all raw selections carry EV coverage')
    for s in joined:check(s['aggregate']['known']+s['aggregate']['unknown']==len(keys[s['key']]['ids']),s['key']+' EV coverage')
    print(f'PASS: {len(ordered)} IDs, {len(keys)} raw queries, {len(ts)} tournaments, {len(pp)} conserved player ledgers, {len(states)} cumulative timelines')
if __name__=='__main__':verify(*map(Path,sys.argv[1:]))

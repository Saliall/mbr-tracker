"""Independent raw chip movements and hand-start stack bins; exercise public chart, table, history paths."""
from collections import Counter, defaultdict
from fractions import Fraction
import re

from audit2.gaps.archive_gate import handlist
from explorer import explore


def ledger(raw):
    body=raw.split('*** SUMMARY ***')[0];stack=int(re.search(r'^Seat \d+: Hero \(([\d,]+) in chips\)',body,re.M)[1].replace(',',''));bb=int(re.search(r'/([\d,]+)\(',body.splitlines()[0])[1].replace(',',''))
    paid=street=won=0
    for line in body.replace(',','').splitlines():
        if line.startswith(('*** FLOP','*** TURN','*** RIVER')):street=0
        m=re.match(r'Hero: (?:posts (the ante|small blind|big blind)|(calls|bets)) (\d+)',line)
        if m:
            x=int(m[3]);paid+=x;street+=x if m[1]!='the ante' else 0;continue
        m=re.match(r'Hero: raises \d+ to (\d+)',line)
        if m:target=int(m[1]);paid+=target-street;street=target;continue
        m=re.match(r'Uncalled bet \((\d+)\) returned to Hero$',line)
        if m:paid-=int(m[1]);street-=int(m[1]);continue
        m=re.match(r'Hero collected (\d+) from',line)
        if m:won+=int(m[1])
    return stack,bb,won-paid


def run(c,hands,stages):
    result=Counter();hand_band={};edges=[7.5,10,19,23.75,41];spec=dict(basis='hero',edges=edges);group=defaultdict(list)
    for i,(_,stamp,raw) in hands.items():
        stack,bb,net=ledger(raw);k=sum(stack>=x*bb for x in edges);group[stages[i],k].append((stamp,i,net,bb));hand_band[i]=k
    for st in ('rush','final'):
        q=dict(stage=st);report=explore(c,{**q,'stack_report':dict(spec=spec,mode='stacks')});rs={r['band']:r for r in report['rows']}
        for k,r in rs.items():
            picked=sorted(group[st,k]);expected=sum(Fraction(net,bb) for _,_,net,bb in picked);assert sum(v[2] for v in picked)==r['chips'],(st,k);assert abs(float(expected)-r['net_bb'])<1e-8
        for bands in ([0],[2,4],[5,1,3],[0,2,2]):
            picked=sorted(x for k in set(bands) for x in group[st,k]);sel={**q,'stack_filter':dict(spec=spec,cells=[dict(band=b) for b in bands])};assert handlist(c,sel)=={x[1] for x in picked};result['stack_union_lists']+=1
            for limit in (0,-25,1000):
                for chips in (False,True):
                    scope=picked[-(min(limit,len(picked)) if limit>0 else (len(picked)*-limit+99)//100):] if limit else picked
                    g=explore(c,{**sel,'graph_only':True,'graph_range':limit,'chips':chips,'breakdown':True,'stack_compare':spec});running=[Fraction(0)]
                    band_running={k:Fraction(0) for k in g['lines']};band_n=Counter();timeline=[dict(band_running)]
                    for stamp,i,net,bb in scope:
                        value=net if chips else Fraction(net,bb);running.append(running[-1]+value);k=hand_band[i]
                        band_n[k]+=1;band_running[k]+=value;timeline.append(dict(band_running))
                    assert g['n']==len(scope) and g['graph'][-1][0]==len(scope)
                    for x,net,_ in g['graph']:assert abs(net-float(running[x]))<1e-8;result['graph_points']+=1
                    for k,series in g['lines'].items():
                        assert g['line_counts'][k]==band_n[k]
                        assert len(series)==len(g['graph'])
                        for amt,(x,*_) in zip(series,g['graph']):assert abs(amt-float(timeline[x][k]))<1e-8;result['graph_band_points']+=1
                    result['graph_windows']+=1
    return result

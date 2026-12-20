"""Independent original-history stack oracle; only aggregate evidence is emitted."""
from collections import defaultdict
from fractions import Fraction
from contextlib import closing
import json,sys,re,math,hashlib
from store import connect
from explorer import explore,scope

edges=[5,10,15,20,30,40]
def band(stack,bb):
    if not stack or not bb or stack<=0 or bb<=0:return -1
    value=Fraction(stack,bb)
    return sum(value>=e for e in edges)
def digest(ids):return hashlib.sha256('\n'.join(sorted(ids)).encode()).hexdigest()
checks=[]
with closing(connect(sys.argv[1])) as c:
    roster=defaultdict(dict)
    for r in c.execute('SELECT hand_id,name,position,stack,folded FROM players'):roster[r[0]][r[1]]=tuple(r[2:])
    ledgers=defaultdict(dict)
    for r in c.execute("SELECT hand_id,stat,hits,opps FROM stats WHERE name='Hero'"):ledgers[r[0]][r[1]]=tuple(r[2:])
    for stage in ('rush','final'):
        hands=c.execute('SELECT id,raw,bb,net,ev,ev_status,board FROM hands WHERE stage=?',(stage,)).fetchall()
        for basis in ('hero','opponent'):
            spec=dict(basis=basis,edges=edges)
            if basis=='opponent':spec['role']='open'
            groups=defaultdict(list)
            for i,raw,bb,net,ev,coverage,board in hands:
                hero=roster[i]['Hero'];pos,stack,folded=hero
                if basis=='opponent':
                    src=raw.decode() if isinstance(raw,bytes) else raw
                    pre=src.split('*** HOLE CARDS ***')[-1].split('***')[0];actor=None
                    for who,action in re.findall(r'^([^\n:]+): (folds|calls|raises|checks|bets)\b',pre,re.M):
                        if action=='calls':break
                        if action=='raises':actor=who;break
                    v=roster[i].get(actor) if actor and actor!='Hero' else None
                    stack=min(stack,v[1]) if v and stack and v[1] else None
                b=band(stack,bb)
                w=ledgers[i].get('WTSD');kind='unknown'
                if w==(1,1) and not folded:kind='showdown'
                elif w==(0,1):kind='non_showdown'
                elif w is None and (folded==1 or (not folded and board=='[]' and all(p[2] for n,p in roster[i].items() if n!='Hero'))):kind='non_showdown'
                groups[pos or '',b].append((i,bb,net,ev,coverage,kind))
            d=explore(c,dict(stage=stage,stack_report=dict(spec=spec,mode='cross')));actual={(r['position'],r['band']):r for r in d['rows']}
            assert actual.keys()==groups.keys();count=0
            for (p,b),hs in groups.items():
                row=actual[p,b];assert row['n']==len(hs);count+=len(hs)
                for field,index in (('net_bb',2),('ev_bb',3)):
                    wanted=sum(Fraction(h[index])/h[1] for h in hs) if all(h[index] is not None and h[1]>0 for h in hs) else None
                    assert (row[field] is None) if wanted is None else math.isclose(row[field],float(wanted),abs_tol=1e-8)
                for cat in ('showdown','non_showdown','unknown'):
                    assert row[cat+'_n']==sum(h[5]==cat for h in hs)
                    wanted=sum(Fraction(h[2],h[1]) for h in hs if h[5]==cat)
                    assert math.isclose(row[cat+'_bb'],float(wanted),abs_tol=1e-8)
                stat=defaultdict(lambda:[0,0])
                for h in hs:
                    for k,(hits,opp) in ledgers[h[0]].items():stat[k][0]+=hits;stat[k][1]+=opp
                assert row['counts']=={k:v for k,v in stat.items() if v[1]>0}
                q,a=scope(dict(stage=stage,stack_filter=dict(spec=spec,cells=[dict(position=p,band=b)])))
                got={x[0] for x in c.execute('SELECT h.id'+q,a)};want={h[0] for h in hs};assert got==want
            old=explore(c,dict(stage=stage,profile_only=True));assert old['n']==d['total']['n']==len(hands)==count
            assert math.isclose(old['summary']['bb100'],d['total']['rate'],abs_tol=1e-8)
            assert math.isclose(old['summary']['evbb100'],d['total']['adjusted'],abs_tol=1e-8)
            assert old['stats']==d['total']['counts']
            checks.append(dict(stage=stage,basis=basis,hands=count,groups=len(groups),unknown=sum(len(v) for key,v in groups.items() if key[1]==-1),partition_sha256=digest([f'{p}:{b}:{h[0]}' for (p,b),hs in groups.items() for h in hs]),rate=d['total']['rate'],evbb100=d['total']['adjusted'],status='all group IDs, sums, showdown buckets, ledger counts and legacy totals match'))
print(json.dumps(checks,indent=2))

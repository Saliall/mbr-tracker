#!/usr/bin/env python3
"""Frozen raw-membership CLI. Standard library only, no product imports or database."""
import argparse, csv, gzip, hashlib, io, json, os, re, sys, tempfile
from collections import defaultdict, Counter
from contextlib import contextmanager
from datetime import datetime
from fractions import Fraction as Q
from pathlib import Path
from raw import parse
from additional import financials,role_stacks
from selections import test, queryplan, sorted_rows, totals

def friendly(x):
    if isinstance(x,Q):return int(x) if x.denominator==1 else str(x)
    raise TypeError(type(x))
def txt(x):return json.dumps(x,default=friendly,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
@contextmanager
def output(path):
    with path.open('wb') as f, gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0,compresslevel=6) as z, io.TextIOWrapper(z,encoding='utf-8',newline='\n') as w:
        yield lambda row:w.write(txt(row)+'\n')
def raw_input(path):
    with path.open(encoding='utf-8-sig') as f:
        buf=[]
        for line in f:
            if line.startswith('Poker Hand #') and buf:
                yield ''.join(buf).strip();buf=[]
            if buf or line.strip():buf.append(line)
        if buf:yield ''.join(buf).strip()
def summary_files(path):
    if not path:return {}
    res={}
    for p in sorted(path.glob('*.txt')):
        raw=p.read_text(encoding='utf8')
        for s in re.split(r'(?m)(?=^Tournament #)',raw):
            if not s.strip():continue
            t=re.match(r'Tournament #(\d+),',s)
            if not t:raise ValueError((p,'unexpected summary'))
            tid=t[1]
            if tid in res:raise ValueError(('duplicate summary',tid))
            amt=lambda x:Q(x.replace(',',''))
            b=re.search(r'^Buy-in:\s*(.+)$',s,re.M|re.I)
            costs=[amt(x) for x in re.findall(r'\$?([\d.,]+)',b[1])] if b else []
            prize=re.search(r'You received a total of \$([\d.,]*\d)',s)
            place=re.search(r'You finished the tournament in (\d+)',s)
            start=re.search(r'Tournament started (\d{4}/\d\d/\d\d \d\d:\d\d:\d\d)',s)
            res[tid]={'cost':sum(costs) if costs else None,'payout':amt(prize[1]) if prize else None,
                      'components':costs,'place':int(place[1]) if place else None,'start_time':start[1].replace('/','-') if start else None}
    return res
def partitions(rows):
    by=defaultdict(list)
    for row in rows:
        for f in ('stage','day','position','buyin','tournament','holding','bb','outcome','showdown'):
            by[(f,row[f])].append(row)
    return by
def sessions(hh,boundary):
    now=[];prev=None
    for h in hh:
        stamp=datetime.fromisoformat(h['played']);gap=(stamp-prev).total_seconds() if prev else None
        if gap is not None and (gap>1800 if boundary=='gt' else gap>=1800):
            yield now;now=[]
        now.append(h);prev=stamp
    if now:yield now
def emit_graph(scope,rows,emit,evmode):
    net=sd=non=0;bb=Q();ev=Q();ever_missing=False;unknown=0
    for n,h in enumerate(rows,1):
        net+=h['net'];bb+=h['net_bb']
        if h['showdown']:sd+=h['net']
        else:non+=h['net']
        result=dict(scope=scope,i=n,id=h['id'],played=h['played'],chips=net,bb=bb,showdown=sd,nonshowdown=non)
        if evmode:
            if h['ev'] is None:ever_missing=True;unknown+=1
            else:ev+=h['ev']
            result.update(ev_total=None if ever_missing else ev,ev_known_acc=ev if n>unknown else None,ev_unknown=unknown)
        emit(result)
def load_ev(paths):
    rows={}
    for p in paths:
        f=gzip.open(p,'rt') if p.suffix=='.gz' else p.open()
        with f:
            for line in f:
                obj=json.loads(line);hid=obj['id']
                if hid in rows:raise ValueError('duplicate EV '+hid)
                rows[hid]=obj
    return rows
def run(a):
    out=a.out
    if out.exists() and any(out.iterdir()):raise ValueError('refuses to modify an existing freeze: '+str(out))
    out.mkdir(parents=True,exist_ok=True)
    hh=[];hid=set();profile=defaultdict(list);evmap=load_ev(a.math);evmode=bool(a.math); summaries=summary_files(a.summaries)
    input_hashes={a.hands.name:sha(a.hands)}
    if a.summaries:
        for p in sorted(a.summaries.glob('*.txt')):input_hashes['summaries/'+p.name]=sha(p)
    for p in a.math:input_hashes['math/'+p.name]=sha(p)
    progress={}
    with output(out/'profiles-by-hand.jsonl.gz') as pe:
        for raw in raw_input(a.hands):
            h,players=parse(raw)
            if h['id'] in hid:raise ValueError('duplicate hand '+h['id'])
            hid.add(h['id']);hh.append(h)
            if evmode:
                v=evmap[h['id']]
                if h['net']!=Q(str(v['net'])) or h['bb']!=Q(str(v['bb'])):raise ValueError('independent net/bb disagreement '+h['id'])
                getq=lambda k:None if v[k] is None else Q(str(v[k]))
                h.update(ev=getq('ev_net'),ev_bb=getq('ev_bb'),ev_status=v['ev_status'])
                h['delta']=h['ev']-h['net'] if h['ev'] is not None else None
                h['delta_bb']=h['ev_bb']-h['net_bb'] if h['ev_bb'] is not None else None
            for player,p in players.items():
                pe({'id':h['id'],'stage':h['stage'],'tournament':h['tournament'],'player':player,**p})
                profile[player].append((h,p))
    if a.count!=None and len(hh)!=a.count:raise ValueError((len(hh),a.count))
    if evmode and set(evmap)!=hid:raise ValueError('math IDs do not equal HH IDs')
    if not hh:raise ValueError('no hands')
    hh=sorted_rows(hh,'played:asc')
    with output(out/'hands.jsonl.gz') as emit:
        for h in hh:emit(h)
    by=partitions(hh);idx={r['id']:i for i,r in enumerate(hh)}
    with output(out/'selections.jsonl.gz') as emit:
        keys=set()
        plan=list(queryplan(hh,False))+(list(queryplan(hh,True)) if evmode else [])
        for key,tree,order in plan:
            if key in keys:raise ValueError('duplicate key '+key)
            keys.add(key)
            rows=sorted_rows([h for h in hh if test(h,tree)],order)
            emit({'key':key,'where':tree,'order':order,'ids':[r['id'] for r in rows],'aggregate':totals(rows)})
        progress['query_count']=len(keys)
    with output(out/'sessions.jsonl.gz') as emit:
        for b in ('gt','ge'):
            groups=list(sessions(hh,b))
            for i,rs in enumerate(groups,1):
                start,finish=rs[0]['played'],rs[-1]['played'];ts=sorted({h['tournament'] for h in rs})
                emit(dict(rule=b,i=i,start=start,end=finish,duration_s=int((datetime.fromisoformat(finish)-datetime.fromisoformat(start)).total_seconds()),
                    ids=[h['id'] for h in rs],tournaments=ts,days=dict(Counter(h['day'] for h in rs)),stages=dict(Counter(h['stage'] for h in rs)),aggregate=totals(rs)))
            progress['sessions_'+b]=len(groups)
    with output(out/'graphs.jsonl.gz') as emit:
        emit_graph('all',hh,emit,evmode)
        for (f,v),rs in by.items():
            if f in ('stage','position','buyin'):emit_graph(f+':'+str(v),rs,emit,evmode)
    with output(out/'groups.jsonl.gz') as emit:
        for (f,v),rs in by.items():emit(dict(field=f,value=v,ids=[h['id'] for h in rs],aggregate=totals(rs)))
    with output(out/'profiles.jsonl.gz') as emit:
        for player,items in sorted(profile.items()):
            items.sort(key=lambda t:idx[t[0]['id']]);sets=defaultdict(list)
            for h,p in items:
                sets['all'].append((h,p))
                for f in ('position','holding'):
                    if p[f] is not None:sets[f+':'+p[f]].append((h,p))
                sets['stage:'+h['stage']].append((h,p))
                for k in ('pre','post','relative'):
                    for v in p[k]:sets[k+':'+v].append((h,p))
            for key,rs in sets.items():
                ids=[h['id'] for h,p in rs];n=len(ids)
                emit(dict(player=player,key=key,ids=ids,n=n,net=sum(p['net'] for h,p in rs),bb100=100*sum((p['net_bb'] for h,p in rs),Q())/n))
    with output(out/'tournaments.jsonl.gz') as emit:
        tids=sorted({h['tournament'] for h in hh})
        if summaries and set(tids)!=set(summaries):raise ValueError(('summary IDs',set(tids)^set(summaries)))
        for tid in tids:
            rs=by[('tournament',tid)];f=next((x for x in rs if x['stage']=='Final'),None)
            emit(dict(tournament=tid,ids=[h['id'] for h in rs],rush=[h['id'] for h in rs if h['stage']=='Rush'],
                final=[h['id'] for h in rs if h['stage']=='Final'],first_observed=rs[0]['played'],first_final=f['id'] if f else None,
                first_final_stack_bb=f['hero_bb'] if f else None,first_final_stack_chips=f['start'] if f else None,summary=summaries.get(tid),aggregate=totals(rs)))
    with output(out/'role-stacks.jsonl.gz') as emit:role_stacks(hh,emit)
    with output(out/'finances.jsonl.gz') as emit:financials(hh,summaries,sessions,emit)
    info=dict(format=1,hands=len(hh),players=len(profile),first=hh[0]['id'],last=hh[-1]['id'],input_sha256=input_hashes,
              program_sha256={f:sha(Path(__file__).parent/f) for f in ('run.py','raw.py','selections.py','additional.py','PROTOCOL.md','DEFINITIONS.md')},
              output_sha256={p.name:sha(p) for p in sorted(out.glob('*.gz'))},**progress)
    (out/'MANIFEST.json').write_text(json.dumps(info,indent=2,sort_keys=True)+'\n');print(txt({k:v for k,v in info.items() if not k.endswith('sha256')}))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--hands',type=Path,required=True)
    p.add_argument('--summaries',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--count',type=int)
    p.add_argument('--math',nargs='*',type=Path,default=[])
    run(p.parse_args())

#!/usr/bin/env python3
"""Raw HH/summary -> compressed, deterministic, exact expected rows and coverage-aware aggregates."""
from pathlib import Path
import argparse, csv, gzip, hashlib, json, os, re, subprocess, sys, tempfile
from collections import Counter, defaultdict
from fractions import Fraction as F
from ledgers import Engine, parse_hand, score, summary
HERE=Path(__file__).resolve().parent
def sha(data): return hashlib.sha256(data).hexdigest()
def js(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def dump(path,obj):path.write_text(js(obj)+'\n',encoding='utf-8')
def gzlines(path,rows):
    with path.open('wb') as out, gzip.GzipFile(filename='',fileobj=out,mode='wb',mtime=0,compresslevel=9) as z:
        for x in rows:z.write((js(x)+'\n').encode())
def groups(g,r):
    hero=r['hero'];bt=g['button'];ss=sorted(g['seats'],key=lambda p:(g['seats'][p]-bt)%g['cap'])
    idx=ss.index(hero);n=len(ss);eff=F(min(g['stacks'][hero],max(g['stacks'][q] for q in ss if q!=hero)),g['bb'])
    r['position_relative']=f'{n}:{idx}';r['effective_bb']=str(eff)
    r['holding']=None
    if hero in g['holes']:
        a,b=sorted(g['holes'][hero],key=lambda c:'AKQJT98765432'.index(c[0]));r['holding']=a[0]+b[0]+('' if a[0]==b[0] else ('s' if a[1]==b[1] else 'o'))
    band=next((str(x) for x in (3,5,8,10,12,15,20,30,50,100) if eff<x),'inf')
    return ['all','stage:'+r['stage'],'limit_cents:'+str(r['limit_cents']),'day:'+r['dt'][:10],
        'stage_limit:'+r['stage']+':'+str(r['limit_cents']),'seats_button_index:'+r['position_relative'],
        'eff_upper_exclusive:'+band,'holding:'+str(r['holding']),'stage_position:'+r['stage']+':'+r['position_relative']]
def hands_agg(rows):
    n=len(rows);tot=sum(r['net'] for r in rows);bb=sum((F(r['net_bb']) for r in rows),F())
    ev=[r for r in rows if r['ev_net'] is not None];evs=sum((F(r['ev_net']) for r in ev),F());evb=sum((F(r['ev_bb']) for r in ev),F());k=len(ev)
    w=sum(r['net']>0 for r in rows);s=sum(r['net'] for r in rows if r['showdown']);strict=[r for r in rows if r['strict_ev_net'] is not None]
    return dict(n=n,net=tot,net_bb=str(bb),bb100=str(100*bb/n) if n else None,net_chips_per_hand=str(F(tot,n)) if n else None,
        won_net_positive=w,pct_net_positive=str(F(100*w,n)) if n else None,chip_ev_covered=str(evs) if k else None,chip_ev_full=str(evs) if k==n and n else None,
        ev_bb_covered=str(evb) if k else None,ev_bb100_covered=str(100*evb/k) if k else None,ev_bb100_full=str(100*evb/k) if k==n and n else None,
        ev_chip_per_covered=str(evs/k) if k else None,ev_covered=k,ev_missing=n-k,ev_status=dict(Counter(r['ev_status'] for r in rows)),
        strict_ev_covered=len(strict),strict_ev_chip_covered=str(sum((F(r['strict_ev_net']) for r in strict),F())) if strict else None,
        strict_ev_bb100_covered=str(100*sum((F(r['strict_ev_net'])/r['bb'] for r in strict),F())/len(strict)) if strict else None,
        showdown_net=s,nonshowdown_net=tot-s,paid=sum(r['paid'] for r in rows),collected=sum(r['collected'] for r in rows),refund=sum(r['refund'] for r in rows))
def financial_agg(ts):
    c=[t for t in ts if t['net_cents'] is not None];r=[t['place'] for t in ts if t['place'] is not None];cost=sum(t['cost_cents'] for t in c);win=sum(t['payout_cents'] for t in c);n=len(c);net=win-cost
    return dict(count=len(ts),known_cash_count=n,covered_cost_cents=cost if n else None,covered_payout_cents=win if n else None,covered_net_cents=net if n else None,
        components_cents={k:(str(sum((F(t[k]) for t in ts),F())) if ts and all(t[k] is not None for t in ts) else None)
            for k in ('main_entry_cents','fee_cents','bounty_entry_cents','rank_line_cents','bounty_payout_cents')},
        roi_pct_covered=str(F(100*net,cost)) if cost else None,roi_pct_full=str(F(100*net,cost)) if cost and n==len(ts) else None,
        mean_outlay_cents_covered=str(F(cost,n)) if n else None,mean_result_cents_covered=str(F(net,n)) if n else None,
        mean_payout_cents_covered=str(F(win,n)) if n else None,ranks=dict(Counter(r)),first=sum(a==1 for a in r),top3=sum(a<=3 for a in r),
        other=sum(a>3 for a in r),rank_covered=len(r),avg_place=str(F(sum(r),len(r))) if r else None)
def blocks(path):
    chunk=[]
    for line in path.open(encoding='utf-8-sig'):
        if line.startswith('Poker Hand #') and chunk:
            yield ''.join(chunk);chunk=[]
        if line.strip() or chunk:chunk.append(line)
    if chunk:yield ''.join(chunk)
def run(corpus,out,exe,expected_n=10000,smoke=0):
    out.mkdir(parents=True,exist_ok=True);engine=Engine(exe);data=[];buckets=defaultdict(list);ids=set()
    try:
        for b in blocks(corpus/'hands.txt'):
            g=parse_hand(b);r=score(g,engine);assert r['id'] not in ids;ids.add(r['id'])
            for k in groups(g,r):buckets[k].append(r)
            data.append(r)
            if len(data)%1000==0:print(f'parsed {len(data)}',file=sys.stderr,flush=True)
            if smoke and len(data)>=smoke:break
    finally:engine.close()
    if not smoke:assert len(data)==expected_n,(len(data),expected_n)
    data.sort(key=lambda r:r['id']);ts=[];sources={};by_t=defaultdict(list)
    for r in data:by_t[r['tournament']].append(r)
    for s in sorted((corpus/'summaries').glob('*.txt')):
        raw=s.read_bytes();t=summary(raw.decode('utf-8-sig'));rr=sorted(by_t[t['tournament']],key=lambda r:(r['dt'],r['id']))
        first=next((r for r in rr if r['stage']=='Final'),None)
        t['observed']=dict(hands=len(rr),rush=sum(r['stage']=='Rush' for r in rr),final=sum(r['stage']=='Final' for r in rr),
            first_hand=rr[0]['id'] if rr else None,last_hand=rr[-1]['id'] if rr else None,first_final_id=first['id'] if first else None,
            first_observed_final_stack=first['players']['Hero'][0] if first else None,
            first_observed_final_stack_bb=str(F(first['players']['Hero'][0],first['bb'])) if first else None,
            net=sum(r['net'] for r in rr),by_stage_net={stage:sum(r['net'] for r in rr if r['stage']==stage) for stage in ('Rush','Final')})
        ts.append(t);sources[s.name]=sha(raw)
    ts.sort(key=lambda t:int(t['tournament']))
    assert len(ts)==len({t['tournament'] for t in ts})
    if not smoke:assert {r['tournament'] for r in data}=={t['tournament'] for t in ts}
    gzlines(out/'hands.jsonl.gz',data);gzlines(out/'finance.jsonl.gz',ts)
    by_cash=defaultdict(list)
    for t in ts:
        for key in ['all','day:'+str(t['start'])[:10],'limit_cents:'+str(t['limit_cents'])]:by_cash[key].append(t)
    dump(out/'aggregates.json',dict(hands={k:hands_agg(v) for k,v in sorted(buckets.items())},
        money={k:financial_agg(v) for k,v in sorted(by_cash.items())},empty_hands=hands_agg([]),empty_money=financial_agg([])))
    dump(out/'manifest.json',dict(input_hands_sha256=sha((corpus/'hands.txt').read_bytes()),input_summary_sha256=sources,input_hand_count=len(data),
        summary_count=len(ts),distinct_hist_queries=engine.hist.cache_info().misses,enumerated_runouts=engine.enumerated,
        outputs={p.name:sha(p.read_bytes()) for p in (out/'hands.jsonl.gz',out/'finance.jsonl.gz',out/'aggregates.json')},
        source={n:sha((HERE/n).read_bytes()) for n in ('build.py','ledgers.py','runout.cpp','PREREG.md')},
        order='hands lexical raw ID; tournaments numeric ID',currency='USD cents',rates='all ratios exact reduced rational strings; missing numeric=null'))
    print(js(dict(hands=len(data),tournaments=len(ts),output=out.as_posix(),compared=False)))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('corpus',type=Path);a.add_argument('output',type=Path);a.add_argument('--expected-n',type=int,default=10000);a.add_argument('--smoke',type=int,default=0);a.add_argument('--engine',type=Path);p=a.parse_args()
    with tempfile.TemporaryDirectory() as d:
        exe=p.engine.resolve() if p.engine else Path(d)/'runout'
        if not p.engine:subprocess.run(['c++','-std=c++17','-O3',str(HERE/'runout.cpp'),'-o',str(exe)],check=True)
        subprocess.run([str(exe),'--selftest'],check=True);run(p.corpus,p.output,exe,p.expected_n,p.smoke)

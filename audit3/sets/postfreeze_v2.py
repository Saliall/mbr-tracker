#!/usr/bin/env python3
"""Contract-adapted diagnostics AFTER comparing immutable V2; no replaced oracle.
No application imports, database queries, or product calculations. Actual files
provide accepted IDs and selected output IDs. Alternate predicates use the
raw-derived frozen ledgers and published interface semantics."""
import argparse,gzip,json
from collections import defaultdict,Counter
from datetime import datetime
from fractions import Fraction as Q
from pathlib import Path
def records(p):
    with gzip.open(p,'rt')as f:yield from map(json.loads,f)
def alias(h,p):
    x=p['position'];n=h['seats'];s=h['stage']
    if x=='SB' and n==2 and s=='Final':return 'BTN/SB'
    if x=='HJ' and n==5 and s=='Rush':return 'UTG'
    if x=='LJ' and s=='Final':return {7:'UTG+1',8:'MP',9:'MP+1'}.get(n,x)
    return x
def decision_rel(h,pp):
    forced=Counter({n:p['paid']+p['returned'] for n,p in pp.items()})
    for s,n,k,d,to,tc,push,pot in h['actions']:forced[n]-=d
    paid=forced.copy();folded=set();result=set();street=None;wager=None
    order=h['players'][1:]+h['players'][:1]
    for s,n,k,d,to,tc,push,pot in h['actions']:
        if s!=street:street=s;wager=None
        active={a for a in pp if a not in folded and paid[a]<pp[a]['start']}
        scope=wager if wager and tc>0 else active
        if n=='Hero' and s!='preflop' and n in active and len(scope)>=2 and n in scope:
            a=[x for x in order if x in scope];pos='oop' if n==a[0] else 'ip' if n==a[-1] else 'middle';result.add(s+':'+pos)
        if k in ('bets','raises'):wager=set(active)
        if k=='folds':folded.add(n)
        paid[n]+=d
    return sorted(result)
def cold_hit(h,pp,posted):
    dvol=Counter({n:0 for n in pp});folded=set();forced=Counter({n:p['paid']+p['returned'] for n,p in pp.items()})
    for a in h['actions']:forced[a[1]]-=a[3]
    pays=forced.copy();street=Counter(posted);raises=0;pending=set();lastinc=h['bb'];price=h['bb'];acted={}
    for s,n,k,d,to,tc,ai,pot in h['actions']:
        if s!='preflop':break
        live=set(pp)-folded
        if n=='Hero' and k=='calls' and d>0 and raises==1 and dvol[n]==0:
            def beyond(a):return pp[a]['start']-pays[a]>max(0,price-street[a])
            behind=[a for a in pending-{n} if a in live and beyond(a) and (a not in acted or price-acted[a]>=lastinc) and any(b!=a and b in live and beyond(b) for b in live)]
            if behind:return True
        if k=='folds':folded.add(n)
        if k=='raises':
            raises+=1;inc=to-price
            if inc>=lastinc:lastinc=inc
            price=to;pending=live-{n}
        else:pending.discard(n)
        acted[n]=price;pays[n]+=d;dvol[n]+=d;street[n]=to
    return False
def alternate(h,pp,posted):
    hero='Hero'; stage=h['stage'];roles=defaultdict(set);roles['any']=set(pp);roles['sole']=set(pp)
    raises=[];limps=[];calls=[];folded=set();direct=False;rejam=False;push=False
    for s,n,k,d,to,tc,ai,pot in h['actions']:
        if s!='preflop':break
        if k=='folds':folded.add(n)
        if k=='calls' and d>0:
            if not raises:limps.append(n);roles['limp'].add(n)
            else:
                roles['call'].add(n);last,_,last_ai=raises[-1]
                if last_ai:
                    roles['reply'].add(n)
                    if n==hero and len(set(pp)-folded)==2:direct=True
            calls.append(n)
        if k=='raises':
            if ai and n==hero and len(raises)==1 and not limps and not calls and not raises[0][-1]:rejam=True
            if not raises:
                roles['first'].add(n)
                if not limps:roles['open'].add(n)
            elif len(raises)==1:roles['3bet'].add(n)
            elif len(raises)==2:roles['4bet'].add(n)
            roles['last']={n};raises.append((n,to,ai))
        if ai and k in ('calls','raises','bets'):roles['push'].add(n);push|=n==hero
    allfold={a[1] for a in h['actions'] if a[2]=='folds'}
    committed=any(p['paid']==p['start'] and p['start']>0 and n not in allfold for n,p in pp.items())
    rh=dict(h);rh['allin']=committed;rh['position']=alias(h,pp[hero]);rh['limped']=not raises and bool(limps)
    rh['pre']=[tag for tag in h['pre'] if tag not in ('open','push','rejam','call_direct_push')]
    for tag,on in [('open',hero in roles['open']),('push',push),('rejam',rejam),('call_direct_push',direct)]:
        if on:rh['pre'].append(tag)
    rh['roles']=list(k for k,ns in roles.items() if hero in ns)
    rh['role_keys']=[]
    for k,names in roles.items():
        others=names-{hero}
        if len(others)==1:rh['role_keys'].append(k+':unique')
        if len(others)>1:rh['role_keys'].append(k+':ambiguous')
        # Position constraint is added before ambiguity resolution, only role sole
        # requires one table opponent independently of candidate position.
        if k in ('sole','any') and len(others)!=1:continue
        pos=Counter(alias(h,pp[n]) for n in others)
        rh['role_keys'].extend(k+':'+p for p,c in pos.items() if c==1)
    rh['vs_positions']=[alias(h,pp[n]) for n in pp if n!=hero] if len(pp)==2 else []
    rh['relative']=decision_rel(h,pp)
    rh['pre']=[tag for tag in rh['pre'] if tag!='cold_call']+(['cold_call'] if cold_hit(h,pp,posted) else [])
    return rh
def evaluate(tree,h):
    if isinstance(tree,dict):
        if 'and' in tree:return all(evaluate(t,h) for t in tree['and'])
        if 'or' in tree:return any(evaluate(t,h) for t in tree['or'])
        return not evaluate(tree['not'],h)
    f,op,v=tree;x=h.get(f)
    if op=='has':return v in x
    if op=='eq':return x==v
    if f in ('effective_bb','hero_bb','net_bb','buyin','ev','delta','net'):x=Q(str(x));v=Q(str(v))
    if op=='ge':return x>=v
    if op=='lt':return x<v
    if op=='le':return x<=v
    if op=='gt':return x>v
    raise ValueError(tree)
def main(base,run,output,corpus,label):
    import re
    posts={}
    for block in corpus.read_text().split('\n\n'):
        m=re.match('Poker Hand #([^:]+)',block)
        if m:posts[m[1]]={name:int(v.replace(',','')) for name,v in re.findall(r'(?m)^(.+): posts (?:small|big) blind ([\d,]+)',block)}
    hs={h['id']:h for h in records(base/'hands.jsonl.gz')};pp=defaultdict(dict)
    for p in records(base/'profiles-by-hand.jsonl.gz'):pp[p['id']][p['player']]=p
    actual={x['id']:x for x in records(run/(label+'-capture')/'hands.jsonl.gz')}
    accepted=set(actual);alternates={i:alternate(hs[i],pp[i],posts[i]) for i in accepted}
    gold={r['key']:r for r in records(base/'selections.jsonl.gz')}
    selections={x['key']:x for i in range(4) for x in records(run/(label+'-checks')/f'sets{i}'/'actual_ids.jsonl.gz')}
    rows=[];scoped=Counter()
    for k,x in selections.items():
        obs={i for ids in x['ids'].values() for i in ids};full=set(gold[k]['ids']);exp=full&accepted
        missing=exp-obs;extra=obs-exp
        if not (missing or extra):scoped['raw_equal']+=1;continue
        status='not_adapted';post=None
        if k.startswith(('position:','cross:','role:','roles:','allin:','limped:','vs_positions:','relative:')) or k in ('pre:open','pre:push','pre:rejam','pre:call_direct_push','pre:cold_call','tree:union-position'):
            alt={i for i,h in alternates.items() if evaluate(gold[k]['where'],h)}
            post=dict(missing=sorted(alt-obs),extra=sorted(obs-alt))
            status='alternative_matches' if alt==obs else 'alternative_residual'
        elif k in ('post:turn:missed_cbet','post:river:missed_cbet'):status='not_exposed_on_declared_street'
        elif k.startswith('relative:'):status='static_vs_decision_prefix'
        elif k=='pre:cold_call':status='different_declared_cold_call'
        scoped[status]+=1
        rows.append(dict(key=k,missing_accepted=sorted(missing),extra_accepted=sorted(extra),rejected_gold=len(full-accepted),diagnosis=status,alternative=post))
    surfaces={r['surface']:r['payload'] for r in records(run/(label+'-capture')/'ui_bridge.jsonl.gz')}
    graph_checks=[]
    for s in ('Rush','Final'):
        h=sorted([hs[i] for i in accepted if hs[i]['stage']==s],key=lambda x:(x['played'],x['id']))
        cps=[0];bbs=[Q()];sd=ns=0
        for r in h:
            cps.append(cps[-1]+r['net']);bbs.append(bbs[-1]+Q(str(r['net_bb'])))
            sd+=r['net'] if r['showdown'] else 0;ns+=r['net'] if not r['showdown'] else 0
        for suffix,expected in [('',cps),('-bbgraph',bbs)]:
            surface=surfaces[s.lower()+suffix];bad=[]
            for n,v,e in surface['graph']:
                if n>=len(expected) or abs(float(expected[n])-v)>1e-6:bad.append([n,str(expected[n]),v])
            graph_checks.append(dict(surface=s+suffix,points=len(surface['graph']),mismatches=bad,terminal=str(expected[-1]),sd=sd,ns=ns,
                actual_sd=surface.get('breakdown',{}).get('showdown',[None])[-1],actual_ns=surface.get('breakdown',{}).get('non_showdown',[None])[-1]))
    tids={r['tournament']:r for r in records(base/'tournaments.jsonl.gz')}
    ordered=sorted(tids,key=lambda t:(tids[t]['summary']['start_time'],t));groups=[]
    for t in ordered:
        if not groups or (datetime.fromisoformat(tids[t]['summary']['start_time'])-datetime.fromisoformat(tids[groups[-1][-1]]['summary']['start_time'])).total_seconds()>1800:groups.append([])
        groups[-1].append(t)
    observed={s['id']:s for s in surfaces['sessions']['sessions']};sdiff=[]
    for ts in groups:
        t=ts[0];ids=[i for y in ts for i in tids[y]['ids'] if i in accepted]
        start=tids[t]['summary']['start_time'];end=max(hs[i]['played'] for i in ids) if ids else None
        prof=sum((Q(str(tids[y]['summary']['payout']))-Q(str(tids[y]['summary']['cost'])))*100 for y in ts)
        expected=dict(hands=len(ids),tournaments=len(ts),start=start.replace('-','/'),end=end.replace('-','/') if end else None,
                      profit=int(prof),duration=int((datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()) if end else None)
        got=observed.get(t)
        if got is None or any(got[k]!=v for k,v in expected.items()):sdiff.append(dict(id=t,expected=expected,actual=got))
    result=dict(accepted=len(accepted),rejected=len(hs)-len(accepted),raw_keys=len(selections),class_counts=dict(scoped),
        rows=rows,graphs=graph_checks,sessions=dict(expected=len(groups),observed=len(observed),differences=sdiff))
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    print({k:v for k,v in result.items() if k not in ('rows','graphs','sessions')},'graphs',[(x['surface'],len(x['mismatches'])) for x in graph_checks],
          'sessions',len(groups),len(observed),'different',len(sdiff))
    print('residual:',[(r['key'],len(r['alternative']['missing']),len(r['alternative']['extra'])) for r in rows if r['diagnosis']=='alternative_residual'])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('base',type=Path);p.add_argument('run',type=Path);p.add_argument('output',type=Path);p.add_argument('corpus',type=Path);p.add_argument('label');a=p.parse_args();main(a.base,a.run,a.output,a.corpus,a.label)

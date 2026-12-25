"""Cross-check actual transport/Qt against preregistered independent sources."""
import argparse
import collections
import json
from pathlib import Path
import re
from auditio import digest,gzwrite,readcsv,readj,writej
from diff import Ledger,exact_ids


def surfaces(s,m,stats,actual,l,qt):
    E={r['id']:r for r in readj(s/'hands.jsonl.gz')};em={r['id']:r for r in readj(m/'hands.jsonl.gz')};ui={r['surface']:r['payload'] for r in readj(actual/'ui_bridge.jsonl.gz')}
    ag=json.loads((m/'aggregates.json').read_text()); f=ag['money']['all'];af=ui['finance']; at=af['total']
    for k,j in [('count','known_cash_count'),('cost','covered_cost_cents'),('payout','covered_payout_cents'),('profit','covered_net_cents'),('roi','roi_pct_covered'),('average','mean_result_cents_covered')]:l.num('finance:total',k,f[j],at[k])
    l.eq('finance:archive','count',f['count'],af['known'])
    trs={r['tournament']:r for r in readj(actual/'tournaments.jsonl.gz')};et=list(readj(m/'finance.jsonl.gz'));exact_ids(l,'finance-tournaments',[r['tournament'] for r in et],list(trs),False)
    for e in et:
        k=e['tournament'];a=trs.get(k)
        if a:
            evidence=json.loads(a['evidence']) if a['evidence'] else [None]*4
            for key,actualv in [('cost_cents',a['cost']),('payout_cents',a['payout']),('place',evidence[3]),('start',evidence[1]),('players',evidence[2])]:l.eq('finance:'+key,k,e[key],actualv)
    layers={r['id']:r for r in readj(actual/'settled_layers.jsonl.gz')}
    for h,e in em.items():
        a=layers.get(h,{'layers':[],'unmatched':{}});l.eq('settlement:pot-count',h,len(e['layers']),len(a['layers']));l.eq('settlement:unmatched',h,{},a['unmatched'])
        for i,(el,al) in enumerate(zip(e['layers'],a['layers'])):
            l.eq('settlement:amount',[h,i],el['amount'],al['amount']);l.eq('settlement:eligible',[h,i],sorted(el['eligible']),sorted(al['eligible']))
    names=[line.split('\t')[0] for line in Path(__file__).with_name('stat-names.tsv').read_text().splitlines()[1:]]
    matrix=collections.defaultdict(lambda:[0,0,0]);facts=collections.defaultdict(lambda:[0,0]);pos=collections.defaultdict(lambda:[0,0])
    for h,r in E.items():
        if r['holding']:
            cell=matrix[r['stage'].lower(),'@sample',r['holding']];cell[0]+=1;cell[1]+=1;cell[2]+=1
    for r in readcsv(stats/'hand_player.csv.gz'):
        if r['player']!='Hero' or r['metric'] not in names:continue
        h=E[r['hand_id']];st=h['stage'].lower();k=r['metric'];hit,opp=int(r['hits']),int(r['opportunities'])
        fk=facts[st,k];fk[0]+=hit;fk[1]+=opp;pk=pos[st,h['position'],k];pk[0]+=hit;pk[1]+=opp
        if h['holding']:
            cell=matrix[st,k,h['holding']];cell[0]+=hit;cell[1]+=opp;cell[2]+=1
    sg=collections.defaultdict(dict)
    for g in readj(s/'graphs.jsonl.gz'):
        if g['scope'].startswith('stage:'):sg[g['scope'][6:].lower()][g['i']]=g
    evgraph=s.parent/s.name.replace('frozen','frozen-ev',1)/'graphs.jsonl.gz'
    if evgraph.is_file():
        for g in readj(evgraph):
            if g['scope'].startswith('stage:'):sg[g['scope'][6:].lower()][g['i']]['ev_total']=g['ev']
    for st in ('rush','final'):
        e=ag['hands']['stage:'+st.title()];a=ui[st];aa=a['summary'];p=ui[st+'-profile'];stageE={k:v for k,v in E.items() if v['stage'].lower()==st}
        for j,k in [('n','n'),('net','chips'),('bb100','bb100'),('ev_missing','unresolved'),('chip_ev_full','ev'),('ev_bb100_full','evbb100')]:
            for fam,src in [('overview',aa),('profile',p['summary'])]:l.num(fam+':'+k,st,e[j],src[k],absolute=1e-7)
        for code,curve in [('chips',a['graph']),('bb',ui[st+'-bbgraph']['graph'])]:
            xx=[row[0] for row in curve];n=aa['n'];step=max(1,(n+899)//900);contract=[0]+list(range(step,n+1,step));contract+=([n] if contract[-1]!=n else []);l.eq('graph:x-index-contract',[st,code],contract,xx)
        for i,net,ev in a['graph']:
            if i==0:continue
            point=sg[st].get(i,{})
            l.num('graph:net',[st,i],point.get('chips'),net)
            if 'ev_total' in point:l.num('graph:strict-ev',[st,i],point['ev_total'],ev)
        for i,bb,_ in ui[st+'-bbgraph']['graph']:
            if i:l.num('graph:bb',[st,i],sg[st].get(i,{}).get('bb'),bb)
        for k,what in [('showdown','showdown'),('nonshowdown','non_showdown')]:
            for (i,*_),v in zip(a['graph'],a['breakdown'][what],strict=True):
                if i:l.num('graph:'+k,[st,i],sg[st].get(i,{}).get(k),v)
        for k in names:
            for surface,src in [('ui:stats',a),('profile:stats',p)]:l.eq(surface,[st,k],facts[st,k],src['stats'].get(k,[0,0]))
        for pkey in sorted(set(r['position'] for r in stageE.values())|set(r['position'] for r in a['positions'])):
            actualpos=next((r for r in a['positions'] if r['position']==pkey),{})
            for k in names:l.eq('position:stats',[st,pkey,k],pos[st,pkey,k],actualpos.get('counts',{}).get(k,[0,0]))
        for k in ['@sample',*names]:
            cells=ui[st+'-matrix'][k]['classes'];labels=set(cells)|{hh for phase,stat,hh in matrix if phase==st and stat==k}
            for hh in sorted(labels):
                cc=cells.get(hh,{});l.eq('ui:matrix',[st,k,hh],matrix[st,k,hh],[cc.get(x,0) for x in ('hits','opportunities','hands')])
        for q in qt:
            if not q.get('rendered'):l.eq('qt:rendered',st,True,False);continue
            z=q[st.title()]['ids'];ex=sorted(stageE,key=lambda h:(-int(stageE[h]['played'].replace('-','').replace(' ','').replace(':','')),h));exact_ids(l,'qt:'+st,ex,z)
    sess=ui['sessions']['sessions'];se=[e for e in readj(s/'sessions.jsonl.gz') if e['rule']=='gt'];l.eq('sessions:count','primary',len(se),len(sess))
    for i,(e,a) in enumerate(zip(se,reversed(sess))):
        for k,actualval in [('duration_s',a['duration']),('start',a['start'].replace('/','-')),('end',a['end'].replace('/','-') if a['end'] else None)]:l.eq('sessions:'+k,i,e[k],actualval)
        l.eq('sessions:hands',i,len(e['ids']),a['hands']);l.eq('sessions:tournaments',i,len(e['tournaments']),a['tournaments'])
    for q in qt:
        if not q.get('rendered'):continue
        cols=q['finance'][-1][1:];factor=[1,100,100,100,1,100]
        for s0,k,t in zip(cols,['count','cost','payout','profit','roi','average'],factor,strict=True):
            value=re.sub(r'[^0-9.,+\-]','',s0.replace('−','-')).replace(',','.')
            if value and value.count('.')>1:value=value.replace('.','',value.count('.')-1)
            n=float(value)*t if value else None
            l.num('qt:finance',k,at[k],n,absolute=0.005001*t)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('sets','math','stats','actual','out'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--qt',type=Path,nargs='*',default=[]);x=p.parse_args();x.out.mkdir(parents=True,exist_ok=False)
    with gzwrite(x.out/'differences.jsonl.gz') as f:
        l=Ledger(f);surfaces(x.sets,x.math,x.stats,x.actual,l,[json.loads(p.read_text()) for p in x.qt])
    writej(x.out/'summary.json',dict(checked=l.checked,mismatches=l.counts,total=sum(l.counts.values()),difference_digest=digest(x.out/'differences.jsonl.gz')));print('checks',sum(l.checked.values()),'differences',sum(l.counts.values()));return int(bool(l.counts))

if __name__=='__main__':raise SystemExit(main())

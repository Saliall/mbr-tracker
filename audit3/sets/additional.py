"""Role-bound effective stacks and explicit financial time attribution."""
from fractions import Fraction as Q
from collections import defaultdict

def role_stacks(hh,emit):
    groups=defaultdict(list)
    for h in hh:
        for role,info in h['role_context'].items():
            v=info['effective_bb']; b=info['state'] if v is None else next((str(u) for u in (5,10,15,20,30,50) if v<u),'inf')
            keys=[(role,'all',None,b),(role,h['stage'],None,b)]
            if info['position'] is not None:keys.append((role,h['stage'],info['position'],b))
            for k in keys:groups[k].append(h)
    for (role,stage,pos,b),rs in groups.items():
        emit(dict(role=role,stage=stage,opponent_position=pos,upper_bb_or_status=b,ids=[r['id'] for r in rs],n=len(rs),
            net=sum(r['net'] for r in rs),bb100=100*sum((r['net_bb'] for r in rs),Q())/len(rs)))
def financials(hh,summaries,sessions,emit):
    by=defaultdict(list);groups=defaultdict(list)
    for h in hh:by[h['tournament']].append(h)
    for t,rs in by.items():
        su=summaries.get(t);f=next((x for x in rs if x['stage']=='Final'),None)
        keys=['all','final' if f else 'rush_only','buyin:'+str(rs[0]['buyin'])]
        if f:keys.append('first_final:upper:'+str(next((u for u in (5,10,15,20,30,50,100) if f['hero_bb']<u),'inf')))
        if su and su['place'] is not None:keys+=['place:'+str(su['place']),'top3:'+str(su['place']<=3)]
        for k in keys:groups[k].append(t)
    def group(model,k,ts):
        known=[t for t in ts if t in summaries and all(summaries[t][f] is not None for f in ('cost','payout','place'))]
        c=sum((summaries[t]['cost'] for t in known),Q());w=sum((summaries[t]['payout'] for t in known),Q());exact=len(ts)==len(known)
        emit(dict(model=model,key=k,tournaments=ts,known_ids=known,coverage=len(known),n=len(ts),cost=c if exact else None,payout=w if exact else None,
            net=w-c if exact else None,roi_pct=100*(w-c)/c if c and exact else None,place1=sum(summaries[t]['place']==1 for t in known),
            top3=sum(summaries[t]['place']<=3 for t in known)))
    for k,ts in groups.items():group('group',k,ts)
    ordered=sorted(by,key=lambda t:(by[t][-1]['played'],by[t][-1]['id']));days=defaultdict(list);acc=Q();known=0
    for i,t in enumerate(ordered,1):
        h=by[t][-1];su=summaries.get(t);days[h['day']].append(t)
        if su and su['cost'] is not None and su['payout'] is not None:acc+=su['payout']-su['cost'];known+=1
        emit(dict(model='cumulative_by_last_observed',key=t,tournament=t,hand=h['id'],index=i,known=known,net=acc if i==known else None))
    for day,ts in days.items():group('last_observed_day',day,ts)
    for i,rs in enumerate(sessions(hh,'gt'),1):
        ids={r['id'] for r in rs};group('session_last_observed',str(i),[t for t in ordered if by[t][-1]['id'] in ids])

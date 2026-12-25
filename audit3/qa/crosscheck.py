"""Cross-check selected independent-oracle outputs against the third raw-only implementation."""
import argparse,csv,gzip,json,re,hashlib
from collections import Counter
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path
from validate import blobs,parse,financial
def rows(p):return map(json.loads,gzip.open(p,'rt'))
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--corpus',type=Path,required=True);a.add_argument('--math',type=Path,required=True);a.add_argument('--stats',type=Path,required=True);a.add_argument('--sets',type=Path,required=True);a.add_argument('--spots',type=Path,required=True);a.add_argument('--out',type=Path,required=True);arg=a.parse_args()
 counts=Counter();errors=Counter();examples=[];T={};sig=[]
 def eq(k,item,x,y):
    counts[k]+=1
    if x!=y:
        errors[k]+=1
        if len(examples)<40:examples.append([k,item,str(x),str(y)])
 M={v['id']:v for v in rows(arg.math/'hands.jsonl.gz')};S={v['id']:{k:v[k] for k in ('net','paid','pot','bb','players','board','hero_cards','stage','collected')} for v in rows(arg.sets/'hands.jsonl.gz')}
 wanted={'VPIP','PFR','WTSD','WTSD postflop','W$SD','WWSF'}
 for x in csv.DictReader(gzip.open(arg.stats/'hand_player.csv.gz','rt')):
    if x['metric'] in wanted:T[x['hand_id'],x['player'],x['metric']]=(int(x['hits']),int(x['opportunities']))
 for f,b in blobs([arg.corpus/'hands.txt']):
    for h in re.split(r'(?m)(?=^Poker Hand #)',b):
        if not h.strip():continue
        r=parse(h);i=r['hid'];sig.append(i);m=M[i];s=S[i]; total=sum(r['put'].values());won=r['winners'];live=set(r['initial'])-set(r['folded'])
        eq('math roster',i,set(m['players']),set(r['initial']))
        for n in r['initial']:
            z=m['players'][n];eq('math player stack/net paid/gross award',i,[r['initial'][n],r['put'].get(n,0),won.get(n,0)],[z[0],z[3],z[4]])
            pre={k for t,p,k,v in r['actions'] if t==1 and p==n}
            flop=len(r['board'])>=3 and 'fold' not in pre
            showdown=len(live)>1 and n in live; collected=bool(won.get(n,0))
            exp={'VPIP':(bool(pre & {'call','raise'}),1),'PFR':('raise' in pre,1),
                'WTSD':(showdown,flop),'WTSD postflop':(showdown,flop),'W$SD':(collected and showdown,showdown),'WWSF':(flop and collected,flop)}
            for k,v in exp.items():eq('stat '+k,(i,n),v,T.get((i,n,k),(0,0)))
        fields=[('paid',r['put'].get('Hero',0)),('net',r['nets']['Hero']),('collected',won.get('Hero',0)),('bb',r['bb']),('pot',total),('stage',{5:'Rush',9:'Final'}[r['cap']])]
        for k,v in fields:eq('math '+k,i,v,m[k]);eq('sets '+k,i,str(v).lower(),str(s[k]).lower())
        eq('sets roster',i,set(r['initial']),set(s['players']));eq('sets board',i,r['board'],s['board']);eq('sets Hero holding',i,sorted(r['holes'].get('Hero',[])),sorted(s['hero_cards']))
 eq('math all IDs','all',set(M),set(sig));eq('sets all IDs','all',set(S),set(sig))
 finance={r['tournament']:r for r in rows(arg.math/'finance.jsonl.gz')}
 for f,b in blobs([arg.corpus/'summaries']):
    stake,ranks,prizes,paid=financial(b);tid=re.search(r'^Tournament #(\d+)',b)[1];z=finance[tid]
    for k,v in [('cost_cents',stake*100),('place',ranks['Hero']),('payout_cents',paid*100),('net_cents',(paid-stake)*100),('bounty_payout_cents',(paid-prizes['Hero'])*100),('roi_pct',F(paid-stake)/F(stake)*100)]:
        eq('finance '+k,tid,F(v),F(z[k]))
 for v in json.loads(arg.spots.read_text())['spots']:
    r=M[v['hand']];eq('math exact EV sampled',v['hand'],F(v['expected_hero_net_integer_awards']),None if r['ev_net'] is None else F(r['ev_net']))
 result={'checks':counts,'errors':errors,'examples':examples,'total':sum(counts.values()),'hands':len(sig),'tournaments':len(finance),'tracker_invoked':False}
 arg.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(result['total'],errors,examples[:3])
if __name__=='__main__':main()

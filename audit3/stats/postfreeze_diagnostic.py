"""Postfreeze diagnostic only: named documented product conventions and formal-vs-contestable rights.
Frozen primary/alternative expectations remain untouched. Compare accepted native IDs only.
"""
import csv,gzip,json,sys
from collections import defaultdict,Counter
from rawhh import read,STREETS
from pokerstats import BASE,calc

def postfreeze(h):
    rows=calc(h)
    # Scope exceptions from the documented product contract, not universal poker definitions.
    reform={'3bet','4bet','3Bet vs Steal','Push','Raise','PFR legal','Squeeze','Cold call','Rejam','Call vs open','Fold vs open','Call push','Call direct push','Fold direct push','Call direct push · Cover','Call direct push · Covered','Call direct push · Equal','Check raise','WTSD postflop'}
    for s in STREETS[1:]:
        reform|={s+' raise',s+' check-raise'}
    r={k:v for k,v in rows.items() if k[1] not in reform}
    for primary,alt in [('VPIP','alt:VPIP acted'),('PFR','alt:PFR acted'),('Call vs 3bet','alt:Call vs 3bet prior aggressor'),('Fold vs 3bet','alt:Fold vs 3bet prior aggressor'),('Call vs 4bet','alt:Call vs 4bet prior aggressor'),('Fold vs 4bet','alt:Fold vs 4bet prior aggressor'),('Delayed Turn cbet','alt:Delayed Turn cbet HU active'),('Turn probe','alt:Turn probe HU active')]:
        r={k:v for k,v in r.items() if k[1]!=primary}
        for (p,k),v in rows.items():
            if k==alt:r[p,primary]=v
    if h.stage=='Rush':
        for k in list(r):
            if k[1] in {'PFR legal','Raise',*(s+' '+x for s in STREETS[1:] for x in ('bet','raise','fold facing wager'))}:del r[k]
    def trial(p,k,b):
        q=r.setdefault((p,k),[0,0]);q[0]+=int(bool(b));q[1]+=1
    def formal(x,last,minstep,p=None):
        p=p or x.who
        return p in x.awake and x.chips[p]>max(0,x.price-x.paid[p]) and bool(x.awake-{p}) and (p not in last or x.price-last[p]>=minstep)
    pf=h.actions['Preflop'];prior=[];after=[];vol=set();pre=[];last={};step=h.bb;clean=False;stealer=None
    for x in pf:
        p=x.who;lev=len(prior);due=x.due;f=formal(x,last,step);rr=x.verb=='raises';ca=x.verb=='calls';fo=x.verb=='folds'
        if f:
            if h.stage=='Final':
                v=r.setdefault((p,'PFR legal'),[0,1]);v[0]|=int(rr)
                trial(p,'Raise',rr)
            trial(p,'Push',rr and x.allin)
            if lev in (1,2):trial(p,str(lev+2)+'bet',rr)
            if lev==1 and after:trial(p,'Squeeze',rr)
            if lev==1 and clean and not after and due and not prior[-1].allin:trial(p,'Rejam',rr and x.allin)
        if due and lev:
            opener=prior[0].who;agg=prior[-1].who
            if lev==1:
                trial(p,'Call vs open',ca);trial(p,'Fold vs open',fo)
                if p not in vol:
                    seats={a:n for n,a in h.seat.items()};distance=lambda a:(seats[a]-seats[p])%h.nmax
                    pending=[a for a in x.awake-{p,opener} if formal(x,last,step,a) and 0<distance(a)<distance(opener) and any(x.chips[b]>max(0,x.price-x.paid[b]) for b in x.awake-{a})]
                    if pending:trial(p,'Cold call',ca)
                if stealer==opener and not after and h.pos[p] in ('SB','BB') and f:trial(p,'3Bet vs Steal',rr)
            if prior[-1].allin:
                trial(p,'Call push',ca)
                if len(x.live)==2:
                    trial(p,'Call direct push',ca);trial(p,'Fold direct push',fo)
                    cl='Equal' if h.start[p]==h.start[agg] else 'Cover' if h.start[p]>h.start[agg] else 'Covered'
                    trial(p,'Call direct push · '+cl,ca)
        if rr:
            if not prior:
                clean=not pre
                if clean and h.pos[p] in ('CO','BTN','SB'):stealer=p
            prior.append(x);after.clear();vol.add(p)
        elif ca:
            vol.add(p)
            (after if lev else pre).append(p)
        if x.to>x.price and x.to-x.price>=step:step=x.to-x.price
        last[p]=max(x.to,x.price)
    actedpost=set()
    for s in STREETS[1:]:
        checked=set();last={};step=h.bb
        for x in h.actions[s]:
            p=x.who;f=formal(x,last,step);rr=x.verb=='raises'
            if x.due or f:actedpost.add(p)
            if x.due:
                if f and h.stage=='Final':trial(p,s+' raise',rr)
                if p in checked:
                    if f:
                        trial(p,'Check raise',rr);trial(p,s+' check-raise',rr)
                    checked.remove(p)
            if x.verb=='checks':checked.add(p)
            if x.to>x.price and x.to-x.price>=step:step=x.to-x.price
            last[p]=max(x.to,x.price)
    for p in actedpost:
        if p in h.opened.get('Flop',()):trial(p,'WTSD postflop',p in h.live and len(h.live)>=2)
    return r
def main(raw,ad):
    accepted={x['id'] for x in map(json.loads,gzip.open(ad+'/hands.jsonl.gz','rt'))}
    actual=defaultdict(dict)
    for x in csv.DictReader(gzip.open(ad+'/stat_rows.csv.gz','rt')):
        actual[x['hand_id']][x['player'],x['metric']]=[int(x['hits']),int(x['opportunities'])]
    m=Counter();examples=defaultdict(list);s=Counter()
    for h in read(raw):
        if h.id not in accepted:continue
        r=postfreeze(h);a=actual[h.id]
        for k in sorted(r.keys()|a.keys()):
            if k[1] not in BASE:continue
            u,v=r.get(k,[0,0]),a.get(k,[0,0]);s[k[1]]+=1
            if u!=v:
                m[k[1]]+=1
                if len(examples[k[1]])<8:examples[k[1]].append([h.id,k[0],u,v])
    print(json.dumps({'accepted':len(accepted),'pair_mismatch':dict(m),'examples':dict(examples),'checked':dict(s)},ensure_ascii=False,indent=2))
if __name__=='__main__':main(*sys.argv[1:])

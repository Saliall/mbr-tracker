"""Independent sanity and opportunity-partition checks, no product imports."""
import sys
from collections import Counter
from rawhh import read,STREETS
from pokerstats import calc
def problems(h):
    out=[]
    def bad(msg,*detail):out.append([h.id,msg,*detail])
    if not set(h.awards)<=h.live:bad('award to folded/unknown player')
    for s,actions in h.actions.items():
        minimum=h.bb
        for i,x in enumerate(actions):
            if x.who not in x.awake:bad('action when unable to act',s,i)
            if x.verb=='checks' and x.due:bad('checked facing wager',s,i)
            if x.verb=='calls' and x.cost!=min(x.chips[x.who],x.due):bad('call differs from live due',s,i)
            if x.verb in ('bets','raises'):
                if not x.raisable:bad('unavailable raise',s,i)
                if (x.verb=='bets')!=(x.price==0):bad('bet/raise verb vs opening price',s,i)
                if x.to<=x.price:bad('no price increase',s,i)
                inc=x.to-x.price
                if inc<minimum and not x.allin:bad('under-minimum non-all-in',s,i,inc,minimum)
                if inc>=minimum:minimum=inc
    d=calc(h)
    for p in h.start:
        def z(k):return d.get((p,k),[0,0])
        def hits(k):return z(k)[0]
        def opp(k):return z(k)[1]
        if hits('PFR')>hits('VPIP'):bad('PFR not subset of VPIP',p)
        if hits('Open push')>hits('RFI'):bad('open shove not RFI',p)
        ss=['Call direct push · '+x for x in ('Cover','Covered','Equal')]
        if tuple(map(sum,zip(*(z(k) for k in ss))))!=tuple(z('Call direct push')):bad('cover partition',p)
        if z('Call direct push')[1]!=z('Fold direct push')[1]:bad('direct denominator',p)
        if hits('Squeeze')>hits('3bet'):bad('squeeze not 3bet',p)
        if hits('Missed Flop cbet')+hits('Flop cbet')!=opp('Flop cbet'):bad('flop cbet partition',p)
        for st in STREETS[1:]:
            title=st if st!='Flop' else 'flop'
            keys=['Fold vs '+title+' cbet','alt:Call vs '+st+' cbet','alt:Raise vs '+st+' cbet']
            if sum(hits(k) for k in keys)!=opp(keys[0]):bad('CBet direct response partition',p,st)
    return out
def main(path):
    counts=Counter();examples={};n=0
    for h in read(path):
        n+=1
        for row in problems(h):
            counts[row[1]]+=1;examples.setdefault(row[1],row)
    print('hands:',n,'violation counts:',dict(counts),'examples:',examples)
    return bool(counts)
if __name__=='__main__':sys.exit(main(sys.argv[1]))

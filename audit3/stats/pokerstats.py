"""Fresh independent stats, from legal action snapshots; no app dependencies."""
from collections import defaultdict
from rawhh import STREETS
BASE=("3Bet vs Steal|3bet|4bet|Call direct push|Call direct push · Cover|Call direct push · Covered|Call direct push · Equal|Call push|Call vs 3bet|Call vs 4bet|Call vs Steal|Call vs open|Check raise|Cold call|Delayed Turn cbet|Flop bet|Flop cbet|Flop check-raise|Flop donk|Flop fold facing wager|Flop raise|Fold direct push|Fold vs 3bet|Fold vs 4bet|Fold vs River cbet|Fold vs Steal|Fold vs Turn cbet|Fold vs flop cbet|Fold vs open|Iso|Limp|Missed Flop cbet|Open push|PFR|PFR legal|Push|RFI|Raise|Rejam|River bet|River cbet|River check-raise|River fold facing wager|River raise|Squeeze|Steal|Turn bet|Turn cbet|Turn check-raise|Turn fold facing wager|Turn probe|Turn raise|VPIP|W$SD|WTSD|WTSD postflop|WWSF").split('|')
def calc(h):
    rows=defaultdict(lambda:[0,0]); seen=set()
    def trial(p,k,b):
        r=rows[p,k];r[0]+=int(bool(b));r[1]+=1
    def first(p,k,b):
        if (p,k) not in seen: trial(p,k,b);seen.add((p,k))
    def hand(p,k,obs):
        if obs:trial(p,k,any(obs))
    pf=h.actions['Preflop'];raises=[];limps=[];callers=[];entered=set();openraiser=stealer=None;any_shove=False
    for p in h.start:
        a=[x for x in pf if x.who==p];can=[x for x in a if x.raisable]
        vol=any(x.cost>0 and x.verb in ('calls','raises','bets') for x in a);r=any(x.verb=='raises' for x in a)
        for k,b in [('VPIP',vol),('PFR',r)]:trial(p,k,b)
        if a:
            trial(p,'alt:VPIP acted',vol);trial(p,'alt:PFR acted',r)
        if can:trial(p,'PFR legal',r)
        hand(p,'alt:Raise hand',[x.verb=='raises' for x in can]);hand(p,'alt:Push hand',[x.verb=='raises' and x.allin for x in can])
        saw=p in h.opened.get('Flop',());show=(len(h.live)>=2 and p in h.live);won=h.awards.get(p,0)>0
        trial(p,'alt:WTSD dealt',show)
        if saw:
            trial(p,'WTSD',show);trial(p,'WTSD postflop',show);trial(p,'WWSF',won)
        if show:trial(p,'W$SD',won)
    for x in pf:
        p=x.who;lev=len(raises);r=x.verb=='raises';ca=x.verb=='calls' and x.cost>0;fo=x.verb=='folds';jam=r and x.allin
        unopened=lev==0 and not limps and not entered and x.due>0
        if x.raisable:
            trial(p,'Raise',r);trial(p,'Push',jam)
            if unopened:
                trial(p,'RFI',r);trial(p,'Open push',jam);trial(p,'alt:Open nonshove',r and not jam);trial(p,'alt:Open fold',fo)
                if h.pos[p] in ('CO','BTN','SB'):trial(p,'Steal',r)
            if not lev and limps:trial(p,'Iso',r)
            if lev:trial(p,'Rejam',jam)
            if lev==1:
                trial(p,'3bet',r)
                if callers and p not in entered:trial(p,'Squeeze',r)
            if lev==2:trial(p,'4bet',r)
        if not lev and p not in entered and x.due>0:
            trial(p,'Limp',ca)
            if unopened:trial(p,'alt:open limp',ca)
            if x.chips[p]>=x.due:trial(p,'alt:limp full call',ca)
        if lev and x.due>0:
            if lev==1 and openraiser is not None:
                first(p,'Call vs open',ca);first(p,'Fold vs open',fo)
            if p not in entered:
                first(p,'alt:Cold call including blinds',ca)
                if h.pos[p] not in ('SB','BB'):first(p,'Cold call',ca)
            if lev in (2,3):
                n=str(lev+1)+'bet'
                first(p,'Call vs '+n,ca);first(p,'Fold vs '+n,fo)
                if raises[-2].who==p:
                    first(p,'alt:Call vs '+n+' prior aggressor',ca);first(p,'alt:Fold vs '+n+' prior aggressor',fo)
            if lev==1 and stealer and p!=stealer and h.pos[p] in ('SB','BB'):
                for k,hit in [('Call vs Steal',ca),('Fold vs Steal',fo),('3Bet vs Steal',r)]:
                    first(p,'alt:'+k+' incl intervening call',hit)
                    if not callers:first(p,k,hit)
                if not callers and x.raisable:first(p,'alt:3Bet vs Steal legal',r)
            if any_shove:first(p,'Call push',ca)
            if raises[-1].allin:
                first(p,'Call direct push',ca);first(p,'Fold direct push',fo)
                # The corresponding primary trial is the first directly faced all-in raise only.
                stack_class='Equal' if h.start[p]==h.start[raises[-1].who] else 'Cover' if h.start[p]>h.start[raises[-1].who] else 'Covered'
                if (p,'_first_direct') not in seen:
                    trial(p,'Call direct push · '+stack_class,ca);seen.add((p,'_first_direct'))
                if not callers:first(p,'alt:Direct push no other caller',ca)
        if r:
            if unopened:
                openraiser=p
                if h.pos[p] in ('CO','BTN','SB'):stealer=p
            raises.append(x);callers.clear();entered.add(p);any_shove|=jam
        elif ca:
            if not lev:limps.append(p)
            else:callers.append(p)
            entered.add(p)
    if stealer:
        trial(stealer,'alt:Steal won immediately',len(h.live)==1 and stealer in h.live and 'Flop' not in h.opened)
    pflead=raises[-1].who if raises else None;leader=pflead;prev_aggr=pflead;flop_missed=False;flop_passed_last=False
    for street in STREETS[1:]:
        if street not in h.opened:break
        acts=h.actions[street];checked=set();first_bettor=None;cbet=None;cb_price=None;last_aggr=None;street_cbetter=None
        for x in acts:
            p=x.who;b=x.verb=='bets';r=x.verb=='raises';f=x.verb=='folds';c=x.verb=='calls' and x.cost>0
            if x.verb in ('bets','raises','calls','folds'):
                trial(p,'alt:postflop aggression frequency',b or r)
            if x.verb in ('bets','raises','calls'):
                trial(p,'alt:postflop aggression share of b/r/c',b or r)
                trial(p,'alt:postflop aggressive acts',b or r);trial(p,'alt:postflop calls',c)
            unopened=first_bettor is None and x.due==0 and x.raisable
            if unopened:
                trial(p,street+' bet',b)
                if p==leader:
                    trial(p,street+' cbet',b)
                    if b:cbet=p;cb_price=x.to;street_cbetter=p
                    if street=='Flop':trial(p,'Missed Flop cbet',not b);flop_missed=x.verb=='checks'
                if street=='Flop' and p!=pflead and pflead in x.awake:
                    # Only before aggressor's option, not an IP stab after a check.
                    if pflead not in checked:trial(p,'Flop donk',b)
                if street=='Turn' and flop_missed:
                    if p==pflead:
                        trial(p,'Delayed Turn cbet',b)
                        if len(x.awake)==2:trial(p,'alt:Delayed Turn cbet HU active',b)
                    if flop_passed_last and p!=pflead and pflead in x.awake and pflead not in checked:
                        trial(p,'Turn probe',b)
                        if len(x.awake)==2:trial(p,'alt:Turn probe HU active',b)
            if x.due>0:
                trial(p,street+' fold facing wager',f);trial(p,'alt:'+street+' raise all facing',r)
                if x.raisable:trial(p,street+' raise',r)
                if p in checked:
                    trial(p,'alt:'+street+' check-raise all facing',r)
                    if x.raisable:trial(p,street+' check-raise',r);trial(p,'Check raise',r)
                    checked.remove(p)
                if cbet and p!=cbet and x.price==cb_price:
                    first(p,'Fold vs '+('flop' if street=='Flop' else street)+' cbet',f)
                    first(p,'alt:Call vs '+street+' cbet',c);first(p,'alt:Raise vs '+street+' cbet',r)
            if x.verb=='checks':checked.add(p)
            if b:first_bettor=p
            if b or r:last_aggr=p
        if street=='Flop':
            flop_missed=flop_missed and bool(acts) and all(x.verb=='checks' for x in acts)
            flop_passed_last=flop_missed and acts[-1].who==pflead
        prev_aggr=last_aggr
        leader=street_cbetter if street_cbetter and last_aggr==street_cbetter else None
    return dict(rows)

"""Independent forward simulator of no-limit hold'em, exclusively fictional input."""
from collections import Counter
import itertools,random
RANK="23456789TJQKA"
DECK=tuple(a+b for a in RANK for b in "cdhs")
FAMILIES=("normal",)*12+("walk","steal","limp","threebet","squeeze","fourbet","jam","delayed","probe","barrel","checkraise","donk","flopjam","turnjam","riverjam","stagger","split","muck","limp_reraise")
def rank(cards):
    """Rank 5 to 7 known cards by rank groups, flushes, and straights."""
    vals=[RANK.index(c[0])+2 for c in cards]
    def run(v):
        v=set(v)
        if 14 in v:v.add(1)
        return next((h for h in range(14,4,-1) if set(range(h-4,h+1))<=v),0)
    flush=next(([RANK.index(c[0])+2 for c in cards if c[1]==s] for s in 'cdhs' if sum(c[1]==s for c in cards)>=5),None)
    if flush and run(flush):return 8,run(flush)
    count=Counter(vals); groups=sorted(((n,v) for v,n in count.items()),reverse=True)
    if groups[0][0]==4:return 7,groups[0][1],max(v for v in count if v!=groups[0][1])
    if groups[0][0]==3 and groups[1][0]>=2:return 6,groups[0][1],groups[1][1]
    if flush:return (5,*sorted(flush,reverse=True)[:5])
    if run(vals):return 4,run(vals)
    if groups[0][0]==3:
        t=groups[0][1]
        return (3,t,*sorted((v for v in count if v!=t),reverse=True)[:2])
    pairs=[v for n,v in groups if n>=2]
    if len(pairs)>=2:
        a,b=pairs[:2];return (2,a,b,max(v for v in count if v not in (a,b)))
    if pairs:
        return (1,pairs[0],*sorted((v for v in count if v!=pairs[0]),reverse=True)[:3])
    return (0,*sorted(count,reverse=True)[:5])
def ring(seats,start):
    return [s for s in sorted(seats) if s>=start]+[s for s in sorted(seats) if s<start]
def deal(r,occ,stacks,btn,sb,bb,ante,kind,mask=False):
    seats=sorted(occ); wheel=ring(seats,btn); n=len(seats)
    small,big=(wheel[0],wheel[1]) if n==2 else (wheel[1],wheel[2])
    pre=ring(seats,big+1); post=ring(seats,btn+1)
    start={s:stacks[occ[s]] for s in seats}; trail=start.copy()
    tot=dict.fromkeys(seats,0); live=tot.copy(); folded={}; out=[]; tags=set()
    board=[]; deck=list(DECK); r.shuffle(deck)
    cards={}
    if kind=='split':
        suit=r.choice('cdhs'); board5=[v+suit for v in 'TJQKA']; tags.add('constructed_public_royal')
        for c in board5:deck.remove(c)
    else:board5=None
    if kind=='jam':
        pool=[['As','Ad'],['Kh','Kd'],['Qd','Qc'],['Jc','Jh'],['9d','9h'],['8s','8d'],['6h','6c'],['5s','5d'],['3d','3c']]
        for s,cs in zip(pre,pool):
            cards[s]=cs
            for c in cs:deck.remove(c)
    else:
        for s in seats:cards[s]=[deck.pop(),deck.pop()]
    if board5 is None:board5=[deck.pop() for _ in range(5)]
    def put(s,a,dead=False):
        a=min(trail[s],a); trail[s]-=a; tot[s]+=a
        if not dead:live[s]+=a
        return a
    def mark(s):return ' and is all-in' if not trail[s] else ''
    def postamt(s,v,verb,dead=False):
        a=put(s,v,dead)
        if a:out.append(f'{occ[s]}: posts {verb} {a}'+mark(s))
    for s in post:postamt(s,ante,'the ante',True)
    postamt(small,sb,'small blind');postamt(big,bb,'big blind')
    out.append('*** HOLE CARDS ***')
    for s in seats:
        out.append(f'Dealt to {occ[s]}'+(' ['+' '.join(cards[s])+']' if occ[s]=='Hero' else ''))
    def survivors():return [s for s in seats if s not in folded]
    def able():return [s for s in survivors() if trail[s]]
    couple=pre[:2] if kind not in ('barrel','delayed','probe','checkraise','donk') else [pre[0],big]
    if len(set(couple))!=2:couple=pre[:2]
    first=couple[0]; other=couple[1]
    def back(s,x):
        if x:
            trail[s]+=x;tot[s]-=x
            out.append(f'Uncalled bet ({x}) returned to {occ[s]}');tags.add('uncalled_return')
    exposed=set()
    def reveal():
        for s in post:
            if s not in folded and s not in exposed:
                out.append(f'{occ[s]}: shows ['+' '.join(cards[s])+']');exposed.add(s)
    for street in range(4):
        if len(survivors())<2:break
        if street:
            live=dict.fromkeys(seats,0)
            if street==1:
                board=board5[:3];out.append('*** FLOP *** ['+' '.join(board)+']')
            else:
                old=' '.join(board);board=board5[:street+2]
                out.append('*** '+('TURN' if street==2 else 'RIVER')+f' *** [{old}] [{board[-1]}]')
        seq=pre if not street else post
        current=max(live.values())
        if not street and len(able())>=2:current=max(current,bb)
        minraise=bb; acted={}; pending=set(able()); i=0; raises=0; actions=0
        while pending and len(survivors())>=2:
            i+=1
            if i>180:raise AssertionError(('action loop',kind,live,trail,pending))
            s=seq[(i-1)%n]
            pending.intersection_update(able())
            if s not in pending:continue
            if len(able())==1:
                current=max((live[x] for x in survivors() if x!=s),default=0)
                if live[s]>=current:break
            pending.discard(s);due=max(0,current-live[s]);cap=live[s]+trail[s]
            allowed=(any(x!=s and live[x]+trail[x]>current for x in able()) and cap>current and (s not in acted or current-acted[s]>=minraise))
            # Intent before table-stakes/minimum-raise legality is applied.
            intent='call'; u=r.random()
            if kind=='normal':
                if due:intent='fold' if u<(.48 if raises else .34) else 'raise' if u>.84 and raises<3 else 'call'
                else:intent='raise' if u<.35 and raises<3 else 'call'
            elif kind in ('walk','steal'):
                intent='raise' if kind=='steal' and s==wheel[0] and raises==0 else 'fold' if due else 'call'
            elif kind in ('threebet','fourbet','squeeze','limp_reraise'):
                target={'threebet':2,'fourbet':3,'squeeze':2,'limp_reraise':2}[kind]
                if not street:
                    intent='raise' if raises<target and not (kind=='squeeze' and actions==1 or kind=='limp_reraise' and actions==0 or kind=='limp_reraise' and raises==1 and s!=pre[0]) else 'call'
                else:intent='fold' if due and u<.28 else 'raise' if not raises and u<.22 else 'call'
            elif kind in ('delayed','probe','barrel','checkraise','donk'):
                if not street:
                    intent='raise' if s==first and raises==0 else 'call' if s in couple else ('fold' if due else 'call')
                elif s in couple:
                    actor=first if kind in ('delayed','barrel') else other
                    if kind=='checkraise':
                        intent='raise' if (not raises and s==first or raises==1 and s==other) else 'call'
                    else:intent='raise' if s==actor and raises==0 and (street!=1 or kind not in ('delayed','probe')) else 'call'
            elif kind in ('flopjam','turnjam','riverjam','split','muck','jam'):
                trigger={'flopjam':1,'turnjam':2,'riverjam':3,'split':3,'muck':3,'jam':0}[kind]
                if not street and s not in couple and kind not in ('split','flopjam'):
                    intent='fold' if due else 'call'
                elif street==trigger and not raises:intent='jam' if kind!='muck' else 'raise'
                else:intent='call'
            elif kind=='stagger':
                # Smallest can lock flop main while deeper stacks compete again on turn.
                shortest=min(survivors(),key=lambda x:(cap if x==s else live[x]+trail[x],x))
                if street==1 and s==shortest and not raises:intent='jam'
                if street==2 and not raises:intent='jam'
            if intent=='fold' and due:
                folded[s]=street;out.append(f'{occ[s]}: folds')
            elif intent in ('raise','jam') and allowed:
                delta=minraise if kind!='normal' else r.choice([minraise,minraise+1,minraise*2,minraise*3,max(minraise,sum(tot.values())//2)])
                target=cap if intent=='jam' else min(cap,max(current+delta,bb))
                old=current;diff=target-old
                put(s,target-live[s]);current=target
                if diff>=minraise:minraise=diff
                else:tags.add('short_allin_raise')
                if old:out.append(f'{occ[s]}: raises {diff} to {target}'+mark(s))
                else:out.append(f'{occ[s]}: bets {target}'+mark(s))
                raises+=1;pending.update(x for x in able() if x!=s and live[x]<target)
            elif due:
                a=put(s,due);out.append(f'{occ[s]}: calls {a}'+mark(s))
            else:out.append(f'{occ[s]}: checks')
            acted[s]=current;actions+=1
        ordered=sorted(((v,s) for s,v in live.items()),reverse=True)
        excess=ordered[0][0]-ordered[1][0]
        if excess:
            winner=ordered[0][1];back(winner,excess);live[winner]-=excess
        # A player all-in for a partial ante cannot match the opponent's full ante.
        if street==0:
            amounts=sorted(((v,s) for s,v in tot.items()),reverse=True)
            if amounts[0][0]>amounts[1][0]:
                s=amounts[0][1];back(s,amounts[0][0]-amounts[1][0]);tags.add('short_ante_return')
        if len(survivors())>=2 and len(able())<2 :reveal()
    remaining=survivors();wins=dict.fromkeys(seats,0)
    scores={s:rank(board+cards[s]) for s in remaining} if len(remaining)>1 else {remaining[0]:(0,)}
    cuts=sorted(set(tot.values())-{0});last=0;pots=[]
    for h in cuts:
        contributors=[s for s in seats if tot[s]>=h]
        pool=(h-last)*len(contributors);last=h
        eligible=[s for s in remaining if s in contributors]
        assert eligible,(kind,folded,tot,out)
        strongest=max(scores[s] for s in eligible)
        winners=[s for s in post if s in eligible and scores[s]==strongest]
        unit,odd=divmod(pool,len(winners))
        # Adjacent slabs with identical eligibility are ONE pot; award odd chips only after combining.
        if pots and pots[-1][0]==eligible:pots[-1][1]+=pool;pots[-1][3]=h
        else:pots.append([eligible,pool,winners,h])
    for eligible,pool,winners,h in pots:
        unit,odd=divmod(pool,len(winners))
        if odd:tags.add('odd_chip_split')
        if len(winners)>1:tags.add('tie')
        for j,s in enumerate(winners):wins[s]+=unit+(j<odd)
    if len(pots)>1:tags.add('side_pot')
    if len(pots)>2:tags.add('multiple_side_pots')
    if len(remaining)>2:tags.add('multiway_showdown')
    if len(remaining)>1:
        if kind!='muck' or any(trail[s]==0 for s in remaining):reveal()
        else:
            for s in remaining:
                if wins[s] and s not in exposed:out.append(f'{occ[s]}: shows ['+' '.join(cards[s])+']');exposed.add(s)
                elif not wins[s] and s not in exposed:out.append(f'{occ[s]}: mucks hand');tags.add('unknown_loser_holding')
    out.append('*** SHOWDOWN ***')
    for s in post:
        if wins[s]:out.append(f'{occ[s]} collected {wins[s]} from pot')
    out+=['*** SUMMARY ***',f'Total pot {sum(tot.values())} | Rake 0']
    if board:out.append('Board ['+' '.join(board)+']')
    for s in seats:
        suffix=(' (button)' if s==btn else '')+(' (small blind)' if s==small else ' (big blind)' if s==big else '')
        if s in folded:desc='folded '+('before Flop','on the Flop','on the Turn','on the River')[folded[s]]
        elif s in exposed:desc='showed ['+' '.join(cards[s])+'] and '+(f'won ({wins[s]})' if wins[s] else 'lost')
        elif wins[s]:desc=f'won ({wins[s]})'
        else:desc='mucked'
        out.append(f'Seat {s}: {occ[s]}{suffix} {desc}')
    for s in seats:stacks[occ[s]]=trail[s]+wins[s]
    assert sum(start.values())==sum(stacks[occ[s]] for s in seats)
    assert sum(wins.values())==sum(tot.values())
    kos={}
    for s in seats:
        if stacks[occ[s]]==0:
            # Highest layer containing victim's chips; may stop inside a merged slab.
            p=next(p for p in pots if p[3]>=tot[s])
            kos[occ[s]]=[occ[t] for t in p[2]]
    # Missing disclosure in an incomplete export is not a physical muck at all-in.
    hidden={}
    candidates=[s for s in post if occ[s]!='Hero' and s in exposed]
    if mask and candidates and any(trail[s]==0 for s in remaining):
        s=candidates[0];who=occ[s];hidden[who]=' '.join(cards[s])
        out=[line for line in out if not line.startswith(f'{who}: shows [')]
        for i,line in enumerate(out):
            if line.startswith(f'Seat {s}: {who}') and ' showed [' in line:
                out[i]=line.split(' showed [',1)[0]+' '+(f'won ({wins[s]})' if wins[s] else 'lost')
        tags.add('partial_export_missing_exposed_cards')
    return out,sorted(tags),kos,hidden


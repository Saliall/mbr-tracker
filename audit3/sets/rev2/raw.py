"""Independent, fail-closed GG-style text reconstruction. No product modules."""
import re
from collections import Counter,defaultdict
from fractions import Fraction as Q
RANK='AKQJT98765432'
SS=('preflop','flop','turn','river')
M=r'([\d,]+)'
def integer(s): return int(s.replace(',',''))
def holding(cards):
    if not cards:return None
    a,b=sorted(cards,key=lambda c:RANK.index(c[0]))
    return a[0]+b[0]+('' if a[0]==b[0] else 's' if a[1]==b[1] else 'o')
def number(q): return int(q) if getattr(q,'denominator',1)==1 else q

def parse(raw,hero='Hero'):
    lines=raw.strip().splitlines(); hd=lines[0]
    hand=re.search(r'Hand #([^:]+):',hd)[1]; tid=re.search(r'Tournament #(\d+)',hd)[1]
    buy=Q(re.search(r'Mystery Battle Royale\s+\$([\d.]+)',hd)[1])
    blind=re.search(r'Level\s*(\w+?)\s*\(\s*'+M+'/'+M,hd,re.I)
    level=blind[1];bb=integer(blind[3])
    stamp=re.search(r'(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d)',hd)[1].replace('/','-')
    t=re.search(r'(\d+)-max Seat #(\d+) is the button',lines[1],re.I)
    cap,btn=map(int,t.groups()); stage={5:'Rush',9:'Final'}.get(cap)
    if stage is None:raise ValueError(f'{hand}: unsupported stage table {cap}')
    idx={};start={};live=set();street='preflop';seen=[];board=[];cards={}
    posts=Counter();paid=Counter();ret=Counter();won=Counter();running=Counter();forced_exhausted=set()
    acts=[]; st_live={}; showdown_mark=False; pot_total=None; mincut=[]
    for line in lines[2:]:
        line=line.strip()
        if not line: continue
        if line.startswith('*** SUMMARY'): break
        if m:=re.match(r'Seat (\d+): (.+) \('+M+r' in chips\)',line):
            s,name,amt=m.groups(); idx[name]=int(s);start[name]=integer(amt);live.add(name);continue
        if m:=re.match(r'Dealt to (.+?) \[([^\]]+)\]',line):
            cards[m[1]]=m[2].split();continue
        if line.startswith('Dealt to '):continue
        if line.startswith('*** '):
            marker=line.split('***')[1].strip()
            if marker in ['FLOP','TURN','RIVER']:
                street=marker.lower(); seen.append(street);running=Counter()
                board=re.findall(r'(?<!\w)([2-9TJQKA][cdhs])(?!\w)',line)
                st_live[street]=(set(live),{n for n in live if start[n]>paid[n]-ret[n]})
            elif 'SHOW' in marker:showdown_mark=True
            elif marker!='HOLE CARDS':raise ValueError((hand,line))
            continue
        if m:=re.match(r'Uncalled bet \('+M+r'\) returned to (.+)',line):
            amt,name=m.groups();ret[name]+=integer(amt);running[name]-=integer(amt);continue
        if m:=re.match(r'(.+?) collected '+M+r' from (?:.*pot.*)',line):
            name,x=m.groups();won[name]+=integer(x);continue
        if ': ' not in line:raise ValueError((hand,line))
        name,do=line.split(': ',1)
        if name not in start:raise ValueError((hand,line))
        if do.startswith('posts '):
            v=integer(re.search(M,do)[1]);paid[name]+=v;posts[name]+=v
            if paid[name]-ret[name]==start[name]:forced_exhausted.add(name)
            if 'ante' not in do: running[name]+=v
            continue
        if do.startswith('shows '):
            cards[name]=re.search(r'\[([^\]]+)\]',do)[1].split();continue
        if do.startswith(('mucks','doesn\'t show','does not show')):continue
        op=do.split(' ')[0]
        if op not in ('checks','folds','bets','calls','raises'):raise ValueError((hand,line))
        amounts=[integer(x) for x in re.findall(M,do)]
        delta=amounts[-1]-running[name] if op=='raises' else amounts[0] if amounts else 0
        if delta<0:raise ValueError((hand,line,delta))
        tocall=max(running.values(),default=0)-running[name]
        potsize=sum(paid.values())-sum(ret.values())
        paid[name]+=delta; running[name]+=delta
        allin=paid[name]-ret[name]==start[name]
        acts.append((street,name,op,delta,running[name],tocall,allin,potsize))
        if op=='folds':live.remove(name)
    if hero not in start or bb<=0 or len(idx)<2 or len(set(idx.values()))!=len(idx):raise ValueError(hand)
    if sum(paid.values())-sum(ret.values())!=sum(won.values()):raise ValueError(f'{hand}: money balance: {paid} {ret} {won}')
    summary=raw[raw.index('*** SUMMARY'):]
    if m:=re.search(r'Total pot '+M,summary):
        if integer(m[1])!=sum(won.values()):raise ValueError((hand, 'total pot',m[1],won))
    ordered=sorted(idx,key=lambda n: ((idx[n]-btn)%cap))
    if idx[ordered[0]]!=btn:raise ValueError((hand,'dead button requires explicit convention',btn,idx))
    labels={2:['SB','BB'],3:['BTN','SB','BB'],4:['BTN','SB','BB','CO'],
        5:['BTN','SB','BB','HJ','CO'],6:['BTN','SB','BB','UTG','HJ','CO'],
        7:['BTN','SB','BB','UTG','LJ','HJ','CO'],8:['BTN','SB','BB','UTG','UTG+1','LJ','HJ','CO'],
        9:['BTN','SB','BB','UTG','UTG+1','MP','LJ','HJ','CO']}[len(idx)]
    pos=dict(zip(ordered,labels))
    clockwise=ordered[1:]+ordered[:1]
    players={}
    for n in ordered:
        net=won[n]+ret[n]-paid[n]
        players[n]=dict(seat=idx[n],position=pos[n],button_offset=ordered.index(n),start=start[n],
            hero_bb=Q(start[n],bb),effective_bb=Q(min(start[n],max(start[o] for o in ordered if o!=n)),bb),
            paid=paid[n]-ret[n],collected=won[n],returned=ret[n],net=net,net_bb=Q(net,bb),holding=holding(cards.get(n)),
            pre=set(),post=set(),relative=set(),vs_positions=set(),acted=set(),sees=set(),own_allin=n in forced_exhausted)
    pre=[a for a in acts if a[0]=='preflop']
    rz=[];calls=[];decisions=Counter();role=defaultdict(set)
    if pre:role['first'].add(pre[0][1]);role['last'].add(pre[-1][1])
    role['any']=set(ordered)-{hero}
    for s,n,k,d,to,tc,ai,potsz in pre:
        p=players[n];tags=p['pre'];p['acted'].add(s)
        if len(ordered)==2:p['vs_positions'].add(pos[next(o for o in ordered if o!=n)])
        if rz:role['reply'].add(n)
        if k=='calls' and tc>0 and d>0:
            role['call'].add(n)
            if not rz:tags.add('limp');role['limp'].add(n)
            elif len(rz)==1:
                tags.add('call_open')
                if not decisions[n] and pos[n] not in ('SB','BB'):tags.add('cold_call')
            if rz and rz[-1][2]:
                tags.update(['call_push','call_direct_push'])
                if any(c[0]==len(rz) for c in calls):tags.discard('call_direct_push')
            calls.append((len(rz),n))
        if k in ('bets','raises'):
            if not rz:
                tags.add('open');tags.add('isolate' if calls else 'rfi');role['open'].add(n)
            if len(rz)==1:
                tags.add('threebet');role['3bet'].add(n)
                if any(i==1 and who not in (n,rz[-1][0]) for i,who in calls):tags.add('squeeze')
            if len(rz)==2:tags.add('fourbet');role['4bet'].add(n)
            if ai:
                tags.add('push');role['push'].add(n)
                if not rz and not calls:tags.add('open_push')
                if rz:tags.add('rejam')
            rz.append((n,to,ai))
        if k=='folds' and rz:
            if len(rz)==2 and rz[0][0]==n:tags.add('fold_threebet')
            if len(rz)==3 and rz[1][0]==n:tags.add('fold_fourbet')
        decisions[n]+=1;p['own_allin']|=ai and k not in ('folds','checks')
    if rz:role['aggressor'].add(rz[-1][0])
    cbet_candidate=rz[-1][0] if rz else None;flop_missed=None
    for s in seen:
        contestants,capable=st_live[s]
        for n in contestants:players[n]['sees'].add(s)
        order=[n for n in clockwise if n in capable]
        street_acts=[a for a in acts if a[0]==s]
        checked=set();last_bet=None;origin=None;lead=None;nbets=0
        for _,n,k,d,to,tc,ai,potsz in street_acts:
            p=players[n];p['acted'].add(s);tags=p['post']
            tags.add(s+':'+k)
            if len(order)>1 and n in order:
                rel='ip' if n==order[-1] else 'oop' if n==order[0] else 'middle'
                p['relative'].add(s+':'+rel)
            if nbets==1 and origin and n!=origin and k=='folds':tags.add(s+':fold_cbet')
            if k=='checks':
                checked.add(n)
                if n==cbet_candidate and last_bet is None:
                    tags.add(s+':missed_cbet')
                    if s=='flop':flop_missed=n
            if k in ('bets','raises'):
                nbets+=1
                if k=='raises' and n in checked:tags.add(s+':check_raise')
                if lead is None:
                    lead=n
                    if k=='bets' and n==cbet_candidate: origin=n;tags.add(s+':cbet')
                    if s=='turn' and k=='bets' and flop_missed and not any(a[0]=='flop' and a[2] in ('bets','raises') for a in acts):
                        if n==flop_missed and len(order)==2:tags.add(s+':delayed_cbet')
                        elif len(order)==2 and n==order[0]:tags.add(s+':turn_probe')
                last_bet=n
            if k!='checks':checked.discard(n)
            p['own_allin']|=ai and k in ('calls','bets','raises')
        cbet_candidate=origin if origin and origin==last_bet else None
    # Role-bound stack: only if identity of an OTHER player is unique.
    role['sole']=set(ordered)-{hero}
    roleinfo={}; rolekeys=[]
    for k in ('any','sole','first','open','limp','call','3bet','4bet','last','push','reply','aggressor'):
        ns=sorted(role[k]-{hero});n=ns[0] if len(ns)==1 else None
        roleinfo[k]=dict(actors=ns,state='unique' if n else 'ambiguous' if ns else 'absent',
            position=pos[n] if n else None,effective_bb=Q(min(start[hero],start[n]),bb) if n else None)
        rolekeys.append(k+':'+roleinfo[k]['state'])
        if n:rolekeys.append(k+':'+pos[n])
    h=players[hero]; tags=sorted(h['pre']); nt=h['net']
    showdown=len(live)>1 and (showdown_mark or 'river' in seen)
    row=dict(id=hand,tournament=tid,played=stamp,day=stamp[:10],stage=stage,buyin=buy,level=level,bb=bb,
        seats=len(start),hero=hero,hero_cards=cards.get(hero,[]),board=board,position=pos[hero],
        effective_bb=h['effective_bb'],hero_bb=h['hero_bb'],holding=h['holding'],net=nt,net_bb=h['net_bb'],
        start=h['start'],paid=h['paid'],collected=h['collected'],returned=h['returned'],pre=tags,
        post=sorted(h['post']),relative=sorted(h['relative']),vs_positions=sorted(h['vs_positions']),
        outcome='won' if nt>0 else 'lost' if nt<0 else 'flat',showdown=showdown and hero in live,
        table_showdown=showdown,allin=any(paid[n]-ret[n]>=start[n] or players[n]['own_allin'] for n in players),
        hero_allin=h['own_allin'] or paid[hero]-ret[hero]>=start[hero],
        multiple_recipients=sum(v>0 for v in won.values())>1,
        split=(False if sum(v>0 for v in won.values())<2 else True if len({paid[n]-ret[n] for n in live})==1 else None),table_seen=seen,seen=sorted(h['sees']),acted=sorted(h['acted']),
        pot_type=['unraised','single','threebet','fourbet'][min(3,len(rz))],raises=len(rz),
        limped=any(i==0 for i,n in calls),pot=sum(won.values()),roles=sorted(k for k,ns in role.items() if hero in ns),
        actions=acts,players=ordered,role_context=roleinfo,role_keys=rolekeys,
        pre_line=[a[2] for a in pre],hero_pre_line=[a[2] for a in pre if a[1]==hero],
        street_sequence=[a[0]+':'+('hero' if a[1]==hero else 'other')+':'+a[2] for a in acts],
        hero_exit=next((a[0] for a in acts if a[1]==hero and a[2]=='folds'),'showdown' if showdown and hero in live else 'uncontested'))
    for p in players.values():
        for k,v in p.items():
            if isinstance(v,set):p[k]=sorted(v)
    return row,players

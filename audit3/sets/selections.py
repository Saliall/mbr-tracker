"""Declared query set and independent predicate evaluator. No SQL or product dependency."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
from raw import RANK, SS
NUM={'effective_bb','hero_bb','net_bb','ev_bb','ev','delta','delta_bb','buyin','net','bb','seats','pot','raises'}
def leaf(f,o,v):return [f,o,v]
def test(row,tree):
    if isinstance(tree,dict):
        if 'and' in tree:return all(test(row,t) for t in tree['and'])
        if 'or' in tree:return any(test(row,t) for t in tree['or'])
        if 'not' in tree:return not test(row,tree['not'])
        raise ValueError(tree)
    f,op,target=tree
    x=row.get(f)
    if op=='null':return x is None
    if op=='has':return x is not None and target in x
    if op=='in':return x in target
    if op=='prefix':return x is not None and x[:len(target)]==target
    if op=='sequence':
        if x is None:return False
        it=iter(x);return all(any(item==needle for item in it) for needle in target)
    if op=='exact':return x==target
    if x is None:return False
    if f in NUM and isinstance(target,str):target=Q(target)
    if op=='eq':return x==target
    if op=='ge':return x>=target
    if op=='gt':return x>target
    if op=='le':return x<=target
    if op=='lt':return x<target
    if op=='contains':return target.lower() in str(x).lower()
    raise ValueError(op)
def conj(*cs):return {'and':list(cs)}
def leaves(*args):return [leaf(*x) for x in args]
def queryplan(hh,evmode=False):
    """Output key, predicate, order. Domain includes unobserved, contradictory and undefined categories."""
    def vals(f):return sorted({h[f] for h in hh if h.get(f) is not None})
    def values(f,domain,op='eq'):
        for x in domain:yield f'{f}:{x}',leaf(f,op,x),'played:asc'
    anyq=conj()
    if not evmode:
        yield 'all',anyq,'played:asc'
        for f,domain in [('stage',['Rush','Final']),('seats',range(2,10)),('position',['BTN','SB','BB','UTG','UTG+1','MP','LJ','HJ','CO']),
               ('outcome',['won','lost','flat']),('showdown',[True,False]),('table_showdown',[True,False]),('allin',[True,False]),('hero_allin',[True,False]),
               ('split',[True,False]),('multiple_recipients',[True,False]),('pot_type',['unraised','single','threebet','fourbet']),('limped',[True,False]),
               ('level',vals('level')),('bb',vals('bb')),('buyin',vals('buyin')),('day',vals('day')),('tournament',vals('tournament'))]:
            yield from values(f,domain)
        yield 'pot_type:reraised',leaf('raises','ge',2),'played:asc'
        for r in RANK:
            for t in RANK:
                i,j=RANK.index(r),RANK.index(t)
                h=r+r if i==j else r+t+'s' if i<j else t+r+'o'
                yield 'holding:'+h,leaf('holding','eq',h),'played:asc'
                for s in ('Rush','Final'):
                    yield 'matrix:'+s+':'+h,conj(leaf('stage','eq',s),leaf('holding','eq',h)),'played:asc'
        for role,state in product(('any','sole','first','open','limp','call','3bet','4bet','last','push','reply','aggressor'),('unique','absent','ambiguous','SB','BB','BTN','UTG','HJ','CO')):
            yield f'role:{role}:{state}',leaf('role_keys','has',role+':'+state),'played:asc'
        for f,domain in [('hero_exit',['preflop','flop','turn','river','showdown','uncontested'])]:
            yield from values(f,domain)
        for key,f,op,terms in [
            ('open-call','pre_line','sequence',['raises','calls']),('raise-call-prefix','pre_line','prefix',['raises','calls']),
            ('only-fold','hero_pre_line','exact',['folds']),('hero-reraise','hero_pre_line','sequence',['raises','raises']),
            ('limp-raises','hero_pre_line','exact',['calls','raises']),
            ('check-raise','street_sequence','sequence',['flop:hero:checks','flop:other:bets','flop:hero:raises']),
            ('delayed-line','street_sequence','sequence',['preflop:hero:raises','flop:hero:checks','turn:hero:bets']),
            ('across-turn-river','street_sequence','sequence',['turn:hero:calls','river:hero:bets'])]:
            yield 'line:'+key,leaf(f,op,terms),'played:asc'
        for f,domain in [('pre','limp open call_open threebet fourbet squeeze fold_threebet push call_push open_push cold_call rejam call_direct_push fold_fourbet rfi isolate'.split()),
                ('roles','first open limp call 3bet 4bet last push reply aggressor'.split()),
                ('seen',SS[1:]),('table_seen',SS[1:]),('acted',SS),('vs_positions',['SB','BB','BTN','UTG','HJ','CO']),
                ('hero_cards',[r+s for r in RANK for s in 'cdhs'])]:
            yield from values(f,domain,'has')
        for s in SS[1:]:
            for f,domain in [('post',['bets','checks','calls','raises','folds','cbet','missed_cbet','fold_cbet','check_raise','delayed_cbet','turn_probe']),
                        ('relative',['ip','oop','middle'])]:
                yield from values(f,[s+':'+x for x in domain],'has')
        for v in (0,1,3,5,8,10,12,15,20,25,30,40,60,100):
            for op in ('eq','lt','ge'):
                yield f'effective:{op}:{v}',leaf('effective_bb',op,v),'played:asc'
        for b in vals('bb'):
            for op in ('ge','le'):yield f'posted:{op}:{b}',leaf('bb',op,b),'played:asc'
        for low,high in ((0,5),(5,10),(10,15),(15,20),(20,30),(30,50),(50,None)):
            stack=conj(leaf('effective_bb','ge',low),*([leaf('effective_bb','lt',high)] if high else []))
            yield f'stack:{low}:{high}',stack,'played:asc'
            for s,pos in product(('Rush','Final'),vals('position')):
                yield f'cross:{s}:{pos}:{low}:{high}',conj(leaf('stage','eq',s),leaf('position','eq',pos),stack),'played:asc'
        for k in ('net','net_bb'):
            for n in (-100,-20,-1,0,1,20,100):
                for op in ('le','eq','ge'):
                    yield f'{k}:{op}:{n}',leaf(k,op,n),'played:asc'
        dates=vals('day')
        for d in dates:
            yield 'date_from:'+d,leaf('played','ge',d+' 00:00:00'),'played:asc'
            yield 'date_to:'+d,leaf('played','lt',d+' 00:00:00'),'played:asc'
        # Fixture clock is bounded by the maximum observed calendar day, never by wall time.
        from datetime import date,timedelta
        end=date.fromisoformat(dates[-1])+timedelta(days=1)
        for days in (1,7,30,90):
            yield f'period:{days}:end={end}',conj(leaf('played','ge',str(end-timedelta(days=days))+' 00:00:00'),leaf('played','lt',str(end)+' 00:00:00')),'played:asc'
        for s,x,y in product(('Rush','Final'),('single','unraised','threebet','fourbet'),('won','lost','flat')):
            clauses=leaves(('stage','eq',s),('pot_type','eq',x),('outcome','eq',y))
            for variant,order in [('forward',clauses),('reverse',list(reversed(clauses)))]:
                yield f'combo:{s}:{x}:{y}:{variant}',conj(*order),'played:asc'
        yield 'tree:absorption',{'or':[leaf('stage','eq','Rush'),conj(leaf('stage','eq','Rush'),leaf('outcome','eq','won'))]},'played:asc'
        yield 'tree:contradiction',conj(leaf('stage','eq','Rush'),{'not':leaf('stage','eq','Rush')}),'played:asc'
        yield 'tree:union-position',conj(leaf('stage','eq','Final'),{'or':[leaf('position','eq','SB'),leaf('position','eq','BB')]}),'played:asc'
        yield 'tree:negated-intersection',{'not':conj(leaf('showdown','eq',True),leaf('net','gt',0))},'played:asc'
        for a,b in [('As','Kd'),('2h','2d'),('Tc','Jc')]:
            yield f'cards:{a}:{b}',conj(leaf('hero_cards','has',a),leaf('hero_cards','has',b)),'played:asc'
        for r in hh[::max(1,len(hh)//13)]:
            yield 'search:'+r['id'],leaf('id','contains',r['id']),'played:asc'
    elif evmode:
        for f in ('ev','ev_bb','delta','delta_bb'):
            yield 'missing:'+f,leaf(f,'null',None),'played:asc'
            for n in (-100,-10,-1,0,1,10,100):
                for op in ('ge','le','eq'):yield f'{f}:{op}:{n}',leaf(f,op,n),'played:asc'
    for f in (('ev','ev_bb','delta') if evmode else ('played','net','net_bb','effective_bb','position')):
        for d in ('asc','desc'):
            yield f'sort:{f}:{d}',anyq,f+':'+d
def sorted_rows(rows,order):
    field,direction=order.split(':');rev=direction=='desc'
    if field=='played':return sorted(rows,key=lambda h:(h['played'],h['id']),reverse=rev)
    # Document deterministic nulls LAST. Stable equal-metric tie-breaker = time/id ascending.
    present=sorted((r for r in rows if r.get(field) is not None),key=lambda r:(r['played'],r['id']))
    absent=sorted((r for r in rows if r.get(field) is None),key=lambda r:(r['played'],r['id']))
    return sorted(present,key=lambda r:r[field],reverse=rev)+absent

def totals(rows):
    n=len(rows); net=sum(r['net'] for r in rows);bb=sum((r['net_bb'] for r in rows),Q())
    sd=sum(r['net'] for r in rows if r['showdown'])
    d=dict(n=n,net=net,sum_bb=bb,bb100=100*bb/n if n else None,showdown=sd,nonshowdown=net-sd)
    if any('ev' in r for r in rows):
        known=[r for r in rows if r['ev'] is not None];ev=sum((r['ev'] for r in known),Q());evbb=sum((r['ev_bb'] for r in known),Q())
        d.update(ev_known=len(known),ev_missing=n-len(known),ev_known_sum=ev if known else None,
            ev=ev if n and n==len(known) else None,ev_bb100_known=100*evbb/len(known) if known else None)
    return d

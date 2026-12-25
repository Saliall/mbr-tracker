"""Translate independent declarative intent to *product* requests; not an oracle.
No predicates are evaluated by rereading raw histories. Non-native concepts are explicit.
"""
from datetime import date,timedelta
from fractions import Fraction
import math


class NotExposed(Exception): pass

STREET=dict(preflop=0,flop=1,turn=2,river=3)

def req(tree,stage,order):
    p={'stage':stage,'page':True};research={};ts=[];skip=False
    def num(x):return float(Fraction(str(x)))
    def walk(t):
        nonlocal skip
        if isinstance(t,dict):
            if 'and' in t:
                for c in t['and']:walk(c)
                return
            if 'or' in t and all(isinstance(c,list) and c[:2]==['position','eq'] for c in t['or']):
                ts.append(dict(kind='or',items=[dict(kind='position',value=c[2]) for c in t['or']]));return
            if 'not' in t and isinstance(t['not'],list) and t['not'][:2]==['stage','eq']:
                skip|=t['not'][2].lower()==stage;return
            if t=={'not':{'and':[['showdown','eq',True],['net','gt',0]]}}:
                ts.append(dict(kind='not',items=[dict(kind='and',items=[dict(kind='showdown'),dict(kind='net',min=1)])]));return
            if 'or' in t and t['or'][0]==['stage','eq','Rush'] and t['or'][1]=={'and':[['stage','eq','Rush'],['outcome','eq','won']]}:
                # No UI switch permits OR of the global stage and other predicates.
                raise NotExposed('cross-stage Boolean composition is not a single UI predicate')
            raise NotExposed('Boolean expression not exposed: '+str(t))
        k,op,v=t
        if k=='stage':skip|=stage!=v.lower()
        elif k in ('position','seats','level','tournament','outcome'):p[k]=str(v)
        elif k=='buyin':p[k]=str(num(v))
        elif k in ('showdown','allin'):p[k]='yes' if v else 'no'
        elif k=='played' and op in ('ge','lt'):p['date_from' if op=='ge' else 'date_to']=v.replace('-','/')
        elif k=='day':
            p['date_from']=v.replace('-','/');p['date_to']=(date.fromisoformat(v)+timedelta(days=1)).isoformat().replace('-','/')
        elif k=='holding':research['holding']=[v]
        elif k=='pre' and v in ('rfi','isolate'):p.update(stat='RFI' if v=='rfi' else 'Iso',stat_outcome='hits')
        elif k=='pre':research['pre_event']=v
        elif k=='post':research['post_street'],research['post_action']=v.split(':')
        elif k=='relative':
            s,pos=v.split(':');ts.append(dict(kind=pos,street=STREET[s]))
        elif k=='role_keys':
            role,state=v.split(':')
            if role=='any':role='sole'
            if role=='aggressor':raise NotExposed('aggressor requires postflop street')
            if state=='absent':raise NotExposed('role absent is excluded, not a clickable stack cell')
            spec=dict(basis='opponent',edges=[1],role=role,street=0)
            if state not in ('unique','ambiguous'):spec['position']=state
            p['stack_filter']=dict(spec=spec,cells=[dict(band=b) for b in ([-3] if state=='ambiguous' else [0,1])])
        elif k in ('pre_line','hero_pre_line'):
            if op=='prefix':raise NotExposed('UI offers exact, fragment and ordered; not prefix')
            mode=('hero' if k=='hero_pre_line' and op=='exact' else 'ordered' if op=='sequence' else 'exact')
            who='hero' if k=='hero_pre_line' else 'any'
            ts.append(dict(kind='line',street=0,mode=mode,steps=[dict(who=who,action=vv) for vv in v]))
        elif k=='street_sequence':
            from itertools import groupby
            for ss,terms in groupby([vv.split(':') for vv in v],lambda x:x[0]):
                ts.append(dict(kind='line',street=STREET[ss],mode='ordered',steps=[dict(who='villain' if who=='other' else who,action=ac) for _,who,ac in terms]))
        elif k=='hero_exit' and v in STREET:
            # Exit via fold; distinct from last street seen at reception of pot.
            p['street']=v;p['action']='folds'
        elif k=='roles':
            if v=='aggressor':raise NotExposed('aggressor requires postflop street')
            ts.append(dict(kind='heroRole',role=v,street=0))
        elif k in ('seen','acted'):ts.append(dict(kind=k,street=STREET[v]))
        elif k=='vs_positions':research['opponent']=v
        elif k=='hero_cards':p['hero_card2' if 'hero_card' in p else 'hero_card']=v
        elif k=='pot_type':research['pots']=v
        elif k=='raises' and op=='ge' and v==2:research['pots']='reraised'
        elif k in ('limped','split'):
            item=dict(kind=k);ts.append(item if v else dict(kind='not',items=[item]))
        elif k=='id' and op=='contains':p['search']=v
        elif k in ('net','ev','delta') and op in ('eq','le','ge'):
            if op in ('eq','le'):p[k+'_max']=num(v)
            if op in ('eq','ge'):p[k+'_min']=num(v)
        elif k in ('ev','delta') and op=='null':ts.append(dict(kind='missing'))
        elif k=='bb' and op in ('eq','le','ge'):
            if op in ('eq','le'):p['bb_to']=v
            if op in ('eq','ge'):p['bb_from']=v
        elif k=='effective_bb' and op in ('ge','lt','eq'):
            if op in ('eq','ge'):p['min_bb']=num(v)
            if op in ('eq','lt'):p['max_bb']=math.nextafter(num(v),math.inf) if op=='eq' else num(v)
        else:raise NotExposed(f'not a native history filter: {k}/{op}')
    walk(tree)
    if skip:return None
    if ts:research['tree']={'v':1,**(ts[0] if len(ts)==1 else dict(kind='and',items=ts))}
    if research:p['research']=research
    sort,di=order.split(':');p['descending']=di=='desc';p['chips']=sort not in ('net_bb','ev_bb')
    sort=dict(net_bb='net',ev_bb='ev',effective_bb='effective').get(sort,sort)
    if sort not in ('played','net','ev','effective','position'):raise NotExposed('not a native sort: '+sort)
    p['sort']=sort
    return p

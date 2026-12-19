"""Independent NLHE prefix replay; nominal BB, deferred refunds, per-player reopening."""
STREETS=('preflop','flop','turn','river')
class ValidationError(ValueError): pass

def integer(x):
    if type(x) is not int or x<0: raise ValidationError('expected nonnegative integer')
    return x

class DecisionOracle:
    def __init__(self,c):
        self.bb=integer(c['big_blind']); self.sb=integer(c['small_blind'])
        if not 0<self.sb<=self.bb: raise ValidationError('blinds')
        rows=c['players']; self.order=[r['id'] for r in sorted(rows,key=lambda r:r['seat'])]
        if not 2<=len(rows)<=9 or len(set(self.order))!=len(rows) or len({r['seat'] for r in rows})!=len(rows): raise ValidationError('players')
        self.button=c['button']; self.p={r['id']:dict(stack=integer(r['stack']),initial_stack=r['stack'],seat=r['seat'],folded=False,street_contributed=0,total_contributed=0,ante_contributed=0,returned=0) for r in rows}
        if self.button not in self.p or any(not p['stack'] for p in self.p.values()): raise ValidationError('button/stack')
        self.street=0; self.seen={}; self.step=self.bb; self.price=self.bb
        for i,a in c.get('antes',{}).items():
            if i not in self.p: raise ValidationError('ante player')
            self.pay(i,integer(a),True)
        after=self.after(self.button); sb,bb=(self.button,after[0]) if len(rows)==2 else after[:2]
        self.pay(sb,self.sb); self.pay(bb,self.bb); self.anchor=bb; self.close()
    def after(self,i):
        k=self.order.index(i); return self.order[k+1:]+self.order[:k]
    def pay(self,i,a,ante=False):
        p=self.p[i]; a=min(a,p['stack']); p['stack']-=a; p['total_contributed']+=a; p['ante_contributed' if ante else 'street_contributed']+=a
    def live(self): return [i for i in self.order if not self.p[i]['folded']]
    def active(self): return [i for i in self.live() if self.p[i]['stack']]
    def target(self,i):
        if len(self.active())<=1: return max((self.p[j]['street_contributed'] for j in self.live() if j!=i),default=0)
        return self.price
    def needs(self,i):
        if i not in self.active() or len(self.live())<=1: return False
        return self.p[i]['street_contributed']<self.target(i) or (len(self.active())>1 and i not in self.seen)
    def current_actor(self):
        return next((i for i in self.after(self.anchor)+[self.anchor] if self.needs(i)),None)
    def close(self):
        if self.current_actor() is not None: return
        ranked=sorted(self.order,key=lambda i:self.p[i]['street_contributed'],reverse=True); p,q=(self.p[i] for i in ranked[:2]); d=p['street_contributed']-q['street_contributed']
        if d and not p['folded']:
            p['street_contributed']-=d; p['total_contributed']-=d; p['stack']+=d; p['returned']+=d
    def bounds(self,i):
        p=self.p[i]; call=max(0,self.target(i)-p['street_contributed']); cap=p['street_contributed']+p['stack']; minimum=self.bb if self.price<self.bb else self.price+self.step
        right=i not in self.seen or self.price-self.seen[i]>=self.step or (self.seen[i]==0 and self.price>0)
        raise_ok=right and len(self.active())>1 and cap>self.price
        return call,cap,minimum,right,raise_ok
    def legal_actions_for_current(self):
        i=self.current_actor()
        if i is None:return []
        call,cap,m,r,ok=self.bounds(i); a=['fold','call'] if call else ['check']
        if ok:a+=['bet' if self.price==0 else 'raise']
        if ok or (call and self.p[i]['stack']<=call):a+=['all_in']
        return a
    def apply_action(self,a):
        i=self.current_actor(); t=a.get('type')
        if i is None or a.get('player')!=i or t not in self.legal_actions_for_current():raise ValidationError('illegal action')
        p=self.p[i]; call,cap,m,r,ok=self.bounds(i)
        if t=='fold':p['folded']=True
        elif t=='call':self.pay(i,call)
        elif t in ('bet','raise','all_in'):
            to=cap if t=='all_in' else integer(a['to'])
            if to<=self.price:
                if t!='all_in' or to>self.target(i):raise ValidationError('invalid all-in call')
                self.pay(i,p['stack'])
            else:
                if not ok or to>cap or (to<m and to!=cap):raise ValidationError('raise size/right')
                old=self.price; self.pay(i,to-p['street_contributed']); self.price=to
                if old<self.bb and to>=self.bb:self.step=to
                elif to-old>=self.step:self.step=to-old
        self.seen[i]=self.price; self.anchor=i; self.close()
    def advance_to(self,s):
        if s not in STREETS or STREETS.index(s)<self.street:raise ValidationError('street')
        while self.street<STREETS.index(s):
            if self.current_actor() is not None or len(self.live())<2:raise ValidationError('open/finished hand')
            self.street+=1; self.price=0; self.step=self.bb; self.seen={}; self.anchor=self.button
            for p in self.p.values():p['street_contributed']=0
    def pots(self):
        # Provisional layers: unmatched chips remain visible until betting closes.
        levels=sorted({p['total_contributed'] for p in self.p.values()}-{0})
        result=[]; prev=0
        for level in levels:
            contributors=[j for j in self.order if self.p[j]['total_contributed']>=level]
            eligible=tuple(j for j in contributors if not self.p[j]['folded'])
            amount=(level-prev)*len(contributors); prev=level
            if not eligible:
                eligible=tuple(self.live())
            if result and result[-1]['eligible']==eligible:result[-1]['amount']+=amount
            else:result.append(dict(amount=amount,eligible=eligible))
        return result
    def state(self):
        i=self.current_actor(); ps={j:dict(p,all_in=p['stack']==0) for j,p in self.p.items()}; total=sum(p['total_contributed'] for p in ps.values()); ante=sum(p['ante_contributed'] for p in ps.values()); street=sum(p['street_contributed'] for p in ps.values()); closed=i is None
        call,cap,m,right,ok=self.bounds(i) if i else (None,None,None,False,False)
        return dict(pots=self.pots(),bustable_opponents=[j for j in self.live() if i is not None and j!=i and ps[i]['initial_stack']>=ps[j]['initial_stack']],players=ps,next_actor=i,current_street=STREETS[self.street],current_bet=self.target(i) if i else max(p['street_contributed'] for p in ps.values()),total_pot=total,ante_pot=ante,current_street_pot=street,previous_streets_contributions=total-ante-street,call_to_match=call,call_amount=min(call,ps[i]['stack']) if i else None,min_raise_to=m,min_legal_raise_to=min(m,cap) if ok else None,max_raise_to=cap,can_raise=ok,can_reopen=right,legal_actions=self.legal_actions_for_current(),last_full_raise_size=self.step,betting_closed=closed,hand_complete=len(self.live())==1 or (closed and self.street==3),uncalled_returned={j:p['returned'] for j,p in ps.items()},effective_stacks={j:{k:min(ps[j]['stack'],ps[k]['stack']) for k in self.live() if k!=j} for j in self.live()})

def restore_state(config,actions=None,stop_before_index=None):
    o=DecisionOracle(config); acts=config.get('actions',[]) if actions is None else actions
    if stop_before_index is not None:acts=acts[:integer(stop_before_index)]
    for a in acts:
        if 'street' in a:o.advance_to(a['street'])
        if a['type']!='street':o.apply_action(a)
    if stop_before_index is None and 'current_street' in config:o.advance_to(config['current_street'])
    return o.state()

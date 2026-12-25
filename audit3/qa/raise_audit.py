"""Reconstruct the physical and documented formal raising opportunities for actual divergent decision IDs."""
import argparse,gzip,json,re
from pathlib import Path
import validate
from rules import Dealer
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--diff',required=True,type=Path);a.add_argument('--raw',required=True,type=Path);a.add_argument('--out',required=True,type=Path);arg=a.parse_args()
 diff={tuple(v['key']):v for line in gzip.open(arg.diff,'rt') if (v:=json.loads(line))['family']=='decision:raise_legal'};wanted={h for h,i in diff};out=[]
 class Trace(Dealer):
    def action(self,n,k,v=0,allin=False,delta=None):
        if n=='Hero':
            others=[p for p in self.awake() if p!=n];maxima={p:self.live[p]+self.stack[p] for p in others};remaining=self.stack[n];owes=max(0,self.bet-self.live[n])
            prev=self.acted.get(n);reopens=not prev or not prev[2] or self.bet-prev[0]>=prev[1]
            formal=bool(remaining>owes and others and reopens)
            strategic=bool(formal and any(a>self.bet for a in maxima.values()))
            trace.append(dict(street=self.street,wager=self.bet,hero_remaining=remaining,hero_due=owes,opponent_max_live=maxima,raising_rights_open=bool(reopens),formal=int(formal),strategic=int(strategic)))
        return super().action(n,k,v,allin,delta)
 validate.Dealer=Trace
 for b in re.split(r'(?m)(?=^Poker Hand #)',arg.raw.read_text()):
    if not b.strip():continue
    h=re.match(r'Poker Hand #(\w+):',b)[1]
    if h not in wanted:continue
    trace=[];validate.parse(b)
    for i,r in enumerate(trace):
        if (h,i) in diff:
            x=diff[h,i];out.append(dict(hand=h,index=i,expected=x['expected'],actual=x['actual'],independent=r,explained=(x['expected']==r['strategic'] and x['actual']==r['formal'])))
 assert len(out)==len(diff)
 res={'tested':len(out),'explained':sum(r['explained'] for r in out),'rows':out}
 arg.out.write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(res['explained'],res['tested'])
if __name__=='__main__':main()

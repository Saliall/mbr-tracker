"""Post-freeze candidate acceptance of parser only; does not substitute for native import or end-to-end analytics."""
import argparse,sys,re,json,hashlib
from collections import Counter
from pathlib import Path
import validate
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--product',type=Path,required=True);a.add_argument('--raw',type=Path,required=True);a.add_argument('--out',type=Path,required=True);args=a.parse_args()
 sys.path.insert(0,str(args.product.resolve()));from core import parse;from decision_state import decisions
 counts=Counter();errors=[]
 def eq(k,i,x,y):
    counts[k]+=1
    if x!=y and len(errors)<50:errors.append([k,i,str(x),str(y)])
 for b in re.split(r'(?m)(?=^Poker Hand #)',args.raw.read_text()):
    if not b.strip():continue
    q=validate.parse(b);i=q['hid']
    try:
        # Both core / UI replay must accept the identical unedited hand.
        g=parse(b);d=decisions(b);counts['accepted-core']+=1;counts['accepted-decision-replay']+=1
    except Exception as e:errors.append([i,'rejected',str(e)]);continue
    for n,z in g.players.items():
        eq('player:ledger',[i,n],[q['initial'][n],q['put'].get(n,0),q['winners'].get(n,0)],[z.stack,z.paid,z.won]);eq('player:folded',[i,n],n in q['folded'],bool(z.folded))
        eq('player:holes',[i,n],sorted(q['holes'].get(n,[])),sorted(z.cards))
    eq('hand:pot',i,sum(q['put'].values()),g.pot);eq('hand:board',i,q['board'],list(g.board))
    pre=b.split('*** HOLE CARDS ***')[0];summ=b.split('*** SUMMARY ***')[1]
    for role,ab in [('small blind','SB'),('big blind','BB')]:
        if 'posts '+role in pre:continue
        m=re.search(r'(?m)^Seat \d+: (\w+) (?:\(button\) )?\('+role+r'\)',summ)
        if not m:continue
        n=m[1];eq('empty-blind assignment',[i,n],True,g.players[n].position in ({'SB','BTN/SB'} if ab=='SB' else {'BB'}))
        eq('no fictitious zero post',[i,n],False,any(actor==n and k==role for st,actor,k,v in g.actions))
 out={'inputs':{'raw':hashlib.sha256(args.raw.read_bytes()).hexdigest(),'core.py':hashlib.sha256((args.product/'core.py').read_bytes()).hexdigest(),'decision_state.py':hashlib.sha256((args.product/'decision_state.py').read_bytes()).hexdigest()},'checks':counts,'errors':errors,'total':sum(counts.values())}
 args.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(counts, len(errors),errors[:5]);return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())

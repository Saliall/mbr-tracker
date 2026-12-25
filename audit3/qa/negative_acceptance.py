#!/usr/bin/env python3
"""Independent adversarial inputs for the product-boundary patch. Does not alter archived hands."""
import argparse,json,re,sys
from pathlib import Path
from validate import parse as referee
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--product',type=Path,required=True);a.add_argument('--raw',type=Path,required=True);a.add_argument('--out',type=Path,required=True);args=a.parse_args();sys.path.insert(0,str(args.product.resolve()));import core,decision_state
 base=Path(__file__).with_name('dual_exhausted_blind.txt').read_text();referee(base)
 lookup={re.match(r'Poker Hand #(\w+):',b)[1]:b for b in re.split(r'(?m)(?=^Poker Hand #)',args.raw.read_text()) if b.strip()}
 def replace1(s,x,y):assert x in s,x;return s.replace(x,y,1)
 a=lookup['BR853000020017'];b=lookup['BR853003790069'];c=lookup['BR853000470066']
 cases={'muck positive':(True,a),'forced ante missing SB positive':(True,b),'forced ante missing BB positive':(True,c),'two ante-exhausted original':(True,base),
   'forced suffix inconsistent with stack':(False,replace1(base,'Hero: posts the ante 4','Hero: posts the ante 4 and is all-in')),
   'two competing SB markers':(False,replace1(base,'D showed','D (small blind) showed')),
   'wrong exhausted player as SB':(False,replace1(replace1(base,'B (small blind) showed','B showed'),'D showed','D (small blind) showed')),
   'non-exhausted player marked as SB':(False,replace1(replace1(base,'B (small blind) showed','B showed'),'Hero (button) showed','Hero (button) (small blind) showed')),
   'premature muck preflop':(False,replace1(base,'Hero: calls 20','Hero: mucks hand')),
   'premature river muck facing wager':(False,replace1(base,'*** RIVER *** [Tc Jc Qc Kc] [Ac]\nC: checks\nHero: checks','*** RIVER *** [Tc Jc Qc Kc] [Ac]\nC: bets 20\nHero: mucks hand'))
 }
 results={};failed=[]
 for k,(good,raw) in cases.items():
    d={}
    for api,f in [('core',core.parse),('decision-replay',decision_state.decisions)]:
        try:
            q=f(raw);d[api]='accepted';actual=True
            if good and api=='core' and k=='muck positive':assert not q.players['Sim06'].cards and not q.players['Sim06'].folded
        except ValueError as ex:d[api]=str(ex);actual=False
        if good!=actual:failed.append([k,api])
    results[k]=d
 out={'cases':results,'failures':failed};args.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(failed);return int(bool(failed))
if __name__=='__main__':raise SystemExit(main())

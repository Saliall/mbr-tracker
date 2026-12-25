"""Post-freeze ONLY: classify exact missing IDs against the unmodified baseline parser.
For diagnosis strip only nonmonetary muck or redundant forced all-in annotation in
ephemeral control strings. Never replace frozen inputs, actual baseline or expected.
"""
import argparse,gzip,json,sys,re
from pathlib import Path
from collections import Counter
import validate
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--product',type=Path,required=True);a.add_argument('--actual',type=Path,required=True);a.add_argument('--raw',type=Path,required=True);a.add_argument('--out',type=Path,required=True);opts=a.parse_args()
 sys.path.insert(0,str(opts.product.resolve()));from core import parse
 ids={json.loads(l)['id'] for l in gzip.open(opts.actual/'hands.jsonl.gz','rt')};before=Counter();after=Counter();examples={}; fixes=Counter();rawids=[]
 def categorize(e):return re.sub(r'\b\d+\b','N',e)
 for b in re.split(r'(?m)(?=^Poker Hand #)',opts.raw.read_text()):
    if not b.strip():continue
    hid=re.match(r'Poker Hand #(\w+):',b)[1]
    if hid in ids:continue
    rawids.append(hid);r=validate.parse(b)
    try:parse(b);k='accepted by core / missing downstream'
    except ValueError as ex:k=categorize(str(ex))
    before[k]+=1;examples.setdefault(k,[]).append(hid)
    tweak=re.sub(r'(?m)^([^:\n]+: posts (?:the ante|small blind|big blind) [\d,]+) and is all-in$',r'\1',b)
    tweak=re.sub(r'(?m)^[^:\n]+: mucks hand\n','',tweak)
    try:
        g=parse(tweak)
        assert r['nets']=={n:p.won-p.paid for n,p in g.players.items()}
        after['accepted + same all-player chip nets']+=1
    except (ValueError,AssertionError) as ex:
        c=categorize(str(ex) or 'net mismatch');after[c]+=1;examples.setdefault('semantic-control: '+c,[]).append(hid)
 out={'rejected_n':len(rawids),'missing_ids':sorted(rawids),'before':before,'after_two_text_controls':after,'examples':{k:v[:5] for k,v in examples.items()}};opts.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print({k:v for k,v in out.items() if k!='missing_ids'})
if __name__=='__main__':main()

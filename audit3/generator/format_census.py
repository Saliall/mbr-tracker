"""Count the disputed text grammars without using any tracker parser."""
import argparse,collections,hashlib,json,re
from pathlib import Path
C=collections.Counter
PATS={'mucks':r': mucks hand$', 'ante':r': posts the ante \d+ and is all-in$', 'sb':r': posts small blind \d+ and is all-in$', 'bb':r': posts big blind \d+ and is all-in$'}
def run(p):
 b=p.read_bytes(); groups={g:set() for g in PATS}; lines=C(); intersections=C()
 for h in b.decode().strip().split('\n\n'):
  hid=re.match(r'Poker Hand #(BR\d+):',h)[1];types=[]
  for key,pat in PATS.items():
   amount=len(re.findall(pat,h,re.M))
   if amount:groups[key].add(hid);lines[key]+=amount;types.append(key)
  if types:intersections['+'.join(sorted(types))]+=1
 all_ids=set.union(*groups.values())
 return dict(hh_sha256=hashlib.sha256(b).hexdigest(),line_counts=lines,hand_counts={g:len(v) for g,v in groups.items()},intersections=intersections,union_n=len(all_ids),union_ids=sorted(all_ids))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('hands',type=Path);print(json.dumps(run(p.parse_args().hands),sort_keys=True,indent=2))

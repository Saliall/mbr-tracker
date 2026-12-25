"""Descriptive corpus inventory; reads canonical RAW only, not a stats/EV oracle."""
import argparse,collections,datetime,hashlib,json,re
from pathlib import Path
C=collections.Counter
def describe(src):
 raw=src.read_bytes()
 seats=C();classes=C();levels=C();limits=C();ranks=C();show=C();allinst=C();gaps=C();n=0;canon=set();body=set();dates=[];stages=C();hero_depth=C();at_limit=C();sid=set();maxgap=0;prev=None;rel={}
 for hh in raw.decode().strip().split('\n\n'):
  lines=hh.splitlines();h=lines[0];info=re.search(r'#(BR\d+): Tournament #(\d+).*?\$(\d+(?:\.\d+)?).*Level(\d+)\((\d+)/(\d+).* - ([\d/ :]+)$',h)
  ident,tid,stake,level,sb,bb,date=info.groups(); assert ident not in sid;sid.add(ident);bb=int(bb);limits[stake]+=1;levels[int(level)]+=1
  stamp=datetime.datetime.strptime(date,'%Y/%m/%d %H:%M:%S'); gap=(stamp-prev).total_seconds() if prev else None;prev=stamp
  if gap in (0,1799,1800,1801):gaps[int(gap)]+=1
  begin,sep,summary=hh.partition('*** SUMMARY ***');n+=1
  cap=int(re.search(r'(\d+)-max',lines[1]).group(1));stages[{5:'Rush',9:'Final'}[cap]]+=1
  stacks=re.findall(r'^Seat \d+: (\w+) \((\d+) in chips\)$',begin,re.M);seats[len(stacks)]+=1
  hstack=int(dict(stacks)['Hero']);depth=hstack/bb
  b='<=1' if depth<=1 else '(1,5]' if depth<=5 else '(5,10]' if depth<=10 else '(10,20]' if depth<=20 else '(20,50]' if depth<=50 else '>50';hero_depth[b]+=1
  a,b=re.search(r'Dealt to Hero \[(\w\w) (\w\w)\]',begin).groups();a,b=sorted((a,b),key=lambda c:'23456789TJQKA'.index(c[0]),reverse=True);cl=a[0]+b[0]+('' if a[0]==b[0] else 's' if a[1]==b[1] else 'o');classes[cl]+=1
  anonbody='\n'.join(lines[2:]);body.add(hashlib.sha256(anonbody.encode()).digest())
  act='forced';seen=set();streets={'*** HOLE':'preflop','*** FLOP':'flop','*** TURN':'turn','*** RIVE':'river'}
  for ln in begin.splitlines():
   if ln[:8] in streets:act=streets[ln[:8]]
   if ' and is all-in' in ln:seen.add(act)
  for q in seen:allinst[q]+=1
  canon.add(hashlib.sha256(hh.encode()).digest())
 return dict(hands=n,unique_hand_ids=len(sid),unique_full_transcripts=len(canon),unique_bodies_without_header_or_table=len(body),stages=stages,seated_players=seats,visible_hh_by_entry_usd=limits,visible_by_blind_level=levels,distinct_starthand_classes=len(classes),min_class_frequency=min(classes.values()),max_class_frequency=max(classes.values()),hero_starting_stack_bb=hero_depth,any_allin_marker_per_hand_by_street=allinst,critical_global_gaps_seconds=gaps,scope='Raw body uniqueness includes concrete actors, cards, stacks and actions. Classes are 13 pairs + 78 suited + 78 offsuit; all-in presence counts overlap across streets.')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('hands',type=Path);print(json.dumps(describe(p.parse_args().hands),indent=2,sort_keys=True))

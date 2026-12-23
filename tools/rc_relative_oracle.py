"""Independent decision-prefix oracle for open flop bets. No history is published."""
import argparse, re, json, sqlite3, sys, time
from pathlib import Path
from collections import defaultdict, Counter
from rc_real_acceptance import members,integer,sig,br_id

def live_open_bet(text):
 h,table=text.splitlines()[:2]
 maxseat,button=map(int,re.search(r"(\d+)-max Seat #(\d+)",table).groups())
 if '*** FLOP ***' not in text: return None
 seats={n:(int(i),integer(s)) for i,n,s in re.findall(r'^Seat (\d+): (.+?) \(([\d,]+) in chips\)$',text.split('*** HOLE CARDS ***')[0],re.M)}
 funds={p:v[1] for p,v in seats.items()}; invested=defaultdict(int);folded=set();street=-1; borrowed=None
 for ln in text.splitlines()[2:]:
  if ln.startswith('*** '):
   if 'HOLE CARDS' in ln:street=0
   elif 'FLOP' in ln:street=1;invested.clear()
   elif street==1: break
  a=re.fullmatch(r'(.+?): (posts the ante|posts small blind|posts big blind|raises|calls|bets|checks|folds)(?: ([\d,]+))?(?: to ([\d,]+))?(?: and is all-in)?',ln)
  if not a:
   r=re.fullmatch(r'Uncalled bet \(([\d,]+)\) returned to (.+)',ln)
   if r: funds[r[2]]+=integer(r[1]); invested[r[2]]-=integer(r[1])
   continue
  p,k=a[1],a[2]
  if k=='folds':folded.add(p)
  if k=='bets' and street==1 and p=='Hero':
   live=[q for q in seats if q not in folded and funds[q]>0]
   if len(live)<2: raise ValueError('bad bet against empty roster')
   clockwise=sorted(live,key=lambda q:(seats[q][0]-button-1)%maxseat)
   return 'ip' if clockwise[-1]=='Hero' else 'oop' if clockwise[0]=='Hero' else 'middle'
  if a[3] is None:continue
  if k=='raises':v=integer(a[4])-invested[p]
  else:v=integer(a[3])
  funds[p]-=v
  if k!='posts the ante':invested[p]+=v
 return None

def main(src,dbp,files,focus_from=None,focus_to=None):
 sys.path.insert(0,str(src.resolve()))
 import explorer,line_filters,stack_analytics
 c=sqlite3.connect(dbp.resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;line_filters.register(c);stack_analytics.register(c)
 stage=dict(c.execute('select id,stage from hands'))
 correct=defaultdict(set);truth0=time.monotonic()
 for path in files:
  for t in members(path.read_bytes()):
   if 'Poker Hand #' not in t:continue
   for text in re.split(r'(?m)(?=^Poker Hand #)',t):
    if not text.strip():continue
    stamp=text.splitlines()[0].split(' - ')[-1]
    if focus_from and stamp<focus_from or focus_to and stamp>=focus_to:continue
    i=br_id(text);pos=live_open_bet(text)
    if pos:correct[(stage[i],pos)].add(i)
 print('independent source prefix runtime',round(time.monotonic()-truth0,2),flush=True)
 totalextra=totalmissing=0
 for st in ('rush','final'):
  for spot in ('ip','oop'):
   t=time.monotonic(); f=dict(stage=st,research=dict(post_street='flop',post_action='bets',relative=spot))
   if focus_from:f.update(date_from=focus_from)
   if focus_to:f.update(date_to=focus_to)
   q,args=explorer.scope(f); actual={r[0] for r in c.execute('SELECT h.id'+q,args)}
   truth=correct[(st,spot)];extra=actual-truth;missing=truth-actual;totalextra+=len(extra);totalmissing+=len(missing)
   print(st,spot,'raw',len(truth),'tracker',len(actual),'extra',len(extra),sorted(extra)[:4],'missing',len(missing),sorted(missing)[:4],round(time.monotonic()-t,2),flush=True)
 c.close();return (totalextra,totalmissing)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source',required=True,type=Path);p.add_argument('--db',required=True,type=Path);p.add_argument('--start');p.add_argument('--end');p.add_argument('archive',nargs='+',type=Path);a=p.parse_args()
 diff=main(a.source,a.db,a.archive,a.start,a.end);sys.exit(int(any(diff)))

#!/usr/bin/env python3
"""Independent audit of raw synthetic HH + tournament history; no tracker or generator imports."""
import argparse, csv, gzip, hashlib, json, re, sys, zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from rules import Dealer, Invalid, need
from financial_checks import financial
D='[0-9][0-9,]*'
def num(s):return int(s.replace(',',''))
def asdt(s):return datetime.strptime(s,'%Y/%m/%d %H:%M:%S')
def blobs(paths):
    for p in paths:
        p=Path(p)
        if p.is_dir(): yield from blobs(sorted(k for k in p.rglob('*') if k.is_file() and k.suffix in {'.txt','.gz','.zip'}))
        elif p.suffix=='.gz':
            with gzip.open(p,'rt',encoding='utf-8-sig') as f: yield str(p),f.read()
        elif p.suffix=='.zip':
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    if n.endswith('.txt'):yield n,z.read(n).decode('utf-8-sig')
        else:yield str(p),p.read_text(encoding='utf-8-sig')

def match(pattern,line,flags=0):
    m=re.fullmatch(pattern,line,flags)
    need(m,f"unparsed line: {line!r} ({pattern[:70]})");return m.groups()

def parse(block,masked=None):
    lines=[x.strip() for x in block.splitlines() if x.strip()]; i=0
    hid,tid,sb,bb,ante,dt=match(rf"Poker Hand #(\w+): Tournament #(\d+), .+?Hold'em No Limit - Level\s*\d+\s*\(({D})/({D})(?:\(({D})\))?\) - ([\d/: -]+)",lines[i]);i+=1
    dt=asdt(dt);sb,bb,ante=num(sb),num(bb),num(ante or '0')
    table,cap,btn=match(r"Table '([^']+)' (\d+)-max Seat #(\d+) is the button",lines[i]);i+=1
    seats={}
    while lines[i].startswith('Seat '):
        sid,n,stack=match(rf"Seat (\d+): (.+) \(({D}) in chips\)",lines[i]);i+=1;sid=int(sid)
        need(sid not in seats and 1<=sid<=int(cap),"invalid seat");seats[sid]=(n,num(stack))
    cap=int(cap);need(cap in (5,9),"unsupported stage");d=Dealer(seats,int(btn),sb,bb)
    acts=[]; allin_decisions=[]; collect=Counter();summary=False;total=None;labels=Counter();summseat=set();reveal=False
    for line in lines[i:]:
        if line.startswith('*** SUMMARY ***'):
            need(not summary,"duplicate SUMMARY");summary=True;continue
        if summary:
            if line.startswith('Total pot '):
                a,r=match(rf'Total pot ({D}) \| Rake ({D})',line)
                need(total is None and num(r)==0,"repeated total/rake in tournament");total=num(a);continue
            if line.startswith('Board '):
                b,=match(r'Board \[([^\]]+)\]',line);need(b.split()==d.board,"summary board mismatch");continue
            if line.startswith('Seat '):
                s,desc=match(r'Seat (\d+): (.+)',line);s=int(s)
                need(s in seats and s not in summseat,"summary seat missing/duplicate")
                name=seats[s][0];need(desc==name or desc.startswith(name+' '),"summary player mismatch");summseat.add(s)
                labels_here=re.match(r'(?: \((?:button|small blind|big blind)\))*',desc[len(name):]).group()
                circular=d.ring(d.names[d.button]);blind_sb=d.names[d.button] if len(d.seats)==2 else circular[0]
                if '(button)' in labels_here:need(s==d.button,'false summary button')
                if '(small blind)' in labels_here:need(name==blind_sb,'false summary small blind')
                if '(big blind)' in labels_here:need(name==d.big,'false summary big blind')
                hole=re.search(r'(?:showed|mucked) \[([^\]]+)\]',desc)
                if hole:d.show(name,hole.group(1).split())
                won=re.search(r'(?:won|collected) \(([\d,]+)\)',desc)
                if won:need(collect[name]==num(won.group(1)),"summary award mismatch")
                if 'folded' in desc:need(name in d.out,"summary claims unobserved fold")
                continue
            raise Invalid('unparsed summary: '+line)
        if line=='*** HOLE CARDS ***':
            for n,v in d.initial.items():need(d.fee[n]==min(ante,v),f"ante {n}:{d.fee[n]} vs {ante}")
            d.open();continue
        if line.startswith(('*** FLOP ***','*** TURN ***','*** RIVER ***')):
            k,b=match(r'\*\*\* (FLOP|TURN|RIVER) \*\*\* (.+)',line)
            need(k=={1:'FLOP',2:'TURN',3:'RIVER'}.get(d.street),"bad street marker")
            need(re.fullmatch(r'\[[^\]]+\](?: \[[^\]]+\])?',b),"bad community card syntax")
            cards=' '.join(re.findall(r'\[([^\]]+)\]',b)).split();d.next(cards);continue
        if line in ('*** SHOWDOWN ***','*** SHOW DOWN ***'):
            need(not d.wait,"premature showdown");reveal=True;continue
        if line.startswith('Dealt to '):
            n,c=match(r'Dealt to ([^\[]+?)(?: \[([^\]]+)\])?',line);need(d.street==1 and n in d.initial,'invalid dealt-to')
            if c:d.show(n,c.split())
            continue
        if line.startswith('Uncalled bet'):
            v,n=match(rf'Uncalled bet \(({D})\) returned to (.+)',line);d.returned(n,num(v));labels['refunds']+=1;continue
        if ': ' not in line:
            n,v=match(rf'(.+) collected ({D}) from (?:main |side |the )?pot(?:-?\d+)?',line);collect[n]+=num(v);continue
        n,t=line.split(': ',1);need(n in d.initial,"actor not seated")
        if t.startswith('shows '):
            c,=match(r'shows \[([^\]]+)\](?: .*)?',t);d.show(n,c.split());continue
        if t in ("mucks hand","doesn't show hand","mucks"): continue
        if t.startswith('posts '):
            k,v=match(rf'posts (?:the )?(ante|small blind|big blind) ({D})(?: and is all-in)?',t)
            d.forced(n,k,num(v))
            if not d.stack[n]:allin_decisions.append((1,n))
            continue
        allin=t.endswith(' and is all-in')
        if allin: t=t.removesuffix(' and is all-in')
        if t in ('folds','checks'): k=t[:-1]; v=0;delta=None
        elif t.startswith('raises '):
            inc,to=match(rf'raises ({D}) to ({D})',t);k='raise';v=num(to);delta=num(inc)
        else:
            k,v=match(rf'(calls|bets) ({D})',t);k=k[:-1];v=num(v);delta=None
        d.action(n,k,v,allin,delta)
        if k not in ('fold','check') and not d.stack[n]:allin_decisions.append((d.street,n))
        acts.append((d.street,n,k,v));labels['actions']+=1
    need(summary and total is not None, 'missing pot summary')
    if summseat: need(summseat==seats.keys(),"not all seat summaries supplied")
    if masked is not None:
        for name,c in masked.items():
            need(name not in d.cards,"masked witness overwrites a known holding"); d.show(name,c)
    final=d.finish(total,collect)
    return dict(hid=hid,tid=tid,dt=dt,cap=cap,btn=int(btn),seats=seats,initial=d.initial,final=final,
        sb=sb,bb=bb,ante=ante,board=d.board,holes=d.cards,nets={n:final[n]-v for n,v in d.initial.items()},
        winners=dict(collect),put=dict(d.put),flags=sorted(d.flags),actions=acts,folded=sorted(d.out),allin_decisions=allin_decisions,labels=labels,signature=(cap,len(seats),tuple((s,k) for s,_,k,_ in acts)))

def read_summary(blob):
    m=re.search(r'^Tournament #(\d+),',blob,re.M);need(m,'missing tournament ID');tid=m[1]
    z=re.search(r'^(\d+) Players\s*$',blob,re.M);need(z,'missing field size')
    r=re.search(r'^You finished the tournament in (\d+)(?:st|nd|rd|th) place\.',blob,re.M);need(r,'missing finishing place')
    p=re.search(r'^\s*(\d+)(?:st|nd|rd|th)\s*:\s*Hero\b',blob,re.M)
    if p:need(int(p[1])==int(r[1]),'summary self-contradiction')
    stake,ranks,prizes,paid=financial(blob)
    need(ranks['Hero']==int(r[1]),'Hero place text/line differ')
    return tid,(int(z[1]),int(r[1]),ranks,stake,prizes['Hero'],paid)

def check_sequence(tid,rows,summary,complete):
    seen={}; final=False; first_final=None; eliminated=set(); hero_place=None; seats_at_final={}; final_times=Counter(); possible={}; hero_kos=0; last_rush=None
    for r in sorted(rows,key=lambda h:(h['dt'],int(re.search(r'\d+',h['hid'])[0]))):
        for n,v in r['initial'].items():
            if complete or n=='Hero':
                need(n not in eliminated,f"eliminated reappeared: {n} in {r['hid']}")
                if n in seen:need(seen[n]==v,f"stack discontinuity {n}: {seen[n]}->{v} at {r['hid']}")
                elif complete:need(v==1000,f"first stack {n}: {v}, expected 1000")
        need(not final or r['cap']==9,'Rush after Final')
        if r['cap']==9:
            if not final:
                first_final=len(r['seats'])
                if complete:need(first_final==9 and sum(r['initial'].values())==18000,'invalid final transition')
            final=True
            if complete:need(set(r['initial'])=={n for n in seen if n not in eliminated}|(set(r['initial'])-seen.keys()),'missing or phantom final player')
            for pos,(n,_) in r['seats'].items():
                if n in seats_at_final:need(seats_at_final[n]==pos,'Final table seat suddenly changed')
                seats_at_final[n]=pos
            final_times[r['dt']]+=1
        gone={n for n,v in r['final'].items() if v==0}
        if complete:
            alive=18-len(eliminated)
            for n in gone:
                better=sum(r['initial'][k]>r['initial'][n] for k in gone);tied=sum(r['initial'][k]==r['initial'][n] for k in gone)
                start=alive-len(gone)+better+1;possible[n]=set(range(start,start+tied))
            if r['cap']==5: last_rush=r['dt']
            if r['cap']==9 and r['winners'].get('Hero',0):hero_kos+=len(gone)
        if 'Hero' in gone and complete:
            alive=18-len(eliminated)
            better=sum(r['initial'][n]>r['initial']['Hero'] for n in gone)
            tied=sum(r['initial'][n]==r['initial']['Hero'] for n in gone)
            worst=alive-len(gone)+better+tied; hero_place=set(range(worst-tied+1,worst+1))
        seen.update(r['final']); eliminated.update(gone)
    if complete:
        need(final and len(seen)==18 and len(eliminated)==17 and sorted(seen.values())==[0]*17+[18000],"tournament did not reach sole winner with 18k chips")
        need(max(final_times.values(),default=1)<=1,"overlap at Final")
        if hero_place is None: hero_place={1}
        need(summary is not None,'missing summary')
        players,place,ranks,stake,prize,payout=summary;need(players==18 and place in hero_place,f"reported place {place} disagrees with possible {sorted(hero_place)}")
        for n in seen:need(ranks.get(n) in possible.get(n,{1}),f'finishing order inconsistent: {n} #{ranks.get(n)}')
        need((last_rush-min(r['dt'] for r in rows)).total_seconds()<=600,'natural Rush path exceeds ten minutes')
        if not hero_kos:need(payout==prize,'cash bounty credited to Hero with no possible Final KO')

def audit(args):
    groups=defaultdict(list);used=set(); counts=Counter(); covers=defaultdict(Counter); errs=[];sig=set(); hashes={}
    masked=defaultdict(dict);tested_masked=set()
    if args.masked:
        for record in csv.DictReader(Path(args.masked).open(),delimiter='\t'):
            key=record['hand_id'];n=record['player'];need(n not in masked[key],"duplicate hidden witness");masked[key][n]=record['hidden_physical_holding'].split()
    trace=open(args.trace,'w') if args.trace else None
    def err(s):errs.append(s)
    for tag,paths in [('main',args.hands),('witness',args.witness or [])]:
        for filename,blob in blobs(paths):
            hashes[tag+':'+Path(filename).name]=hashlib.sha256(blob.encode()).hexdigest()
            for b in re.split(r'(?m)(?=^Poker Hand #)',blob):
                if not b.strip():continue
                try:
                    r=parse(b);hid=r['hid'];need(hid not in used,'duplicate hand '+hid);used.add(hid)
                    need(('Hero' in r['initial'])==(tag=='main'),'main/witness Hero assignment')
                    groups[r['tid']].append({k:r[k] for k in ('hid','dt','cap','seats','initial','final','winners')});counts[tag]+=1
                    if hid in masked:
                        physical=parse(b,masked[hid]);need(physical['final']==r['final'],'masked award changed');tested_masked.add(hid)
                    if tag=='main':
                        sig.add(r['signature'])
                        for k,v in [('stage',r['cap']),('seats',len(r['seats'])),('level',(r['sb'],r['bb'],r['ante'])),('board_cards',len(r['board']))]:covers[k][str(v)]+=1
                        for f in r['flags']:covers['special'][f]+=1
                        if trace:trace.write(json.dumps({k:r[k] for k in ('hid','tid','cap','bb','initial','nets','put','winners','flags','actions')},sort_keys=True)+'\n')
                except (Invalid,ValueError,TypeError,KeyError,IndexError,StopIteration) as e:
                    err(f"{tag}:{b.splitlines()[0]}: {type(e).__name__}: {e}")
    if set(masked)!=tested_masked:err('masked witness references an absent/failed hand')
    if trace:trace.close()
    summaries={}
    for filename,b in blobs(args.summaries or []):
        try:
            t,s=read_summary(b);need(t not in summaries,'duplicate summary '+t);summaries[t]=s
        except (ValueError,IndexError,AssertionError,TypeError) as e:err(f"{filename}: {e}")
    if args.expected and counts['main']!=args.expected:err(f"expected {args.expected} main hands, verified {counts['main']}")
    if args.witness and groups.keys()!=summaries.keys():err('tournament summary ID set mismatch')
    for t,rows in groups.items():
        try: check_sequence(t,rows,summaries.get(t),bool(args.witness))
        except (Invalid,ValueError,TypeError,KeyError,IndexError) as e:err(f"tournament {t}: {e}")
    return dict(error_count=len(errs),errors=errs[:50],counts=counts,coverage=covers,distinct_action_shapes=len(sig),
                tournaments=len(groups),summaries=len(summaries),masked_rows_checked=sum(len(masked[k]) for k in tested_masked),input_normalized_sha256=hashes,full_witnesses=bool(args.witness))

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--hands',nargs='+',required=True);a.add_argument('--witness',nargs='+')
    a.add_argument('--summaries',nargs='+');a.add_argument('--masked',help='optional separate physical audit; never used for expected analytics');a.add_argument('--expected',type=int,default=10000);a.add_argument('--trace');a.add_argument('--out')
    args=a.parse_args();out=audit(args);text=json.dumps(out,indent=2,ensure_ascii=False,sort_keys=True)
    if args.out:Path(args.out).write_text(text+'\n')
    print(text);return 1 if out['error_count'] else 0
if __name__=='__main__':sys.exit(main())

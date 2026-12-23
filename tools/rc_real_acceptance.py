"""Private archive QA: independent loose-source oracle vs the actual tracker bridge.

Usage: python tools/rc_real_acceptance.py --source CHECKOUT --db DISPOSABLE_DB FILE.zip [...]
No histories, cards or player identifiers are written to the report. Source archives
and the already imported DB must be exact copies on the local machine. This is
a targeted oracle for MBR, not a second general PokerCraft parser or equity model.
"""
import argparse, io, json, re, sqlite3, sys, zipfile, time
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

def integer(s): return int(s.replace(',', ''))
def br_id(s): return re.match(r'Poker Hand #(BR[0-9]+)',s)[1]
def sig(ids): return sha256(('\n'.join(sorted(ids))+'\n').encode()).hexdigest()

def members(data, depth=0):
    assert depth < 6
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for i in archive.infolist():
            if i.is_dir(): continue
            if i.filename.lower().endswith('.zip'): yield from members(archive.read(i), depth+1)
            elif i.filename.lower().endswith('.txt'): yield archive.read(i).decode('utf-8-sig')

def classify(a,b):
    if a[0]==b[0]: return a[0]+b[0]
    vals='23456789TJQKA'
    return ''.join(sorted((a[0],b[0]),key=vals.index,reverse=True))+('s' if a[1]==b[1] else 'o')

def extract_hand(text):
    head,table,*_=text.splitlines()[:2]
    h=re.search(r"#(BR\d+): Tournament #(\d+), [^\n]*?\$([\d.,]+) Hold'em .*?Level\s*(\d+)\(([\d,]+)/([\d,]+)\(([\d,]+)\)\) - ([\d/: ]+)",head)
    ident,tour,buy,level,sb,bb,ante,stamp=h.groups()
    tab, maximum, button=re.search(r"Table '([^']+)' (\d+)-max Seat #(\d+)",table).groups()
    first=text.partition('*** HOLE CARDS ***')[0]
    seats={n:(int(i),integer(s)) for i,n,s in re.findall(r'^Seat (\d+): (.+?) \(([\d,]+) in chips\)$',first,re.M)}
    deal=re.search(r'^Dealt to Hero\s*\[\s*([2-9TJQKA][cdhs])\s+([2-9TJQKA][cdhs])\s*\]',text,re.M)
    hand=classify(*deal.groups()) if deal else None
    hseat,stack=seats['Hero']; bb=integer(bb)
    btn=len(seats)>=3 and int(button)==hseat
    bbpaid='Hero: posts big blind ' in first; sbpaid='Hero: posts small blind ' in first
    btn=btn and not (bbpaid or sbpaid)
    level=int(level); paid=0; credit=0; live_bet=0
    stacks={p:s for p,(_,s) in seats.items()}
    for n,t,a in re.findall(r'^(.+?): posts (the ante|big blind|small blind) ([\d,]+)',first,re.M):
        v=integer(a); stacks[n]-=v
        if n=='Hero':
            paid+=v
            if t!='the ante': live_bet+=v
    pre=text.partition('*** HOLE CARDS ***')[2].split('***')[0]
    rfi=None; opened=False; others={n for n,s in stacks.items() if n!='Hero' and s>0}
    for n,action in re.findall(r'^(.+?): (folds|checks|calls|raises|bets)\b',pre,re.M):
        if n=='Hero':
            if not opened and btn and others and stacks['Hero']>bb: rfi=int(action=='raises')
            break
        if action=='folds': others.discard(n)
        if action in ('calls','raises','bets'): opened=True
    for ln in text.partition('*** HOLE CARDS ***')[2].split('*** SUMMARY ***')[0].splitlines():
        if ln.startswith(('*** FLOP','*** TURN','*** RIVER')): live_bet=0
        if ln.startswith(('Hero: bets ','Hero: calls ')):
            v=integer(ln.split()[2]); paid+=v; live_bet+=v
        elif ln.startswith('Hero: raises '):
            v=integer(ln.split()[4]); paid+=v-live_bet; live_bet=v
        elif ln.startswith('Uncalled bet (') and ln.endswith(' returned to Hero'):
            v=integer(ln.split('(')[1].split(')')[0]); paid-=v
            # Mandatory ante refunds cannot change the cost of a subsequent
            # raise: there is no remaining opponent with chips in that case.
            live_bet-=v
        elif ln.startswith('Hero collected '): credit+=integer(ln.split()[2])
    net=credit-paid
    return dict(id=ident,t=tour,buy=str(Decimal(buy).normalize()),bb=bb,eff=min(stack,max(s for p,(_,s) in seats.items() if p!='Hero'))/bb,
                cls=hand,btn=btn,rfi=rfi,size=int(maximum),n=len(seats),tab=tab,at=stamp,stack=stack,net=net)

def expected(files):
    hands={}; sums={}; duplicate=0
    for path in files:
        for txt in members(path.read_bytes()):
            if txt.lstrip().startswith('Tournament #'):
                tour=re.search(r'Tournament #(\d+)',txt)[1]
                buy,=re.findall(r'^Buy-in: (.*)$',txt,re.M)
                cost=sum(Decimal(x) for x in re.findall(r'\$([\d.]+)',buy))
                payout=Decimal(re.search(r'You received a total of \$([\d.]+?)\.\s*(?:$|\n)',txt,re.M)[1])
                place=int(re.search(r'You finished the tournament in (\d+)',txt)[1])
                assert tour not in sums
                sums[tour]=(int(cost*100),int(payout*100),place); continue
            for raw in re.split(r'(?m)(?=^Poker Hand #)',txt):
                if not raw.strip(): continue
                h=extract_hand(raw.strip()); duplicate+=h['id'] in hands; hands[h['id']]=h
    groups=defaultdict(list)
    for h in hands.values():
        groups[h['t']].append(h)
    reserved=0
    for tour, group in groups.items():
        group.sort(key=lambda h:(h['at'],h['id']))
        for i,h in enumerate(group):
            h['stage']={5:'rush',9:'final'}.get(h['size'])
            if h['stage']: continue
            lo=hi=i
            while lo>0 and group[lo-1]['size'] not in (5,9):lo-=1
            while hi+1<len(group) and group[hi+1]['size'] not in (5,9):hi+=1
            g=group[max(0,lo-1):hi+2]
            prev=group[lo-1] if lo else None; nxt=group[hi+1] if hi+1<len(group) else None
            contin=all(a['stack']+a['net']==b['stack'] and a['at']<b['at'] for a,b in zip(g,g[1:]))
            if prev and prev['size']==5 and contin:
                if ((not nxt and group[-1]['stack']+group[-1]['net']==0 and sums[tour][2]>9)
                    or (nxt and nxt['size']==9 and nxt['n']>h['n'] and sums[tour][2]<=9)
                    or (nxt and nxt['size']==5 and prev['tab']==h['tab']==nxt['tab'])):
                    h['stage']='rush'
            reserved+=h['stage'] is None
    return hands,sums,duplicate,reserved

def run(db,files,src,all_classes=False):
    sys.path.insert(0,str(src.resolve()))
    import line_filters,stack_analytics,financial,explorer,night_stats,hand_replay
    start=time.monotonic(); raw,money,dups,unknown=expected(files)
    db=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
    line_filters.register(db); stack_analytics.register(db)
    actual={r[0]:(r[1],r[2],r[3]) for r in db.execute('select id,tournament,stage,net from hands')}
    assert set(raw)==set(actual),(len(set(raw)-set(actual)),len(set(actual)-set(raw)))
    bad_net=[]; bad_stage=[]
    for i,h in raw.items():
        tour,stage,net=actual[i]
        assert tour==h['t']
        if net!=h['net']:bad_net.append(i)
        if h['stage'] is not None and h['stage']!=stage:bad_stage.append(i)
    print('net_or_stage_diff',len(bad_net),len(bad_stage),bad_net[:5],bad_stage[:5],flush=True)
    assert not (bad_net or bad_stage or dups or unknown), (len(bad_net),len(bad_stage),dups,unknown)
    ledger={r[0]:(r[1],r[2]) for r in db.execute('select tournament,cost,payout from tournament_finance where not conflict')}
    assert ledger=={t:pair[:2] for t,pair in money.items()}
    cost=sum(s[0] for s in money.values());payout=sum(s[1] for s in money.values())
    finan=financial.report(db,{})
    assert (finan['known'],finan['total']['count'],finan['total']['cost'],finan['total']['payout'],finan['graph'][-1])==(len(money),len(money),cost,payout,[len(money),payout-cost])
    print("counts_finance",len(raw),len(money),dict(Counter(h['stage'] for h in raw.values())),cost,payout,payout-cost,'h_ids_sha',sig(raw),flush=True)
    print('raw_limits',dict(Counter(h['buy'] for h in raw.values())),flush=True)
    scoped_results=[]
    for stage in ('rush','final'):
        for bb_min,bb_max,low,limit in [(None,None,None,None),(120,600,10,'1.00'),(None,None,None,'0.25')]:
            q=dict(stage=stage,chosen=['BTN'],stat='RFI')
            if bb_min:q.update(bb_from=bb_min,bb_to=bb_max,min_bb=low,buyin=limit)
            elif limit:q['buyin']=limit
            hs={i:h for i,h in raw.items() if h['stage']==stage and h['btn'] and h['rfi'] is not None
                and (bb_min is None or bb_min<=h['bb']<=bb_max and h['eff']>=low)
                and (limit is None or Decimal(h['buy'])==Decimal(limit))}
            detail=night_stats.detail(db,q)
            known={i:h for i,h in hs.items() if h['cls'] is not None}
            total=sum(h['rfi'] for h in hs.values())
            assert (detail['hits'],detail['opportunities'],detail['known_hands'])==(total,len(hs),len(known)),(q,'total',(detail['hits'],detail['opportunities'],detail['known_hands']),(total,len(hs),len(known)))
            group=defaultdict(dict)
            for i,h in known.items():group[h['cls']][i]=h
            cells={k:(sum(h['rfi'] for h in x.values()),len(x)) for k,x in group.items()}
            assert cells=={k:(c['hits'],c['opportunities']) for k,c in detail['classes'].items()},q
            prof=explorer.explore(db,{**q,'profile_only':True})
            assert tuple(prof['stats'].get('RFI',[0,0]))==(total,len(hs)),('profile',q)
            specific=sorted({'AA','AKs',max(group,key=lambda k:len(group[k])) if group else '22',
                         next((s for s in ('72o','A2s','KK','82o','33') if s not in group),'72o')})
            sample_checks=0; replay_checks=0; published=[]
            rank='AKQJT98765432'
            grid=[r+r for r in rank]+[r+t+k for j,r in enumerate(rank) for t in rank[j+1:] for k in ('s','o')]
            examine=grid if all_classes and limit is None else list(specific)
            # Include an unfiltered holding across multiple real pages for an independent pagination check.
            if stage=='final' and bb_min: examine=examine+['']
            for cls in examine:
                byclass=group.get(cls,{}) if cls else hs
                for outcome in ('opportunities','hits','missed'):
                    truth={i for i,h in byclass.items() if outcome=='opportunities' or (outcome=='hits')==bool(h['rfi'])}
                    ids=[];z={**q,'page':True,'compact_history':True,'stat_outcome':outcome,'popup_scope':{'holding':cls}}
                    while True:
                        page=explorer.explore(db,{**z,'offset':len(ids)})
                        assert page['count']==len(truth),(z,'count',page['count'],len(truth))
                        ids.extend(r['id'] for r in page['rows'])
                        assert all(r['roster']['Hero']=='BTN' and r['stage']==stage for r in page['rows'])
                        if len(ids)>=page['count']: break
                        assert page['rows']
                    assert len(ids)==len(set(ids)) and set(ids)==truth,('wrong IDs',q,cls,outcome)
                    if ids and cls in specific:
                        for i in (ids[0],) if len(ids)==1 else (ids[0],ids[-1]):
                            replay=hand_replay.load_replay(db,i)
                            assert br_id(replay['raw'])==i and replay['stage']==stage and replay['result']['net']==raw[i]['net'] and replay['bb']==raw[i]['bb']
                            replay_checks+=1
                    sample_checks+=1
                    published.append((cls,outcome,len(ids),sig(ids)))
            print('context_pass',q,total,len(hs),len(cells),sample_checks,replay_checks,flush=True)
            scoped_results.append(dict(scope=q,hits=total,opportunities=len(hs),seen_classes=len(cells),selections=published,replays=replay_checks))
    print('PASS',round(time.monotonic()-start,2),flush=True)
    return dict(hands=len(raw),tournaments=len(money),stage=Counter(h['stage'] for h in raw.values()),all_ids_sha256=sig(raw),cost_cents=cost,payout_cents=payout,net_cents=payout-cost,net_mismatches=len(bad_net),unknown_stages=unknown,checks=scoped_results)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--source',type=Path,required=True);a.add_argument('--db',type=Path,required=True);a.add_argument('--report',type=Path);a.add_argument('--all-classes',action='store_true');a.add_argument('archive',type=Path,nargs='+');o=a.parse_args()
    res=run(o.db,o.archive,o.source,o.all_classes)
    if o.report:o.report.write_text(json.dumps(res,indent=2)+'\n')

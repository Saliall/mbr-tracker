"""Generate self-contained, unlicensed synthetic raw inputs. No non-stdlib deps."""
import argparse, csv, datetime as dt, gzip, hashlib, io, json, random
from collections import Counter
from pathlib import Path
from game import deal,ring,FAMILIES

LIMITS=(25,100,300,1000,2500)
BLINDS=(20,40,60,80,100,150,200,300,400,600,800,1000,1500,2000)
BASE=dt.datetime(2025,9,21,23,37,8)
def money(c):return '$'+('%d.%02d'%divmod(c,100)).rstrip('0').rstrip('.')
def ordn(x):return str(x)+('th' if 11<=x%100<=13 else {1:'st',2:'nd',3:'rd'}.get(x%10,'th'))
def time(sec):return (BASE+dt.timedelta(seconds=sec)).strftime('%Y/%m/%d %H:%M:%S')
def tournament(seed,no):
    rng=random.Random((seed<<64)+no); tid=75000000+no; hid=853000000000+no*10000
    limit=LIMITS[(no-1)%5]; stacks={name:1000 for name in ['Hero']+[f'Sim{i:02}' for i in range(1,18)]}
    bounty=Counter();ranks={};records=[];sec=0;k=0;fj=0;settled=False; prevbb=None; fseat={}
    while len([v for v in stacks.values() if v])>1:
        k+=1
        if k>=2000:raise ValueError(('too many',no,k))
        alive=[name for name,value in stacks.items() if value]; n=len(alive)
        if n>9:
            # At the boundary, limit players at risk so the field cannot skip the final nine.
            nr=min(rng.choices([2,3,4,5],[1,2,4,28])[0],n-8)
            names=rng.sample(alive,nr); ss=sorted(rng.sample(range(1,6),nr))
            occ=dict(zip(ss,names));btn=rng.choice(ss)
            level=min(4,sec//120+1); table=str(1+(k*7+no)%86);mx=5
        else:
            if not settled:
                assert n==9
                ra=alive[:];rng.shuffle(ra);fseat=dict(zip(range(1,10),ra));settled=True
            fj+=1;occ={s:n for s,n in fseat.items() if stacks[n]};ss=sorted(occ);mx=9;table='1'
            if prevbb is None:btn=rng.choice(ss)
            else:
                newbb=ring(ss,prevbb+1)[0];btn=ss[(ss.index(newbb)-(1 if n==2 else 2))%n]
            b=ring(ss,btn);prevbb=b[1 if n==2 else 2]
            level=min(len(BLINDS),5+(fj-1)//10)
        bb=BLINDS[level-1];ante=bb//5;sb=bb//2;before=stacks.copy()
        for attempt in range(150):
            stacks=before.copy()
            family=rng.choice(FAMILIES)
            if n>9 and k>90:family=rng.choice(['jam','flopjam','turnjam','riverjam'])
            if n<=9 and fj>100:family=rng.choice(['jam','flopjam'])
            out,tags,kos,hidden=deal(rng,occ,stacks,btn,sb,bb,ante,family,mask=(no*1871+k)%23==0 and 'Hero' in occ.values())
            # Avoid tied finishing places requiring prize-splitting house policy.
            if len({before[v] for v in kos})==len(kos):break
        else:raise ValueError(('no deal',no,k))
        assert sum(stacks.values())==18000
        assert n<=9 or len(alive)-len(kos)>=9
        if n>9 and sec>=600:raise ValueError(('Rush duration',no,k,sec))
        for j,v in enumerate(sorted(kos,key=lambda p:before[p])):
            ranks[v]=n-j
            if n<=9:
                winners=kos[v]
                awards={25:[6,13,18,25,37,50],100:[25,50,75,100,150,200],300:[75,150,225,300,450,600],1000:[250,500,750,1000,1500,2000],2500:[600,1300,1800,2500,3700,5000]}
                cents=rng.choice(awards[limit]);split,odd=divmod(cents,len(winners))
                for i,w in enumerate(winners):bounty[w]+=split+(i<odd)
        hnum=f'BR{hid+k}'
        head=f"Poker Hand #{hnum}: Tournament #{tid}, Mystery Battle Royale {money(limit)} Hold'em No Limit - Level{level}({sb}/{bb}({ante})) - "
        rest=[f"Table '{table}' {mx}-max Seat #{btn} is the button"]+[f'Seat {s}: {occ[s]} ({before[occ[s]]} in chips)' for s in ss]+out
        records.append((sec, hnum, 'Hero' in occ.values(),head,'\n'.join(rest),mx,family,tags,hidden))
        sec+=rng.randint(2,4) if n>9 else rng.randint(8,19)
    champ=next(p for p,ch in stacks.items() if ch);ranks[champ]=1
    assert set(ranks.values())==set(range(1,19))
    return dict(records=records,tid=tid,limit=limit,ranks=ranks,bounty=bounty)
def sha(b):return hashlib.sha256(b).hexdigest()
def run(dest,seed,count):
    if count<1 or seed<0:raise ValueError('count positive and seed nonnegative')
    if dest.exists() and any(dest.iterdir()):raise ValueError('Output directory must be empty')
    dest.mkdir(parents=True,exist_ok=True);summary=dest/'summaries';summary.mkdir()
    witness=dest.parent/(dest.name+'-witness');witness.mkdir(exist_ok=True)
    total=0;no=0;retained=[];tries=0
    while total<count:
        no+=1;t=tournament(seed,no);nh=sum(z[2] for z in t['records'])
        if 0<nh<=count-total:
            retained.append(t);total+=nh
        else:
            tries+=1
            if tries>20000:raise ValueError('could not reach requested size by whole tournaments')
    ends=-1;starts=[];prev_snap=None;lastvis=-1
    # Merge or separate adjacent tournaments by their FIRST/LAST visible hand timestamps,
    # even when Hero joined a table after other off-camera hands or was knocked out early.
    for j,t in enumerate(retained):
        allsec=[x[0] for x in t['records']];vs=[x[0] for x in t['records'] if x[2]]
        if j==0:start=0
        elif j%6==1:start=lastvis+1799-min(vs)
        elif j%6==2:start=lastvis+1800-min(vs)
        elif j%6==3:start=lastvis+1801-min(vs)
        elif j%6==4:start=lastvis+15-min(vs)
        else:start=max(starts[-1]+1,lastvis-40-min(vs))
        starts.append(start);lastvis=max(lastvis,start+max(vs));ends=max(ends,start+max(allsec))
    counts=Counter(); families=Counter();levels=Counter();hands=[];others=[];provs=[]; manifests=[];hidden_rows=[]
    for j,(t,start) in enumerate(zip(retained,starts)):
        tid=t['tid'];lim=t['limit'];ranks=t['ranks'];bounty=t['bounty'];fee=lim*8//100
        # Nominal components may contain fractions of cents (e.g. 0.125+0.02+0.105).
        entry=(str(lim/200).rstrip('0').rstrip('.') if lim%200 else str(lim//200))
        partb=(str(lim*42/10000).rstrip('0').rstrip('.'))
        amounts={p:({1:4,2:3,3:2}.get(pos,0)*lim) for p,pos in ranks.items()}
        text=[f"Tournament #{tid}, Mystery Battle Royale {money(lim)}, Hold'em No Limit",f'Buy-in: ${entry}+{money(fee)}+${partb}','18 Players',f'Total Prize Pool: {money(lim*9)}','Tournament started '+time(start)]
        for p in sorted(ranks,key=ranks.get):
            text.append(f'{ordn(ranks[p])} : {p}, {money(amounts[p])}')
        text+=[f"You finished the tournament in {ordn(ranks['Hero'])} place.",f"You received a total of {money(amounts['Hero']+bounty['Hero'])}."]
        (summary/f'{tid}.txt').write_text('\n'.join(text)+'\n',encoding='utf8')
        for s,h,seen,head,tail,mx,family,tags,hidden in t['records']:
            full=head+time(start+s)+'\n'+tail
            for player,cards in hidden.items():hidden_rows.append([h,player,cards])
            if seen:
                hands.append((start+s,h,full));counts.update(tags);families[family]+=1;levels[mx]+=1
                provs.append((h,tid,'Rush' if mx==5 else 'Final',family,','.join(tags)))
            else:others.append((start+s,h,full))
        manifests.append([tid,len(t['records']),sum(x[2] for x in t['records'])])
    for seq,path in [(hands,dest/'hands.txt'),(others,witness/'off_camera.txt.gz')]:
        blob=('\n\n'.join(row[2] for row in sorted(seq))+'\n').encode()
        path.write_bytes(gzip.compress(blob,mtime=0) if path.suffix=='.gz' else blob)
    with (witness/'provenance.tsv').open('w',newline='') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n');writer.writerow(('hand_id','tourney_id','stage','planned_family','observed_construction_tags'));writer.writerows(provs)
    with (witness/'masked_export_witness.tsv').open('w',newline='') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n');writer.writerow(('hand_id','player','hidden_physical_holding'));writer.writerows(hidden_rows)
    stats=dict(seed=seed,visible=len(hands),off_camera=len(others),tournaments=len(retained),discarded_for_exact_count=tries,stage=levels,construction_families=families,observed_tags=counts,tournament_counts=manifests)
    (witness/'manifest.json').write_text(json.dumps(stats,indent=1,sort_keys=True)+'\n')
    files=[*dest.rglob('*.txt'),*witness.glob('*')];checks=[sha(f.read_bytes())+'  '+str(f.relative_to(dest.parent)) for f in sorted(files) if f.name!='SHA256SUMS']
    (witness/'SHA256SUMS').write_text('\n'.join(checks)+'\n')
    print(json.dumps({k:v for k,v in stats.items() if k!='tournament_counts'},sort_keys=True))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seed',type=int,default=8675309);p.add_argument('--count',type=int,default=10000);p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.out,a.seed,a.count)


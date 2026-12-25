"""Independent observed Rank/stack on clean 5→9 raw table prefixes; not proof of actual first dealt hand."""
from collections import Counter, defaultdict
import re
from audit2.gaps.stack_paths import ledger
from explorer import explore


def run(c,hands,sums):
    groups=defaultdict(list)
    for i,(t,stamp,raw) in hands.items():groups[t].append((stamp,i,raw))
    reports=explore(c,{'transitions':True});observed={i['id']:i for i in reports['items']};assert set(observed)==set(groups)
    day_chips,day_bb,bins=Counter(),Counter(),Counter();result=Counter();finishes=[]
    for tid,records in groups.items():
        rows=sorted(records);row=observed[tid];rr=[r for r in rows if re.search(r'^Table .+ 5-max ',r[2],re.M)];ff=[r for r in rows if re.search(r'^Table .+ 9-max ',r[2],re.M)];day=rows[0][0][:10];assert row['day']==day
        if len(rr)+len(ff)!=len(records):result['skipped_ambiguous_format']+=1;continue
        assert row['rush']==len(rr)
        if not ff:continue
        assert row['outcome']=='Final' and row.get('place')==sums[tid][3];finishes.append(row['place']);result['verified_final_places']+=1
        if not rr or rr[-1][0]>=ff[0][0] or len(ff)>1 and ff[1][0]==ff[0][0]:continue
        prefix=rr+[ff[0]];states=[ledger(x[2]) for x in prefix];raw=ff[0][2];stacks=[int(s.replace(',','')) for s in re.findall(r'^Seat \d+: .+ \(([\d,]+) in chips\)',raw,re.M)];
        if any(a[0]>=b[0] for a,b in zip(prefix,prefix[1:])) or any(a[0]+a[2]!=b[0] for a,b in zip(states,states[1:])) or sums[tid][3]>len(stacks):continue
        lv=[int(re.search(r'- Level(\d+)\(',x[2])[1]) for x in prefix]
        if lv!=sorted(lv):continue
        chips,bb,_=states[-1];depth=chips/bb;assert (row.get('status'),row.get('first'),row.get('chips'),row.get('bb'))==('Probable start',ff[0][1],chips,depth)
        assert row['rank']==1+sum(x>chips for x in stacks) and abs(row['share']-100*chips/sum(stacks))<1e-8
        b=sum(depth>=k for k in (5,10,15,20,30));cb=sum(chips>=k for k in (500,1000,1500,2000,3000));assert (row['bucket'],row['chipBucket'])==(b,cb)
        bins[b]+=1;day_bb[day]+=depth;day_chips[day]+=chips;result['verified_first_final_chips_bb_rank_share_bins']+=1
    # Do not silently drop unproved starts: check whole-metric equality only on complete oracle domains.
    if len(finishes)==reports['metrics']['placements_n']:
        assert Counter(finishes)==Counter(reports['placements']);result['full_placement_distribution_checks']+=1
    if sum(bins.values())==reports['metrics']['probable']:
        assert [bins[i] for i in range(6)]==reports['bins'];result['full_bin_distribution_checks']+=1
    result['omitted_from_complete_placement_distribution']=reports['metrics']['placements_n']-len(finishes)
    result['omitted_from_complete_entry_bin_distribution']=reports['metrics']['probable']-sum(bins.values())
    return result

"""Read private original ZIP + matching imported DB. Outputs only aggregate counts, never IDs.
Run: python -m audit2.gaps.archive_gate ARCHIVE DATABASE [--extended].
Session oracle uses source tournament starts, hand IDs/timestamps and payouts only;
requires matched/exported summaries for all tournaments, not general stage inference.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
from decimal import Decimal
from io import BytesIO
import json
from pathlib import Path
import re
import sqlite3
import zipfile

from audit.poker.oracle import evaluate
from explorer import explore
from line_filters import register
from stack_analytics import register as stack_register


def texts(z):
    with zipfile.ZipFile(z) as archive:
        for p in archive.namelist():
            if p.lower().endswith('.txt'):
                yield archive.read(p).decode('utf-8-sig')
            elif p.lower().endswith('.zip'):
                yield from texts(BytesIO(archive.read(p)))


def parse(z):
    hands={}; summaries={}
    for t in texts(z):
        if t.lstrip().startswith('Tournament #'):
            ident=re.search(r'Tournament #(\d+)',t)[1]
            start=re.search(r'Tournament started (\d{4}/\d\d/\d\d \d\d:\d\d:\d\d)',t)[1]
            cost=sum(Decimal(a.replace(',','.')) for a in re.findall(r'\$([\d.,]+)',re.search(r'Buy-in: ([^\r\n]+)',t)[1]))
            payout=Decimal(re.search(r'You received a total of \$([\d.,]+)\.',t)[1].replace(',','.'))
            place=int(re.search(r'You finished the tournament in (\d+)',t)[1]);v=(start,int(cost*100),int(payout*100),place)
            if ident in summaries:assert summaries[ident]==v
            summaries[ident]=v
        else:
            for block in re.split(r'(?=^Poker Hand #)',t,flags=re.M):
                if not block.strip():continue
                head,*_=block.splitlines();ident,tid=re.search(r'Poker Hand #(\w+): Tournament #(\d+)',head).groups()
                if ident in hands:assert hands[ident][2].strip()==block.strip()
                hands[ident]=tid,head[-19:],block
    return hands,summaries


def handlist(c,q):
    ids=[]
    while True:
        d=explore(c,{**q,'page':True,'offset':len(ids)})
        ids.extend(a['id'] for a in d['rows'])
        if len(ids)>=d['count']:break
        assert d['rows']
    assert len(set(ids))==d['count']==len(ids)
    return set(ids)


def run(c,hands,summaries,extended):
    # Stored stage explicitly used only as stratification; NOT validating inference of ambiguous headers.
    stages=dict(c.execute('SELECT id,stage FROM hands'));assert set(stages)==set(hands)
    by_t=defaultdict(list)
    for ident,(tid,stamp,_) in hands.items():by_t[tid].append((stamp,ident))
    assert set(by_t)<=set(summaries)
    seq=sorted((s[0],i) for i,s in summaries.items());fmt='%Y/%m/%d %H:%M:%S'
    result=Counter(hands=len(hands),summaries=len(summaries));cents=lambda a,b:abs(a-b)<1e-8
    for gap in (1,17,30,31,1440):
        groups=[];prev=None
        for stamp,i in seq:
            now=datetime.strptime(stamp,fmt)
            if prev is None or (now-prev).total_seconds()>60*gap:groups.append([])
            groups[-1].append(i);prev=now
        listed=explore(c,dict(sessions=True,session_gap=gap));assert not listed['unassigned'];assert [v[0] for v in groups]==[r['id'] for r in reversed(listed['sessions'])];result['session_windows']+=len(groups)
        for group,s in zip(groups,reversed(listed['sessions'])):
            allids={ident for i in group for _,ident in by_t[i]};latest=max((v[0] for i in group for v in by_t[i]),default=None)
            assert (s['start'],s['end'],s['hands'],s['tournaments'])==(summaries[group[0]][0],latest,len(allids),len(group))
            complete=all(by_t[i] for i in group)
            assert s['timing_complete']==complete
            secs=int((datetime.strptime(latest,fmt)-datetime.strptime(s['start'],fmt)).total_seconds()) if complete else None
            assert s['duration']==secs
            profit=sum(summaries[i][2]-summaries[i][1] for i in group)
            assert s['profit']==profit and s['financial_count']==len(group)
            if gap==30 and extended:
                q={'session_id':group[0],'session_gap':gap};detail=explore(c,{**q,'session_detail':True});m=detail['outcomes'];places=[summaries[i][3] for i in group]
                assert m['placements_n']==len(places) and cents(m['mean_place'],sum(places)/len(places))
                assert cents(m['top3_rate'],100*sum(n<=3 for n in places)/len(places)) and cents(m['wins_rate'],100*places.count(1)/len(places))
                assert detail['profit_hour'] is None if not secs else cents(detail['profit_hour'],profit*3600/secs)
                for st in ('rush','final'):
                    assert handlist(c,{**q,'stage':st})=={i for i in allids if stages[i]==st};result['session_stage_exact_lists']+=1
    from audit2.gaps.transitions import run as check_transitions
    result.update(check_transitions(c,hands,summaries))
    if not extended:return result
    by_stat=defaultdict(Counter);edges=(7.5,10,19,23.75,41);spec={'basis':'hero','edges':list(edges)};bins=defaultdict(set);pairs=defaultdict(Counter);eligible=defaultdict(Counter);direct=set()
    for ident,(_,_,raw) in hands.items():
        st=stages[ident];head=raw.splitlines()[0];amt=int(re.search(r'Seat \d+: Hero \(([\d,]+) in chips\)',raw)[1].replace(',',''));bb=int(re.search(r'/([\d,]+)\(',head)[1].replace(',',''));k=sum(amt>=edge*bb for edge in edges);bins[st,k].add(ident)
        acts=raw.split('*** HOLE CARDS ***')[1].split('***')[0];before=[];is_direct=False
        for name,action in re.findall(r'^([^:\n]+): (folds|calls|raises|checks)',acts,re.M):
            if name=='Hero':
                is_direct=before==['raises'] and bool(re.search(r'^Hero: posts (small|big) blind',raw,re.M));break
            if action not in ('folds','checks'):before.append(action)
        if is_direct:direct.add(ident)
        vals=evaluate(raw)  # Previous audit's raw oracle as a second independent source, never the DB ledger.
        for stat,(h,o) in vals.items():
            for group in (('band',k),('all',0),*([('blind',0)] if is_direct else [])):
                pairs[st,group][stat]+=h;eligible[st,group][stat]+=o
    templates=json.loads((Path(__file__).resolve().parents[2]/'src/popupTemplates.json').read_text())['stages']
    for st in ('rush','final'):
        q={'stage':st};rows=explore(c,{**q,'stack_report':{'spec':spec,'mode':'stacks'}})['rows']
        for row in rows:
            k=row['band'];assert row['n']==len(bins[st,k]);assert row['share']==100*len(bins[st,k])/sum(len(v) for (a,b),v in bins.items() if a==st)
            assert handlist(c,{**q,'stack_filter':{'spec':spec,'cells':[{'band':k}]}})==bins[st,k];result['stack_exact_lists']+=1
            for stat,o in eligible[st,('band',k)].items():
                assert row['counts'][stat]==[pairs[st,('band',k)][stat],o];result['stack_weighted_pairs']+=1;by_stat[stat][st+'_nonempty_bands']+=1
        for templ in templates[st]:
            key=templ['id'];control=templ['baseScope'];assert not control or key=='blind';group=('blind' if key=='blind' else 'all',0)
            fields=sorted({x for b in templ['blocks'] for x in b.get('stats',[])})
            if not fields:continue
            metric=explore(c,{**q,'popup_scope':control,'popup_stats':fields,'popup_group':'total'})['rows']['total'];assert metric['hands']==sum(a==st and (key!='blind' or i in direct) for i,a in stages.items())
            for stat in fields:
                assert metric['stats'].get(stat,[0,0])==[pairs[st,group][stat],eligible[st,group][stat]],(st,key,stat);result['popup_pairs']+=1;by_stat[stat][st+'_template_totals']+=1
            result['popup_rate_families']+=1
    from audit2.gaps.stack_paths import run as check_stack_paths
    result.update(check_stack_paths(c,hands,stages));result['stat_cells']=by_stat
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');p.add_argument('db');p.add_argument('--extended',action='store_true');a=p.parse_args();hands,s= parse(a.archive)
    with closing(sqlite3.connect(Path(a.db).resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.row_factory=sqlite3.Row;register(c);stack_register(c);print(json.dumps(run(c,hands,s,a.extended),indent=2))

if __name__=='__main__':main()

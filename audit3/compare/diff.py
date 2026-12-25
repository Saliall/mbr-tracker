"""Pure artifact comparisons. Never imports product or computes a poker oracle."""
import argparse
import collections
import json
import math
import sqlite3
import tempfile
from fractions import Fraction
from pathlib import Path
from auditio import digest,gzwrite,readcsv,readj,writej


class Ledger:
    def __init__(self, handle):
        self.out=handle; self.counts=collections.Counter();self.checked=collections.Counter()
    def emit(self,family,key,expected,actual,ok):
        self.checked[family]+=1
        if not ok:
            self.counts[family]+=1
            self.out.write(json.dumps(dict(family=family,key=key,expected=expected,actual=actual),separators=(',',':'),ensure_ascii=False)+'\n')
    def eq(self,family,key,e,a): self.emit(family,key,e,a,e==a)
    def num(self,family,key,e,a,absolute=1e-8,relative=1e-12):
        ok=(a is None) if e is None else a is not None and math.isfinite(float(a)) and math.isclose(float(Fraction(str(e))),float(a),rel_tol=relative,abs_tol=absolute)
        self.emit(family,key,e,a,ok)


def stat_diff(expected,actual,ledger,workdir):
    conn=sqlite3.connect(Path(workdir)/'pair.db');conn.executescript('pragma journal_mode=off;pragma synchronous=off;pragma temp_store=MEMORY;')
    try:
        for table,path in [('e',expected),('a',actual)]:
            conn.execute('CREATE TABLE '+table+'(h text,p text,m text,hit integer,opp integer, primary key(h,p,m)) WITHOUT ROWID')
            def rows():
                for r in readcsv(path):
                    if table=='e' and r['metric'].startswith('alt:'):continue  # alternative models have no identically defined product key
                    hit,opp=int(r['hits']),int(r['opportunities'])
                    if not (0<=hit<=opp):raise ValueError(f'Impossible {table} pair: {r}')
                    if hit or opp:yield r['hand_id'],r['player'],r['metric'],hit,opp
            conn.executemany('insert into '+table+' values(?,?,?,?,?)',rows());conn.commit()
        for h,p,m,eh,eo,ah,ao in conn.execute('''select coalesce(e.h,a.h),coalesce(e.p,a.p),coalesce(e.m,a.m),coalesce(e.hit,0),coalesce(e.opp,0),coalesce(a.hit,0),coalesce(a.opp,0) from e full outer join a using(h,p,m)'''):
            ledger.eq('stat:'+m,[h,p],[eh,eo],[ah,ao])
        def agg(table):return { (p,m):[h,o] for p,m,h,o in conn.execute('select p,m,sum(hit),sum(opp) from '+table+' group by p,m')}
        e,a=agg('e'),agg('a')
        for k in sorted(e.keys()|a.keys()):ledger.eq('stat-aggregate',k,e.get(k,[0,0]),a.get(k,[0,0]))
    finally:conn.close()


def exact_ids(ledger,label,e,a,ordered=True):
    # Detect substitutions at equal cardinality and duplicates as distinct failures.
    se,sa=set(e),set(a);ledger.eq('id-count',label,len(e),len(a));ledger.eq('id-duplicates',label,len(e)-len(se),len(a)-len(sa))
    ledger.emit('id-membership',label,sorted(se-sa),sorted(sa-se),sa==se)
    if ordered:ledger.eq('id-order',label,e,a)


def math_diff(expected,actual,players,ledger):
    actual_rows=list(readj(actual));ah={r['id']:r for r in actual_rows};ps=collections.defaultdict(dict)
    for r in readj(players):
        h,n=r['hand_id'],r['name'];ledger.eq('player:duplicate',[h,n],False,n in ps[h]);ps[h][n]=r
    expected_rows=list(readj(expected));exact_ids(ledger,'math-hands',[r['id'] for r in expected_rows],[r['id'] for r in actual_rows],False)
    for e in expected_rows:
        h=e['id'];a=ah.get(h)
        if a is None:continue
        pp=ps[h];p=pp.get('Hero',{});actions=json.loads(a['actions']); refund=sum(x[3] for x in actions if x[1]=='Hero' and x[2]=='return')
        for name,val in [('tournament',a['tournament']),('bb',a['bb']),('net',a['net']),('pot',sum(x['paid'] for x in pp.values())),('paid',p.get('paid')),('collected',p.get('won')),('refund',refund)]:
            if name in e:ledger.eq('math:'+name,h,str(e[name]) if name=='tournament' else e[name],val)
        ledger.num('math:net_bb',h,e['net_bb'],a['net']/a['bb'])
        known=a['ev_status'] in ('actual','river','adjusted');ledger.eq('math:ev-known',h,e['ev_net'] is not None,known)
        ledger.num('math:ev_net',h,e['ev_net'],a['ev'] if known else None)
        if 'ev_bb' in e:ledger.num('math:ev_bb',h,e['ev_bb'],a['ev']/a['bb'] if known and a['ev'] is not None else None)
        ledger.eq('math:stage',h,e['stage'].lower(),a['stage'])
        ledger.eq('math:time',h,e['dt'].replace('-','/'),a['played'])
        if 'players' in e and isinstance(e['players'],dict):
            exact_ids(ledger,'roster:'+h,list(e['players']),list(pp),False)
            for who,pr in e['players'].items():
                if who not in pp:continue
                if not isinstance(pr,list) or len(pr)!=5:raise ValueError(('unknown independent participant schema',h,who))
                ar=pp[who];ret=sum(x[3] for x in actions if x[1]==who and x[2]=='return')
                for name,ev,av in zip(('stack','gross-paid','refund','paid','collected'),pr,[ar['stack'],ar['paid']+ret,ret,ar['paid'],ar['won']],strict=True):ledger.eq('player:'+name,[h,who],ev,av)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--actual',type=Path,required=True);p.add_argument('--stats',type=Path);p.add_argument('--math',type=Path);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    with gzwrite(args.out/'differences.jsonl.gz') as f, tempfile.TemporaryDirectory(dir=args.out) as temp:
        ledger=Ledger(f)
        if args.stats:stat_diff(args.stats,args.actual/'stat_rows.csv.gz',ledger,temp)
        if args.math:math_diff(args.math,args.actual/'hands.jsonl.gz',args.actual/'players.jsonl.gz',ledger)
    result=dict(checked=dict(ledger.checked),mismatches=dict(ledger.counts),total=sum(ledger.counts.values()),all_differences_sha256=digest(args.out/'differences.jsonl.gz'))
    writej(args.out/'summary.json',result);print(f"{sum(ledger.checked.values())} checks, {result['total']} differences")
    return int(bool(result['total']))

if __name__=='__main__':raise SystemExit(main())

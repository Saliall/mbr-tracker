"""Third decoder, independent SQLite selections (no product tables or SQL)."""
import argparse,gzip,json,re,sqlite3
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
from validate import parse,blobs
from rules import RANK
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--hands',required=True);a.add_argument('--sets',required=True,type=Path);a.add_argument('--out',required=True,type=Path);args=a.parse_args()
 db=sqlite3.connect(':memory:');fields='id played seats stage showdown table_showdown allin hero_allin multiple_recipients pot_type outcome bb net net_bb effective_bb tournament holding day hero_cards'
 db.execute('create table raw('+','.join(fields.split())+')');acc=Counter()
 for f,b in blobs([args.hands]):
    for c in re.split(r'(?m)(?=^Poker Hand #)',b):
        if not c.strip():continue
        r=parse(c);a=r['actions'];i=r['initial'];n=r['nets']['Hero'];q=sum(s==1 and k=='raise' for s,p,k,v in a);active=set(i)-set(r['folded']);hole=sorted(r['holes']['Hero'],key=lambda t:RANK.index(t[0]),reverse=True);hold=hole[0][0]+hole[1][0]+('' if hole[0][0]==hole[1][0] else 's' if hole[0][1]==hole[1][1] else 'o')
        row=[r['hid'],r['dt'].isoformat(' '),len(i),{9:'Final',5:'Rush'}[r['cap']],len(active)>1 and 'Hero' in active,len(active)>1,bool(r['allin_decisions']),any(p=='Hero' for s,p in r['allin_decisions']),sum(v>0 for v in r['winners'].values())>1,('unraised','single','threebet','fourbet')[min(3,q)],'won' if n>0 else 'lost' if n<0 else 'flat',r['bb'],n,n/r['bb'],min(i['Hero'],max(v for p,v in i.items() if p!='Hero'))/r['bb'],r['tid'],hold,r['dt'].date().isoformat(),' '.join(hole)]
        db.execute('insert into raw values('+','.join('?'*len(row))+')',row)
 db.commit()
 def pred(x):
    if isinstance(x,dict):
        op,children=next(iter(x.items()))
        if op=='not':s,v=pred(children);return '(NOT '+s+')',v
        p=[pred(c) for c in children];return '('+f' {op.upper()} '.join(s for s,v in p)+')' if p else '1',sum((v for s,v in p),[])
    f,o,v=x
    if f not in fields.split():raise KeyError(f)
    if o=='has' and f=='hero_cards':return 'instr(hero_cards,?)>0',[v]
    if o=='contains' and f=='id':return 'instr(id,?)>0',[v]
    if o not in ('eq','gt','ge','lt','le'):raise KeyError(o)
    if f in ('net_bb','effective_bb'):v=float(F(v))
    return f+{'eq':'=','gt':'>','ge':'>=','lt':'<','le':'<='}[o]+'?',[v]
 errors=[];coverage=Counter()
 for text in gzip.open(args.sets,'rt'):
    x=json.loads(text);key=x['key'];order,seq=x['order'].split(':')
    if order not in fields.split():continue
    try:s,v=pred(x['where'])
    except KeyError:continue
    sort=f'{order} {seq}, id {seq}' if order=='played' else f'{order} {seq}, played ASC, id ASC'
    got=[x[0] for x in db.execute('select id from raw where '+s+' order by '+sort,v)]
    coverage[key.split(':')[0]]+=1
    if got!=x['ids']:errors.append({'key':key,'expected_n':len(x['ids']),'our_n':len(got),'symmetric_difference':len(set(got)^set(x['ids'])),'extra_ids':sorted(set(got)-set(x['ids']))[:10],'missing_ids':sorted(set(x['ids'])-set(got))[:10]})
 report=dict(total=sum(coverage.values()),coverage=coverage,error_count=len(errors),errors=errors[:30]);args.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(report)
if __name__=='__main__':main()

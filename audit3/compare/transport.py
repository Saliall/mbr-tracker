"""Secondary data-to-display checks; NOT a replacement for the frozen numerical oracles.
Native hand EV (including rated numeric fallback under the product contract) may be used
only in this transport audit. Primary EV remains independently reported by diff/surface_diff.
"""
import argparse,collections,contextlib,json,re
from fractions import Fraction
from pathlib import Path
from auditio import digest,gzwrite,readcsv,readj,writej
from diff import Ledger
def main():
 a=argparse.ArgumentParser(description=__doc__)
 for name in ('actual','qt','sets','math','out'):a.add_argument('--'+name,required=True,type=Path)
 x=a.parse_args();x.out.mkdir(parents=True,exist_ok=False)
 E={v['id']:v for v in readj(x.sets/'hands.jsonl.gz')}; H={v['id']:v for v in readj(x.actual/'hands.jsonl.gz')}; 
 U={v['surface']:v['payload'] for v in readj(x.actual/'ui_bridge.jsonl.gz')};Q=json.loads(x.qt.read_text());Ag=json.loads((x.math/'aggregates.json').read_text())
 pair=collections.defaultdict(lambda:[0,0,0]);pos=collections.defaultdict(lambda:[0,0]);flat=collections.defaultdict(lambda:[0,0])
 hero_pos={r['hand_id']:r['position'] for r in readj(x.actual/'players.jsonl.gz') if r['name']=='Hero'}
 physical=lambda h:(H[h]['stage'],E[h]['holding'])
 for h in H:
  stage,cls=physical(h);cell=pair[stage,'@sample',cls];cell[0]+=1;cell[1]+=1;cell[2]+=1
 for r in readcsv(x.actual/'stat_rows.csv.gz'):
  if r['player']!='Hero':continue
  h=r['hand_id'];stage,cls=physical(h);k=r['metric'];hit,opp=int(r['hits']),int(r['opportunities'])
  cell=pair[stage,k,cls];cell[0]+=hit;cell[1]+=opp;cell[2]+=1
  for c in (flat[stage,k],pos[stage,hero_pos[h],k]):c[0]+=hit;c[1]+=opp
 with gzwrite(x.out/'differences.jsonl.gz') as f:
  l=Ledger(f);l.eq('qt:rendered','surface',True,Q.get('rendered'));english=Q['metrics'][0].startswith('Hands\n')
  for stage in ('rush','final'):
   native=U[stage]; rows=sorted((r for r in H.values() if r['stage']==stage),key=lambda r:(r['played'],r['id']));holdings={k[2] for k in pair if k[0]==stage};sources=U[stage+'-matrix']
   for key,m in sources.items():
    for holding in sorted(holdings|set(m['classes'])):
     cell=m['classes'].get(holding,{});l.eq('native-to-bridge:matrix',[stage,key,holding],pair[stage,key,holding],[cell.get(s,0) for s in ('hits','opportunities','hands')])
    if key=='@sample':continue
    for where,d in [('overview',native),('profile',U[stage+'-profile'])]:l.eq('native-to-bridge:'+where,[stage,key],flat[stage,key],d['stats'].get(key,[0,0]))
    for p in native['positions']:l.eq('native-to-bridge:position',[stage,p['position'],key],pos[stage,p['position'],key],p['counts'].get(key,[0,0]))
   curves={units:{int(i):(n,v) for i,n,v in U[label]['graph']} for units,label in [('chips',stage),('bb',stage+'-bbgraph')]}
   cols={name:dict(zip([int(i) for i,_,_ in native['graph']],native['breakdown'][name],strict=True)) for name in ('showdown','non_showdown','unknown')}
   n=ev=bb=evbb=nsd=sd=nsdbb=0.
   for i,r in enumerate(rows,1):
    h=r['id'];net=r['net'];b=r['bb'];n+=net;bb+=net/b;ev+=r['ev'];evbb+=r['ev']/b
    if E[h]['showdown']:sd+=net
    else:nsd+=net;nsdbb+=net/b
    for units,values in [('chips',(n,ev)),('bb',(bb,evbb))]:
     if i not in curves[units]:continue
     for j,name in enumerate(('net','ev-including-fallback')):l.num('native-to-bridge:graph:'+name,[stage,units,i],values[j],curves[units][i][j],absolute=1e-7)
    if i in cols['showdown']:
     for label,v in [('showdown',sd),('non_showdown',nsd),('unknown',0)]:l.eq('raw-category-to-bridge:graph',[stage,label,i],v,cols[label][i])
   if stage!='rush':continue
   n=len(rows);fmt=lambda label:next((c.split('\n')[1] for c in Q['metrics'] if c.split('\n')[0]==label),None)
   for label,field,expected,prec in [(('Hands' if english else 'Раздачи'),'hands',n,0),(('Net won' if english else 'Чистый выигрыш'),'net-bb',bb,1),('All-in EV','ev-bb-including-fallback',evbb,1),(('Winrate' if english else 'Винрейт'),'bb100',100*bb/n,2),(('EV winrate' if english else 'EV-винрейт'),'evbb100-including-fallback',100*evbb/n,2),(('Non-showdown rate' if english else 'Без шоудауна'),'nsd-bb100',100*nsdbb/n,2),('ROI','roi-independent',Ag['money']['all']['roi_pct_full'],2)]:
    s=fmt(label);val=None if not s else float(re.sub(r'[^0-9+.,-]','',s).replace(',','.'));l.num('qt-overview:'+field,label,expected,val,absolute=(0 if not prec else .5*10**(-prec)+1e-9))
 writej(x.out/'summary.json',dict(checked=l.checked,mismatches=l.counts,total=sum(l.counts.values()),difference_digest=digest(x.out/'differences.jsonl.gz')))
 print(sum(l.checked.values()),'transport/display checks,',sum(l.counts.values()),'differences');return int(bool(l.counts))
if __name__=='__main__':raise SystemExit(main())

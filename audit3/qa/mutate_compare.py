"""Inject faults in copies of actual capture records; distinguish new controlled failures
from preexisting baseline discrepancies. No product DB is changed or created.
"""
import argparse, csv, gzip, io, json, os, sys, tempfile
from pathlib import Path
from copy import deepcopy
from fractions import Fraction
from collections import Counter,defaultdict

def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--compare',type=Path,required=True);a.add_argument('--actual',type=Path,required=True)
 a.add_argument('--math',type=Path,required=True);a.add_argument('--stats',type=Path,required=True);a.add_argument('--out',type=Path,required=True);arg=a.parse_args()
 sys.path.insert(0,str(arg.compare.resolve()));from diff import Ledger,math_diff,stat_diff,exact_ids
 from auditio import readj,readcsv,jsonl
 assert (arg.actual/'capture.json').exists()
 def csvfile(path,rows):
    with gzip.open(path,'wt') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 kills={};control=[];survivors=[]
 def measure(k,expect,fun):
    s=io.StringIO();ledger=Ledger(s);fun(ledger)
    keys=sorted(ledger.counts)
    if expect: (kills if expect in keys else dict()).update({k:keys})
    if not expect and keys:control.append([k,keys])
    if expect and expect not in keys:survivors.append([k,expect,keys])
 m={r['id']:r for r in readj(arg.math/'hands.jsonl.gz')}
 # Hand and players must already exactly reconcile, avoiding false kills in a non-green audit.
 native=readj(arg.actual/'hands.jsonl.gz');pres=defaultdict(list)
 for row in readj(arg.actual/'players.jsonl.gz'):pres[row['hand_id']].append(row)
 with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp);src=t/'e.gz';act=t/'a.gz';pts=t/'p.gz'
    def runmath(orig,p0,exp):
        for f in (src,act,pts):
            if f.exists():f.unlink()
        jsonl(src,exp);jsonl(act,orig);jsonl(pts,p0)
        return lambda l: math_diff(src,act,pts,l)
    eligible=[]
    for r in native:
        h=r['id'];p=pres[h];e=m[h]
        if r['ev'] is None:continue
        f=runmath([r],p,[e]);l=Ledger(io.StringIO());f(l)
        if not l.counts:eligible.append((r,p,e))
        if len(eligible)>=4:break
    assert len(eligible)>=4,'fewer than four agreeing control rows'
    r,p,e=eligible[0];rid=r['id'];measure('native math baseline',None,runmath([r],p,[e]))
    for k,family,field,val in [('chip +1','math:net','net',r['net']+1),('EV +0.01','math:ev_net','ev',r['ev']+.01),('known EV → null','math:ev-known','ev_status','unknown')]:
        mod=dict(r);mod[field]=val;measure(k,family,runmath([mod],p,[e]))
    mod=dict(r);mod['ev']=r['ev']+1e-10;measure('sub-tolerance EV control',None,runmath([mod],p,[e]))
    r2,p2,e2=eligible[1];measure('lost native hand','id-count',runmath([r],p+p2,[e,e2]))
    measure('duplicate native hand','id-duplicates',runmath([r,r],p,[e]))
    measure('duplicate participant','player:duplicate',runmath([r],p+[p[0]],[e]))
    mod=[*map(dict,p)];mod[0]['stack']+=1;measure('participant opening stack +1','player:stack',runmath([r],mod,[e]))
    # Real ID slices and ledgers. Replacement preserves count; reversal even preserves set.
    h=[q[0]['id'] for q in eligible]
    measure('equal cardinality ID substitution','id-membership',lambda l:exact_ids(l,'w',h[:3],[h[0],h[1],h[3]]))
    measure('same set swapped order','id-order',lambda l:exact_ids(l,'w',h[:3],[h[1],h[0],h[2]]))
    measure('duplicate at equal length','id-duplicates',lambda l:exact_ids(l,'w',h[:3],[h[0],h[0],h[2]]))
    # Take real agreeing VPIP hit and miss for one participant, mutate two records in opposite
    # directions so the actual per-player aggregate remains EXACT and only hand IDs expose defect.
    st={(v['hand_id'],v['player']):v for v in readcsv(arg.stats/'hand_player.csv.gz') if v['metric']=='VPIP' and v['player']=='Hero'}
    pair={}
    for v in readcsv(arg.actual/'stat_rows.csv.gz'):
        row=st.get((v['hand_id'],v['player']))
        if v['metric']=='VPIP' and row and v['hits']==row['hits'] and v['opportunities']==row['opportunities']=='1':pair.setdefault(v['hits'],v)
        if len(pair)==2:break
    assert len(pair)==2
    aa=list(pair.values());ee=[st[x['hand_id'],x['player']] for x in aa]
    def runs(rows):
        csvfile(t/'se.gz',ee);csvfile(t/'sa.gz',rows)
        def run(l):
            with tempfile.TemporaryDirectory() as d:stat_diff(t/'se.gz',t/'sa.gz',l,d)
        return run
    measure('native VPIP baseline',None,runs(aa))
    bb=deepcopy(aa);bb[0]['hits'],bb[1]['hits']=bb[1]['hits'],bb[0]['hits'];measure('cross-ID VPIP hit swap','stat:VPIP',runs(bb))
    assert 'stat-aggregate' not in kills.get('cross-ID VPIP hit swap',[])
    bb=deepcopy(aa);bb[0]['opportunities']='2';measure('denominator only','stat:VPIP',runs(bb))
 result=dict(native_capture=json.loads((arg.actual/'capture.json').read_text()).get('gate_sha256'),native_control_hands=h,
        kills=kills,killed=len(kills),survivors=survivors,agreeing_controls_failed=control)
 arg.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(result);return int(bool(control or survivors))
if __name__=='__main__':raise SystemExit(main())

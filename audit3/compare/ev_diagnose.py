"""Examine but never replace the frozen primary EV comparison with competing models."""
import argparse
from collections import Counter
from fractions import Fraction
import json
from math import isclose
from pathlib import Path
from auditio import readj,jsonl,writej


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--actual',type=Path,required=True);p.add_argument('--math',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    actual={r['id']:r for r in readj(a.actual/'hands.jsonl.gz')};dist=Counter();status=Counter();maxdiff=0.;boundary=Counter()
    def rows():
        nonlocal maxdiff
        for row in readj(a.math/'hands.jsonl.gz'):
            h=row['id'];r=actual.get(h)
            if not r:continue
            v=r['ev'] if r['ev_status'] in ('actual','river','adjusted') else None
            def equal(e):return (v is None and e is None) or (v is not None and e is not None and isclose(v,float(Fraction(str(e))),abs_tol=1e-8,rel_tol=1e-12))
            denom=','.join(sorted({str(x['outcomes']) for x in row['layers'] if x.get('outcomes')})) or 'none';status[(row['ev_status'],r['ev_status'])]+=1
            models={'primary':row['ev_net'],'strict':row['strict_ev_net'],**row['alternative_ev_net']};matches=[k for k,e in models.items() if equal(e)];dist[tuple(matches)]+=1
            if 'primary' not in matches:
                delta=None if None in (v,row['ev_net']) else abs(v-float(Fraction(row['ev_net'])));maxdiff=max(maxdiff,delta or 0.)
                k=(row['ev_status'],r['ev_status'],tuple(matches),int(len(row['layers'])>1),denom);boundary[k]+=1
                yield dict(id=h,tracker_value=r['ev'],tracker_status=r['ev_status'],expected=models,expected_status=row['ev_status'],matches=matches,absolute_difference=delta,layer_count=len(row['layers']),runouts=denom)
    jsonl(a.out/'primary_disagreements.jsonl.gz',rows());writej(a.out/'summary.json',dict(max_numeric_difference=maxdiff,model_overlap=[[*k,v] for k,v in sorted(dist.items())],statuses=[[*k,v] for k,v in sorted(status.items())],groups=[[*k,v] for k,v in boundary.most_common()]));print(sum(dist.values()),'hands;',sum(boundary.values()),'primary EV differences')

if __name__=='__main__':main()

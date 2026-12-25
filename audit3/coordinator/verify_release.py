"""Assert independent discrete facts and rendered exact history order for full Stage III cohort."""
import argparse, gzip, json, zipfile
from collections import defaultdict
from pathlib import Path

def read(p):
    with gzip.open(p,'rt',encoding='utf-8') as f:
        return [json.loads(l) for l in f]

def check(root,actual,qt,pins,archive):
    math=root/'audit3/math/frozen'
    expected={h['id']:h for h in read(math/'hands.jsonl.gz')}
    got={h['id']:h for h in read(actual/'hands.jsonl.gz')}
    assert len(expected)==len(got)==10000 and expected.keys()==got.keys()
    imported=json.loads((actual/'import.json').read_text(encoding='utf-8'))[2]
    assert (imported['found'],imported['imported'],imported['rush'],imported['final'],imported['tournament_summaries'])==(10000,10000,6378,3622,612)
    assert not any(imported[k] for k in ('duplicates','hand_errors','source_errors','stopped','unknown'))
    receipt=json.loads((actual/'capture.json').read_text(encoding='utf-8')); assert receipt['integrity']=='ok' and receipt['foreign_key_errors']==0
    for hid,e in expected.items():
        a=got[hid]
        assert (a['bb'],a['net'],a['stage'],a['tournament'],a['played'])==(e['bb'],e['net'],e['stage'].lower(),e['tournament'],e['dt']),hid
        assert sum(x[3] for x in e['players'].values())==e['pot'],hid
    players={(r['hand_id'],r['name']):r for r in read(actual/'players.jsonl.gz')}
    assert len(players)==47311
    assert set(players)=={(h,n) for h,e in expected.items() for n in e['players']}
    for (h,n),a in players.items():
        stack,gross,ret,paid,won=expected[h]['players'][n]
        assert (a['stack'],a['paid'],a['won'])==(stack,paid,won),(h,n)
    finance={r['tournament']:r for r in read(math/'finance.jsonl.gz')}
    money={r['tournament']:r for r in read(actual/'tournaments.jsonl.gz')}
    assert finance.keys()==money.keys() and len(finance)==612
    for k,e in finance.items():
        assert (money[k]['cost'],money[k]['payout'],money[k]['conflict'])==(e['cost_cents'],e['payout_cents'],0),k
    ui=json.loads(qt.read_text(encoding='utf-8'));assert ui['rendered']
    for stage in ('Rush','Final'):
        ids=sorted((n for n,e in expected.items() if e['stage']==stage),key=lambda h:(-int(''.join(c for c in expected[h]['dt'] if c.isdigit())),h))
        assert ui[stage]['ids']==ids and ids[0] in ui[stage]['replay'],stage
    # User-downloadable import files only; original witness archive excluded.
    inputs=json.loads(pins.read_text(encoding='utf-8'))['native_inputs'];assert len(inputs)==613
    corpus=root/'audit3/generator/corpus'
    archive.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in inputs:
            src=root/p; entry=zipfile.ZipInfo(src.relative_to(corpus).as_posix(),(1980,1,1,0,0,0)); entry.compress_type=zipfile.ZIP_DEFLATED; z.writestr(entry,src.read_bytes(),compresslevel=9)
    with zipfile.ZipFile(archive) as z: assert len(z.namelist())==613 and z.testzip() is None
    summary={'hands':len(expected),'players':len(players),'tournaments':len(finance),'rush':len(ui['Rush']['ids']),'final':len(ui['Final']['ids']),'net_chips':sum(x['net'] for x in expected.values()),'net_cents':sum(x['net_cents'] for x in finance.values()),'exact_rendered_order':True,'scope':'independent discrete facts; EV/stat alternate models and broader selection comparisons remain separate receipts'}
    print(json.dumps(summary,ensure_ascii=False));return summary

if __name__=='__main__':
    p=argparse.ArgumentParser();
    for k in ('root','actual','qt','pins','archive','report'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();a.report.write_text(json.dumps(check(a.root,a.actual,a.qt,a.pins,a.archive),ensure_ascii=False,indent=2),encoding='utf-8')

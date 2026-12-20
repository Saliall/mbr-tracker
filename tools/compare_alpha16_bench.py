"""Verify identical old query outputs on the same physical imported archive."""
import json,sys
from pathlib import Path

def compare(a,b):
    assert a['hands']==b['hands'] and a['stages']==b['stages'] and a['db_bytes']==b['db_bytes']
    for key,v in a['queries'].items():assert v['sha256']==b['queries'][key]['sha256'],(a['hands'],key)
    print(f"ALPHA16_PAIR {a['hands']} all {len(a['queries'])} legacy digests match; candidate stack reports measured",flush=True)
if __name__=='__main__':compare(*(json.loads(Path(p).read_text(encoding='utf-8-sig')) for p in sys.argv[1:]))

"""Fail if common analytics, counts or data integrity differ across paired runs."""
import json
from pathlib import Path
import sys


def compare(base, candidate):
    assert [x["hands"] for x in base]==[x["hands"] for x in candidate]
    for a,b in zip(base,candidate):
        assert a["integrity"]==b["integrity"]=="ok"
        assert a["import_increment"]==b["import_increment"]
        assert a["hands"]==b["hands"]
        for label,x in a["queries"].items():
            assert x["sha256"]==b["queries"][label]["sha256"],(a["hands"],label,x["sha256"],b["queries"][label]["sha256"])
        print(f"ALPHA15_PAIR {a['hands']} import {a['cumulative_import_seconds']:.3f} {b['cumulative_import_seconds']:.3f}; common {len(a['queries'])} digests match",flush=True)


if __name__=="__main__":
    compare(*(json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in sys.argv[1:]))

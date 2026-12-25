"""Cross-role independent import-order attack against an already checked out poker candidate.
Usage: from candidate repo: python /absolute/path/to/this/script.py
"""
from contextlib import closing
from itertools import permutations
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0,str(Path.cwd()))
from store import connect,import_paths
from tests.test_real_integrity import short_to_final
from tests.test_ux_import import finished_summary


def run():
    source=[x for x in re.split(r"(?m)(?=^Poker Hand #)",short_to_final().strip()) if x]
    source.append(finished_summary(place=8))
    # Duplicate an explicit Final boundary header at the exact same time. It
    # disagrees about Hero's starting chips, but its relative ID order is not time.
    bogus=source[3].replace("#BR33:","#BR99:").replace("Hero (714","Hero (999")
    with tempfile.TemporaryDirectory() as work:
        paths=[]
        for i,s in enumerate([*source,bogus]):
            path=Path(work)/f"source{i}.txt"
            path.write_text(s,encoding="utf-8")
            paths.append(path)
        checks=0
        for conflict in (False,True):
            # All permutations of short rows, summary, final and conflict block;
            # supplied incrementally in separate transactions, not one ordered ZIP.
            groups=[[p] for p in paths[:5]]
            if conflict:groups[3].append(paths[5])
            for seq in permutations(groups):
                with closing(connect(":memory:")) as c:
                    for files in seq:
                        _,err=import_paths(c,files)
                        assert not err
                    states=list(c.execute("SELECT id,stage FROM hands WHERE table_size IN(3,4) ORDER BY id"))
                    assert [tuple(x) for x in states]==[(key,"unknown" if conflict else "rush") for key in ("BR31","BR32")]
                    checks+=1
        print(f"import schedules checked: {checks}")

if __name__=="__main__":
    run()

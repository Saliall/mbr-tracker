"""Look for conditions invalidating chronological proof, independent of stored stages."""
from collections import Counter, defaultdict
import json
import re
import sys
from pathlib import Path
from scan import raws


def check(path):
    events = defaultdict(list)
    for raw in raws(path):
        head, table, _ = raw.split("\n",2)
        tournament = re.search(r"Tournament #(\d+),",head)[1]
        stamp = head.split(" - ")[-1]
        seats = int(re.search(r"(\d+)-max",table)[1])
        events[tournament].append((stamp,seats))
    count=Counter()
    for rows in events.values():
        count["all_hands"]+=len(rows)
        ordered=sorted(rows)
        times=Counter(t for t,_ in ordered)
        for i,(stamp,cap) in enumerate(ordered):
            if cap not in (2,3,4):
                continue
            count["short_headers"]+=1
            prev=[(t,n) for t,n in ordered if t<stamp and n in (5,9)]
            nxt=[(t,n) for t,n in ordered if t>stamp and n in (5,9)]
            if any(t<=stamp and n==9 for t,n in ordered):
                count["final_not_later"]+=1
            if (times[stamp]>1 or (prev and times[prev[-1][0]]>1)
                    or (nxt and times[nxt[0][0]]>1)):
                count["ambiguous_time_in_or_bordering_run"]+=1
    return dict(count)


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True))

"""Look for conditions invalidating chronological proof, independent of stored stages."""
from collections import Counter, defaultdict
import json
import re
import sys
import sqlite3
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


def levels_and_places(dbpath):
    """Independent ordered pass over persisted fields; separate from ZIP census."""
    counts=Counter()
    former=None
    short=0
    q="""SELECT h.tournament,h.table_size,h.level,
           (SELECT count(*) FROM players p WHERE p.hand_id=h.id),json_extract(f.evidence,'$[3]')
         FROM hands h LEFT JOIN pokercraft_finishes f ON f.tournament=h.tournament
         ORDER BY h.tournament,h.played,h.id"""
    with sqlite3.connect(Path(dbpath).resolve().as_uri()+'?mode=ro',uri=True) as db:
        for tournament,cap,level,nseats,finish in db.execute(q):
            if former and former[0]!=tournament: short=0
            if cap in (2,3,4):short+=1
            if former and former[0]==tournament:
                counts["backwards_any"]+=level<former[2]
                if cap==9 and former[1]!=9:
                    counts["to_final"]+=1
                    counts["short_hands_before_final"]+=short
                    counts["short_hands_final_cap_conflict"]+=short*bool(finish and finish>nseats)
                if cap==9 and short:
                    counts["later_final_cap_conflict_observations"]+=bool(finish and finish>nseats)
            former=tournament,cap,level
    return dict(counts)


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True))
    if len(sys.argv)>2:
        print(json.dumps(levels_and_places(sys.argv[2]),sort_keys=True))

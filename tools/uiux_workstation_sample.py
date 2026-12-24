"""Generate fictional test data for *public screenshots*, never from a player's DB.

All counts are computed by the desktop importer. The archive is a UI fixture,
not a strategy, tournament model, benchmark, or representation of customer results.
"""
import random
import re
import sys
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tests.fixtures import allin
from tests.test_alpha18_final_start import archive as final_entry
from tests.test_financial import summary
from tests.test_decision_state import archive
from tests.test_night_analyzer import river as supported_river

DECK = [r+s for r in "23456789TJQKA" for s in "cdhs"]


def build(path, tournaments=64, seed=6814):
    rng = random.Random(seed)
    hands = []
    summaries = []
    serial = 800001
    for tournament in range(1, tournaments+1):
        start = datetime(2026, 8, 1, 13) + timedelta(days=(tournament-1)//3, minutes=43*((tournament-1)%3))
        tid = 9000+tournament
        def rewrite(raw, minute):
            nonlocal serial
            serial += 1
            header = re.sub(r"#BR\d+:", f"#BR{serial}:", raw,count=1)
            header = re.sub(r"Tournament #\d+,", f"Tournament #{tid},",header,count=1)
            header = re.sub(r'Mystery Battle Royale \$[\d.]+', 'Mystery Battle Royale $1',header,count=1)
            return re.sub(r'2026/01/01 00:00:\d\d',(start+timedelta(minutes=minute)).strftime("%Y/%m/%d %H:%M:%S"),header,count=1)
        for hand in range(13):
            size=5 if hand<9 else 9
            players=[f"P{i+1}" for i in range(size)]
            players[rng.randrange(size)]="Hero"
            bb=rng.choice([20,40,60]) if size==5 else rng.choice([80,100,120])
            sb=bb//2
            choices=players[3:]+players[:2]
            opener=rng.choice(choices)
            pre=choices.index(opener)
            big=players[2]
            hole=rng.sample(DECK,2)
            steps=[f"{n}: folds" for n in choices[:pre]]+[f"{opener}: raises {bb} to {2*bb}"]
            steps.extend(f"{n}: folds" for n in choices[pre+1:])
            if rng.randrange(3):
                steps.extend([f"{big}: folds",f"Uncalled bet ({bb}) returned to {opener}"])
                pot=2*bb+(0 if opener==players[1] else sb)
                win=opener
            else:
                steps+=[f"{big}: raises {3*bb} to {5*bb}",f"{opener}: folds",f"Uncalled bet ({3*bb}) returned to {big}"]
                pot=4*bb+(0 if opener==players[1] else sb)
                win=big
            if hand == 12 and tournament == tournaments:
                # A known Final HU fold/call on the river for replay→decision QA.
                raw=supported_river()
            elif hand in (1,5):
                raw=allin(9)
                if rng.randrange(2):
                    raw=raw.replace("9h","Kh").replace("Hero collected 242 from pot","UTG collected 242 from pot")
            else:
                raw=archive(dict.fromkeys(players,1600),"\n".join(steps),pot,winner=win,size=size,hero="["+" ".join(hole)+"]",sb=sb,bb=bb)
            hands.append(rewrite(raw,hand))
        # Valid observed Rush→Final entry, isolated from the unrelated fixture tables.
        main_tid=tid
        tid=19000+tournament
        raw,_=final_entry(rng.choice([6,8]))
        for line in raw.split('Poker Hand #')[1:]:
            hands.append(rewrite("Poker Hand #"+line,14 if "5-max" in line else 15))
        payout=rng.choice(["$0","$0","$0.40","$0.70","$1.60","$3.00"])
        doc=summary(main_tid,payout=payout,date=start.strftime("%Y/%m/%d %H:%M:%S"))
        summaries.append(doc.replace("10th", "6th"))
        summaries.append(summary(tid,payout="$0",date=(start+timedelta(minutes=14)).strftime("%Y/%m/%d %H:%M:%S")).replace("10th","8th"))
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("public-ui-fixtures.txt","\n".join(hands))
        for i,s in enumerate(summaries):
            z.writestr(f"summary-{i:03}.txt",s)
    return len(hands),len(summaries)


if __name__ == "__main__":
    print(build(Path(sys.argv[1])))

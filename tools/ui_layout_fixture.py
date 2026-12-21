"""Public synthetic QA scenarios; never imports user data."""
from pathlib import Path
import sys

from tests.fixtures import allin, walk
from tests.test_decision_state import FLOP, RUN, archive


def build(path, loss=False):
    stacks = {"Hero": 200, "S": 200, "B": 200, "A": 30, "C": 60, "D": 120}
    play = f"A: raises 10 to 30 and is all-in\nC: raises 30 to 60 and is all-in\nD: raises 60 to 120 and is all-in\nHero: calls 120\nS: folds\nB: folds\n{RUN}"
    side = archive(stacks, play, 360).replace("Hero collected 360 from pot",
                                             "Hero collected 180 from pot\nD collected 180 from pot").replace("#BR9:", "#BR9400:")
    post = archive({"Hero": 200, "V": 200},
                   f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: bets 40\nV: folds\nUncalled bet (40) returned to Hero", 40).replace("#BR9:", "#BR9401:")
    names = ["Hero", "S", "B", "A", "C", "D", "E", "F", "G"]
    nine = archive(dict.fromkeys(names, 200), "\n".join(f"{n}: folds" for n in names[3:] + names[:2]), 30, winner="B").replace("#BR9:", "#BR9402:")
    first = allin(1)
    if loss:
        first = first.replace("9h", "Kh").replace("Hero collected 242", "UTG collected 242")
    Path(path).write_text("\n".join([first, walk(2), side, post, nine]), encoding="utf-8")


def build_flow(path):
    from tests.test_alpha18_final_start import archive as entry_archive
    first,_=entry_archive(6)
    second,_=entry_archive(8)
    second=second.replace("#BR1:", "#BR3:").replace("#BR2:", "#BR4:").replace("Tournament #1,", "Tournament #2,")
    bust=allin(5).replace("Tournament #1,", "Tournament #3,").replace("9h","Kh").replace("Hero collected 242","UTG collected 242")
    Path(path).write_text("\n".join([first,second,bust]),encoding="utf-8")


def build_finance(path):
    import tempfile
    import zipfile
    from tests.test_financial import summary
    with tempfile.TemporaryDirectory() as td:
        hands=Path(td)/"hands.txt"
        build(hands)
        with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.write(hands,"hands.txt")
            z.writestr("a.txt",summary(1001,payout="$2.75"))
            z.writestr("b.txt",summary(1002,payout="$0"))
            z.writestr("c.txt",summary(1003,nominal="5",cost="$2+$0.25+$2.75",payout="$7.50",date="2026/01/02 00:00:00"))

def build_audit24(path):
    import tempfile
    import zipfile
    from tests.test_financial import summary
    with tempfile.TemporaryDirectory() as td:
        hands=Path(td)/"hands.txt"
        build(hands)
        with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.write(hands,"hands.txt")
            z.writestr("cent.txt",summary(1001,payout="$1.01"))


def build_leak_new(path):
    from datetime import datetime,timedelta
    new=(datetime.now()+timedelta(days=1)).strftime("%Y/%m/%d %H:%M:%S")
    newer=(datetime.now()+timedelta(days=2)).strftime("%Y/%m/%d %H:%M:%S")
    a=allin(9501).replace("2026/01/01 00:00:00",new)
    b=(walk(9502).replace("2026/01/01 00:00:00",newer)
       .replace("UTG: folds","UTG: raises 20 to 40")
       .replace("SB: folds\nHero collected 50 from pot",
                "SB: folds\nHero: folds\nUncalled bet (20) returned to UTG\nUTG collected 70 from pot")
       .replace("Total pot 50","Total pot 70"))
    old=allin(9503).replace("2026/01/01 00:00:00","2026/01/02 00:00:00")
    Path(path).write_text("\n".join([a,b,old]),encoding="utf-8")


def build_alpha242(path):
    # Contrast at exactly 0%, 50%, 100%, plus unobserved classes.
    # This is a tiny synthetic fixture, not a population or GTO range.
    rfi_stacks=dict.fromkeys(["BTN","S","B","Hero","CO"],200)
    three_stacks=dict.fromkeys(["Hero","S","B","U","CO"],200)
    opened="Hero: raises 20 to 40\nCO: folds\nBTN: folds\nS: folds\nB: folds\nUncalled bet (20) returned to Hero"
    unopened="Hero: folds\nCO: folds\nBTN: folds\nS: folds"
    re_raised="U: raises 20 to 40\nCO: folds\nHero: raises 40 to 80\nS: folds\nB: folds\nU: folds\nUncalled bet (40) returned to Hero"
    re_folded="U: raises 20 to 40\nCO: folds\nHero: folds\nS: folds\nB: folds\nUncalled bet (20) returned to U"
    rows=[]
    for i,(cards,hit) in enumerate([("[As Ad]",True),("[Ah Kh]",True),("[Ac Kc]",False),("[Ks Kd]",False)],101):
        rows.append(archive(rfi_stacks,opened if hit else unopened,50 if hit else 30,winner="Hero" if hit else "B",size=5,hero=cards).replace("#BR9:",f"#BR{i}:"))
    for i,(cards,hit) in enumerate([("[As Ad]",True),("[As Qd]",True),("[Ah Qc]",False),("[Qs Qd]",False)],105):
        rows.append(archive(three_stacks,re_raised if hit else re_folded,110 if hit else 50,winner="Hero" if hit else "U",size=5,hero=cards).replace("#BR9:",f"#BR{i}:"))
    for raw in [allin(109),allin(110).replace("5-max","9-max"),walk(111).replace("5-max","9-max")]:
        rows.append(raw.replace("Tournament #1,","Tournament #77,").replace("Royale $1 ","Royale $2.50 "))
    rows.append(walk(112).replace("Tournament #1,","Tournament #99,").replace("2026/01/01 00:00:00","2026/01/03 00:00:00"))
    Path(path).write_text("\n".join(rows),encoding="utf-8")

def build_alpha25(path):
    build_alpha242(path)
    raw=archive({'Hero':100,'S':200,'B':200},
                f'Hero: calls 20\nS: raises 180 to 200 and is all-in\nB: calls 180 and is all-in\nHero: calls 80 and is all-in\n{RUN}',
                500).replace('Hero collected 500 from pot','Hero collected 300 from pot\nS collected 200 from pot').replace('#BR9:','#BR9500:')
    with Path(path).open("a",encoding="utf-8") as handle:
        handle.write("\n"+raw)
        # Posted blind choices intentionally differ by stage; not hardcoded in UI.
        for ident,bb,size in ((9601,40,5),(9602,60,9)):
            sb=bb//2
            extra=archive({'Hero':1000,'V':1000},'Hero: folds',sb+bb,winner='V',size=size,sb=sb,bb=bb)
            handle.write("\n"+extra.replace('#BR9:',f'#BR{ident}:'))


if __name__ == "__main__":
    if "--alpha25" in sys.argv[2:]:
        build_alpha25(sys.argv[1])
    elif "--alpha242" in sys.argv[2:]:
        build_alpha242(sys.argv[1])
    elif "--alpha24" in sys.argv[2:]:
        build_audit24(sys.argv[1])
    elif "--leak-new" in sys.argv[2:]:
        build_leak_new(sys.argv[1])
    elif "--sessions" in sys.argv[2:]:
        from tests.test_sessions import build_session_fixture
        build_session_fixture(sys.argv[1])
    elif "--finance" in sys.argv[2:]:
        build_finance(sys.argv[1])
    elif "--flow" in sys.argv[2:]:
        build_flow(sys.argv[1])
    else:
        build(sys.argv[1], loss="--loss" in sys.argv[2:])

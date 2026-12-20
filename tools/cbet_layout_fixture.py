"""Five independent synthetic histories for the actual packaged Qt UI."""
from pathlib import Path
import sys
from tests.test_alpha17_cbet import hand,FLOP,TURN,RIVER

def build(path):
    rows=[
      hand(101,f"V: calls 10\nHero: raises 20 to 40\nV: calls 20\n{FLOP}\nHero: bets 30\nV: calls 30\n{TURN}\nHero: bets 75\nV: folds\nUncalled bet (75) returned to Hero",150,ante=5),
      hand(102,f"V: calls 10\nHero: raises 20 to 40\nV: calls 20\n{FLOP}\nHero: checks\nV: bets 30\nHero: folds\nUncalled bet (30) returned to V",90,ante=5,winner="V"),
      hand(301,f"V: raises 20 to 40\nHero: calls 20\n{FLOP}\nHero: checks\nV: bets 25 and is all-in\nHero: calls 25\n{TURN}\n{RIVER}",130,stacks={"V":65,"Hero":300}),
      hand(201,f"Hero: raises 20 to 40\nS: calls 30\nB: calls 20\n{FLOP}\nS: checks\nB: checks\nHero: bets 30\nS: raises 30 to 60\nB: folds\nHero: folds\nUncalled bet (30) returned to S",180,stacks={"Hero":300,"S":300,"B":300},winner="S",size=5),
      hand(202,f"Hero: raises 20 to 40\nS: calls 30\nB: calls 20\n{FLOP}\nS: checks\nB: checks\nHero: bets 30\nS: folds\nB: calls 30\n{TURN}\nB: checks\nHero: checks\n{RIVER}\nB: checks\nHero: checks",180,stacks={"Hero":300,"S":300,"B":300},size=5)]
    Path(path).write_text("\n".join(rows),encoding="utf-8")
if __name__=="__main__":build(sys.argv[1])

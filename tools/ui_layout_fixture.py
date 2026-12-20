"""Public synthetic QA scenarios; never imports user data."""
from pathlib import Path
import sys

from tests.fixtures import allin, walk
from tests.test_decision_state import FLOP, RUN, archive


def build(path):
    stacks = {"Hero": 200, "S": 200, "B": 200, "A": 30, "C": 60, "D": 120}
    play = f"A: raises 10 to 30 and is all-in\nC: raises 30 to 60 and is all-in\nD: raises 60 to 120 and is all-in\nHero: calls 120\nS: folds\nB: folds\n{RUN}"
    side = archive(stacks, play, 360).replace("Hero collected 360 from pot",
                                             "Hero collected 180 from pot\nD collected 180 from pot").replace("#BR9:", "#BR9400:")
    post = archive({"Hero": 200, "V": 200},
                   f"Hero: calls 10\nV: checks\n{FLOP}\nV: checks\nHero: bets 40\nV: folds\nUncalled bet (40) returned to Hero", 40).replace("#BR9:", "#BR9401:")
    names = ["Hero", "S", "B", "A", "C", "D", "E", "F", "G"]
    nine = archive(dict.fromkeys(names, 200), "\n".join(f"{n}: folds" for n in names[3:] + names[:2]), 30, winner="B").replace("#BR9:", "#BR9402:")
    Path(path).write_text("\n".join([allin(1), walk(2), side, post, nine]), encoding="utf-8")


if __name__ == "__main__":
    build(sys.argv[1])

"""Deterministic, intentionally synthetic load histories; not a model of play."""
from datetime import date, timedelta
from functools import lru_cache
import re

from tests.fixtures import allin, walk
from tests.test_decision_state import archive

FLOP = "*** FLOP *** [2c 3c 4d]"
TURN = "*** TURN *** [2c 3c 4d] [7s]"
RIVER = "*** RIVER *** [2c 3c 4d 7s] [9h]"
PROFILES = {
    "simple": ("walk",) * 49 + ("final-river",),
    "rush": ("rush-postflop", "rush-showdown", "walk", "rush-postflop"),
    "final": ("final-dead", "final-river", "split", "four-way"),
    "all-in-heavy": ("final-river", "final-dead", "four-way", "rush-allin"),
    "multiway-heavy": ("four-way", "four-way", "rush-postflop", "final-dead"),
    "postflop-heavy": ("rush-postflop", "rush-showdown", "final-river", "split"),
    "mixed": ("walk", "rush-postflop", "rush-showdown", "rush-postflop", "final-dead",
              "final-river", "four-way", "split"),
}


@lru_cache(maxsize=256)
def template(name, scale):
    if name == "walk":
        return walk(9, sb=10*scale, bb=20*scale, ante=4*scale)
    if name == "rush-allin":
        return allin(9)
    if name.startswith("rush-"):
        opening = ["UTG: folds", "CO: calls 20", "Hero: raises 40 to 60",
                   "SB: folds", "V: calls 40", "CO: calls 40",
                   FLOP, "V: checks", "CO: checks", "Hero: bets 60",
                   "V: calls 60", "CO: folds", TURN, "V: checks", "Hero: bets 100"]
        if name == "rush-showdown":
            runout = ["V: calls 100", RIVER, "V: checks", "Hero: checks",
                      "*** SHOWDOWN ***", "V: shows [Ks Kd]"]
            return archive({"Hero":310,"SB":240,"V":440,"UTG":120,"CO":245},
                           "\n".join(opening+runout), 510, size=5)
        return archive({"Hero":310,"SB":240,"V":440,"UTG":120,"CO":245},
                       "\n".join(opening+["V: folds","Uncalled bet (100) returned to Hero"]),
                       310,size=5)
    if name == "final-dead":
        return archive({"Hero":100,"F":80,"V":200}, "\n".join([
            "Hero: calls 20", "F: folds", "V: checks", FLOP, "V: checks", "Hero: checks",
            TURN, "V: checks", "Hero: checks", RIVER, "V: bets 180 and is all-in",
            "Hero: calls 80 and is all-in", "Uncalled bet (100) returned to V", "V: shows [Ks Kd]",
            ]), 210)
    if name == "final-river":
        return archive({"Hero":220,"V":220}, "\n".join([
            "Hero: calls 10", "V: checks", FLOP, "V: checks", "Hero: checks", TURN,
            "V: bets 40", "Hero: calls 40", RIVER, "V: bets 160 and is all-in",
            "Hero: calls 160 and is all-in", "V: shows [Ks Kd]",
            ]), 440)
    if name == "split":
        board = "\n".join(["*** FLOP *** [As Ks Qs]", "V: checks", "Hero: checks",
                          "*** TURN *** [As Ks Qs] [Js]", "V: checks", "Hero: checks",
                          "*** RIVER *** [As Ks Qs Js] [Ts]", "V: bets 180 and is all-in",
                          "Hero: calls 180 and is all-in", "V: shows [4c 5d]"])
        return archive({"Hero":200,"V":200},"Hero: calls 10\nV: checks\n"+board,400,
                 hero="[2c 3d]").replace("Hero collected 400 from pot","Hero collected 200 from pot\nV collected 200 from pot")
    if name == "four-way":
        return archive({"Hero":100,"Dead":100,"Deep":100,"Short":50}, "\n".join([
            "Short: calls 20", "Hero: calls 20", "Dead: calls 10", "Deep: checks",
            FLOP,"Dead: checks","Deep: checks","Short: checks","Hero: checks",
            TURN,"Dead: checks","Deep: bets 80 and is all-in","Short: calls 30 and is all-in",
            "Hero: calls 80 and is all-in","Dead: folds","Short: shows [Ks Kd]","Deep: shows [Qs Qd]",RIVER,
        ]),270)
    raise ValueError(f"Unknown synthetic template: {name}")


def synthetic(i, profile="mixed"):
    cycle = PROFILES[profile]
    name = cycle[(i-1)%len(cycle)]
    body = template(name,1+i%3)
    stamp=(date(2026,1,1)+timedelta(days=(i*17)%365)).strftime("%Y/%m/%d")
    stakes=("0.25","1","2.50","3","10","25")
    tournament=(i//50)*200 + sorted(set(cycle)).index(name)*10 + i%6+1
    header,*suffix=body.splitlines()
    header=header.replace("#BR9:",f"#BR{i}:",1)
    header=re.sub(r"Tournament #\d+,",f"Tournament #{tournament},",header,count=1)
    header=re.sub(r"\$[\d.]+",f"${stakes[i%6]}",header,count=1)
    return "\n".join([header.replace("2026/01/01",stamp),*suffix])

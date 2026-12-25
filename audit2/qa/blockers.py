"""Public synthetic witness and private raw-only discovery. Prints counts, no IDs."""
import argparse
from collections import Counter
import io
from pathlib import Path
import re
import zipfile


CARDS = re.compile(r"[2-9TJQKA][cdhs]")


def hands(source):
    with zipfile.ZipFile(source) as z:
        for i in z.infolist():
            if i.filename.lower().endswith(".zip"):
                yield from hands(io.BytesIO(z.read(i)))
            elif i.filename.lower().endswith(".txt"):
                for h in re.split(r"(?m)(?=^Poker Hand #)", z.read(i).decode("utf-8-sig").replace("\r","")):
                    if h.startswith("Poker Hand #"):
                        yield h


def scan(source):
    checked = set()
    counts = Counter()
    for h in hands(source):
        header, _, rest = h.partition("\n")
        ident = header.split(":",1)[0]
        if ident in checked:
            continue
        checked.add(ident)
        body = rest.partition("*** SUMMARY ***")[0]
        folded = set(re.findall(r"^(.+): folds$", body, re.M))
        exposed = {}
        for m in re.finditer(r"^(?:Dealt to (.+?)|(.+?): shows) \[([^\]]+)\]", body,re.M):
            n=m[1] or m[2]
            if CARDS.findall(m[3]):
                exposed.setdefault(n,m.start())
        relevant=(folded & exposed.keys())-{"Hero"}
        if relevant:
            counts["known_folded_opponent"]+=1
            if 'Hero: folds' not in body:
                counts["known_folded_opponent_hero_not_folded"]+=1
                if "*** RIVER ***" in body:
                    counts["known_folded_opponent_live_hero_complete_board"]+=1
                pos=body.find(" and is all-in")
                if pos!=-1 and any(exposed[n]<pos for n in relevant):
                    counts["known_before_first_explicit_allin_live_hero"]+=1
    return {"unique_hands":len(checked),**{k:counts[k] for k in ("known_folded_opponent","known_folded_opponent_hero_not_folded","known_folded_opponent_live_hero_complete_board","known_before_first_explicit_allin_live_hero")}}


def witness(blocker=None):
    from tests.test_decision_state import archive
    play = "\n".join(("F: folds","Hero: calls 10","V: checks","*** FLOP *** [2s 7c 9h]",
        "Hero: checks","V: checks","*** TURN *** [2s 7c 9h] [Jd]",
        "Hero: bets 80 and is all-in","V: calls 80 and is all-in",
        "*** RIVER *** [2s 7c 9h Jd] [3d]","*** SHOWDOWN ***","V: shows [Kc Ks]"))
    if blocker: play="Dealt to F ["+blocker+"]\n"+play
    return archive({"F":200,"Hero":100,"V":100},play,200)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive",type=Path);print(scan(p.parse_args().archive))

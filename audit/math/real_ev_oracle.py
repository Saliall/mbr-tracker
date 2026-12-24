"""Check simple heads-up known-card locks directly from archive vs stored all-in EV.
No product imports. Sample by stable raw traversal, cap per stage/street, and suppress IDs.
Explicitly excludes side pots, earlier all-ins not marked in text, nonclosed betting, and
ambiguous histories rather than silently treating other hands as verified.
"""
import argparse
from collections import Counter
import ctypes
from fractions import Fraction
from itertools import chain
import json
from math import comb, isclose
from pathlib import Path
import re
import sqlite3

from raw_oracle import integer, members
CARDS = re.compile(r"[2-9TJQKA][cdhs]")


def controls(text):
    for body in re.split(r"(?m)(?=^Poker Hand #)",text):
        if not body.strip(): continue
        lines=body.partition("*** SUMMARY ***")[0].splitlines()
        header=lines[0]; title=lines[1]
        m=re.search(r"(\d+)-max",title)
        if not m or int(m[1]) not in (5,9):continue
        stage="rush" if int(m[1])==5 else "final"
        seats={}; hands={}; folded=set(); board=[]; lock=None; paid=Counter(); current=Counter(); after=False
        for line in lines[2:]:
            if line.startswith("Seat "):
                match=re.match(r"Seat \d+: (.*) \(([\d,]+) in chips\)",line)
                if match:seats[match[1]]=integer(match[2])
            elif line.startswith(("*** FLOP","*** TURN","*** RIVER")):
                board=CARDS.findall(line);current.clear()
            elif line.startswith("Dealt to Hero "):hands["Hero"]=CARDS.findall(line)
            elif ": shows [" in line:
                who,shown=line.split(": shows [",1);hands[who]=CARDS.findall(shown.partition("]")[0])
            elif line.startswith("Uncalled bet ("):
                amount,who=re.match(r"Uncalled bet \(([\d,]+)\) returned to (.*)",line).groups()
                paid[who]-=integer(amount);current[who]-=integer(amount)
            else:
                who,sep,act=line.partition(": ")
                if not sep or who not in seats:continue
                if act=="folds":folded.add(who)
                amount=0
                if act.startswith("posts "):amount=integer(act.split()[-1])
                elif act.startswith(("bets ","calls ")):amount=integer(act.split()[1])
                elif act.startswith("raises "):amount=integer(act.split()[3])-current[who]
                if amount:
                    if lock and len(board)>len(lock[0]):after=True
                    paid[who]+=amount
                    if not act.startswith("posts the ante "):current[who]+=amount
                if paid[who]==seats[who] and lock is None:
                    lock=(tuple(board),set(seats)-folded)
        if lock is None or after or len(board)!=5:continue
        locked, opponents=lock;live=set(seats)-folded
        if opponents!=live or len(live)!=2 or "Hero" not in live or len(locked) not in (0,3,4):continue
        other=next(iter(live-{"Hero"})); heroes=hands.get("Hero",[])+hands.get(other,[])
        if len(heroes)!=4 or len(set(heroes+board))!=9:continue
        if paid["Hero"]!=paid[other] or max(paid.values())!=paid["Hero"]:continue
        yield stage, header.split("#",1)[1].split(":",1)[0], heroes, locked, sum(paid.values()), paid["Hero"]


def run(library, db, archives, caps):
    f=ctypes.CDLL(str(library.resolve())).hu_counts
    i=ctypes.c_int;p=ctypes.POINTER(i);count=ctypes.c_longlong
    f.argtypes=[p,p,i,ctypes.POINTER(count)];f.restype=None
    card=lambda s:4*"23456789TJQKA".index(s[0])+"cdhs".index(s[1])
    c=sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True)
    stats=Counter(); supplied=Counter(); tested=set();boards=0;max_error=0
    try:
        for text in chain.from_iterable(members(z) for z in archives):
            if not text.startswith("Poker Hand #"):continue
            for stage,ident,h,b,pot,contribution in controls(text):
                k=len(b);cat=(stage,k)
                if ident in tested:continue
                supplied[cat]+=1
                if stats[cat]>=caps[{0:0,3:1,4:2}[k]]:continue
                out=(count*3)();f((i*4)(*map(card,h)),(i*k)(*map(card,b)),k,out)
                n=sum(out);assert n==comb(48-k,5-k)
                expected=float(Fraction(pot*(2*out[0]+out[1]),2*n)-contribution)
                row=c.execute('SELECT ev,ev_status,stage FROM hands WHERE id=?',(ident,)).fetchone()
                if not row or row[2]!=stage or row[1]!="adjusted" or not isclose(expected,row[0],abs_tol=1e-8):
                    raise AssertionError("Independent closed-HU all-in EV mismatch")
                stats[cat]+=1;tested.add(ident);boards+=n;max_error=max(max_error,abs(row[0]-expected))
        fmt=lambda d:{f"{stage}/{k}":x for (stage,k),x in sorted(d.items())}
        return dict(eligible_simple=fmt(supplied),tested=fmt(stats),exact_board_completions=boards,max_abs_chips=max_error)
    finally:c.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("oracle",type=Path);p.add_argument("db",type=Path)
    p.add_argument("archives",type=Path,nargs="+");p.add_argument("--caps",nargs=3,type=int,default=[6,64,256])
    a=p.parse_args();print(json.dumps(run(a.oracle,a.db,a.archives,a.caps),indent=2))


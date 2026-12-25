"""Audit imported seat labels and effective start stacks against source seats/blinds.

No product parsing/stat helpers. Only aggregate discrepancies are returned;
DBs must be fully imported, private, closed to writers before this check.
"""
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import sys
from scan import raws


def raw_seats(text):
    pre=text.partition("*** HOLE CARDS ***")[0]
    h,tab,*_=pre.splitlines()
    ident=re.match(r"Poker Hand #(BR\d+):",h)[1]
    bb=int(re.search(r"/([\d,]+)\(",h)[1].replace(",",""))
    cap,button=map(int,re.search(r"(\d+)-max Seat #(\d+)",tab).groups())
    players={n:(int(s),int(v.replace(",",""))) for s,n,v in re.findall(r"^Seat (\d+): (.+) \(([\d,]+) in chips\)$",pre,re.M)}
    position={}
    for n,blind in re.findall(r"^(.+): posts (small|big) blind ",pre,re.M):
        position[n]="BB" if blind=="big" else ("BTN/SB" if cap==9 and len(players)==2 else "SB")
    # Start at seat physically after the button; late seats are immediately
    # before the button, even when seat numbers are sparse or button is dead.
    circle=sorted(players,key=lambda n:(players[n][0]-button-1)%cap)
    rest=[n for n in circle if n not in position]
    if rest and players[rest[-1]][0]==button:
        position[rest.pop()]="BTN"
    labels={0:(),1:("CO",),2:("HJ","CO"),3:("UTG","HJ","CO"),
            4:("UTG","UTG+1","HJ","CO"),5:("UTG","UTG+1","MP","HJ","CO"),
            6:("UTG","UTG+1","MP","MP+1","HJ","CO")}[len(rest)]
    if cap!=9 and len(rest)==2:
        labels=("UTG","CO")
    position.update(zip(rest,labels))
    return ident,cap,{n:(position[n],initial,min(initial,max(other[1] for v,other in players.items() if v!=n))/bb)
                      for n,(_,initial) in players.items()}


def check(path,dbpath):
    sums=Counter(); source_ids=set()
    with sqlite3.connect(Path(dbpath).resolve().as_uri()+'?mode=ro',uri=True) as db:
        for text in raws(path):
            ident,cap,pred=raw_seats(text)
            if ident in source_ids:raise ValueError("duplicate source ID")
            source_ids.add(ident)
            got={n:(pos,i,eff) for n,pos,i,eff in db.execute(
                "SELECT name,position,stack,effective_bb FROM players WHERE hand_id=?",(ident,))}
            sums["hands"]+=1
            sums["source_seats"]+=len(pred)
            sums["different_rosters"]+=got.keys()!=pred.keys()
            for n in pred.keys() & got.keys():
                for j,tag in enumerate(("position","start","effective_start_bb")):
                    if pred[n][j]!=got[n][j]:sums[f"{tag}_mismatch_cap_{cap}"]+=1
        sums['db_hands_without_source']=sum(i not in source_ids for i, in db.execute('SELECT id FROM hands'))
    return sums


if __name__=="__main__":
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))

"""Cross-check raw witnesses for inferred short-to-Final stages; output aggregates only.
Direct raw ZIP extraction of tournament/place, occupied seats and chronological blind levels.
This tracks the adjacent 5 -> short block -> 9 category only; terminal Rush uses other evidence.
"""
from collections import defaultdict, Counter
import argparse,re
from audit2.qa.summary_prevalence import members


def check(z):
    events=defaultdict(list);place={};seen=set();c=Counter()
    for txt in members(z):
        for part in re.split(r"(?m)(?=^(?:Tournament #|Poker Hand #))",txt):
            if part.startswith("Tournament #"):
                t=re.match(r"^Tournament #(\d+),",part)[1]
                place[t]=int(re.search(r"You finished the tournament in (\d+)",part)[1])
            elif part.startswith("Poker Hand #"):
                h,rest=part.split("\n",1)
                i,t=re.match(r"Poker Hand #(BR\d+): Tournament #(\d+),",h).groups()
                if i in seen:continue
                seen.add(i)
                tm=h.split(" - ")[-1].strip()
                cap=int(re.search(r" (\d+)-max Seat #",rest.splitlines()[0])[1])
                n=len(re.findall(r"(?m)^Seat \d+: .+ \([\d,]+ in chips\)\r?$",rest.partition("*** HOLE CARDS ***")[0]))
                lev=int(re.search(r"Level\s*(\d+)",h)[1])
                events[t].append((tm,i,cap,n,lev))
    for t,rows in events.items():
        rows.sort(); k=0
        while k<len(rows):
            j=k;k+=1
            if rows[j][2] not in (2,3,4):continue
            while k<len(rows) and rows[k][2] in (2,3,4):k+=1
            if j<1 or k==len(rows) or rows[j-1][2]!=5 or rows[k][2]!=9:continue
            count=k-j;c["short_hands_bracketed_5_to_9"]+=count
            if t not in place:c["missing_summary"]+=count;continue
            if place[t]>rows[k][3]:c["place_worse_than_occupied_first_final"]+=count
            if any(a[-1]>b[-1] for a,b in zip(rows[j-1:k],rows[j:k+1])):
                c["witness_blind_level_decreased"]+=count
    return {"unique_hands":len(seen),**{s:c[s] for s in ["short_hands_bracketed_5_to_9","missing_summary","place_worse_than_occupied_first_final","witness_blind_level_decreased"]}}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");print(check(p.parse_args().archive))

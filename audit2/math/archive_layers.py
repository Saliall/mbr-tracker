"""Reconcile raw all-live multiway claims against stored read-only EV; print counts only."""
import ctypes
from fractions import Fraction
from collections import Counter
import json
from math import comb
import re
import sys
import sqlite3
from pathlib import Path
from .pot_oracle import DECK,members,read,rank,value


def layers(paid, names):
    # Every chip is in the main until the shortest LIVE claimant is covered.
    claims=[]
    low=0
    for top in sorted({paid[n] for n in names if paid[n]}):
        claimants=tuple(n for n in names if paid[n]>=top)
        count=sum(max(0,min(top,x)-low) for x in paid.values())
        claims.append((low,top,claimants,count))
        low=top
    return claims


def lock(tier, trace, stacks):
    low,top,eligible,amount=tier
    if len(eligible)==1:return None
    for board,snapshot,folds in trace:
        if all(snapshot.get(n,0)>=top for n in eligible) and all(
                n in folds or n in eligible or p<low+1 for n,p in snapshot.items()) and any(
                snapshot.get(n,0)==stacks[n] for n in eligible) and sum(
                max(0,min(top,x)-low) for x in snapshot.values())==amount:
            return board
    return None


def reference(lib):
    i=ctypes.c_int
    fn=ctypes.CDLL(str(Path(lib).resolve())).multi_counts
    p=ctypes.POINTER(i)
    fn.argtypes=[i,p,p,i,p,i,ctypes.POINTER(ctypes.c_longlong)]
    fn.restype=None
    def run(cards,board,eligible,amount):
        names=['Hero',*(n for n in cards if n!='Hero')]
        arr=lambda vals:(i*len(vals))(*vals)
        count=(ctypes.c_longlong*10)()
        fn(len(names),arr([DECK.index(c) for n in names for c in cards[n]]),
           arr([DECK.index(c) for c in board]),len(board),arr([sum(1<<names.index(n) for n in eligible)]),1,count)
        n=sum(count)
        assert n==comb(52-2*len(names)-len(board),5-len(board))
        return sum(Fraction(count[i]*amount,i*n) for i in range(1,len(names)+1)),n
    return run


def check(db,archive,lib,preflop_cap=4):
    native=reference(lib); summary=Counter(); available=Counter(); checked=Counter()
    err=0.; budget=Counter()
    con=sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True)
    for txt in members(Path(archive).read_bytes()):
        if not txt.startswith('Poker Hand #'):continue
        for raw in re.split(r'(?m)(?=^Poker Hand #)',txt):
            if not raw.strip():continue
            summary['raw']+=1
            if '*** RIVER' not in raw or raw.count(': shows [')<2:continue
            item=read(raw,all_layers=True)
            if not item:continue
            board,cards,paid,refund,won,stacks,folds,trace=item
            tiers=layers(paid,cards)
            ranks={n:rank((*p,*board)) for n,p in cards.items()}
            bounds={n:[0,0] for n in cards}
            ties=0; ordinary=Counter()
            for _,_,elig,amt in tiers:
                best=max(ranks[n] for n in elig)
                wins=[n for n in elig if ranks[n]==best]
                for n in wins:
                    ordinary[n]+=(amt+len(wins)-1)//len(wins)
                    bounds[n][0]+=amt//len(wins)
                    bounds[n][1]+=amt//len(wins)+amt%len(wins)
                ties+=len(wins)>1
            assert all(lo<=won[n]<=hi for n,(lo,hi) in bounds.items()),'actual award incompatible with physical pot'
            summary['recorded_award_above_one_odd_chip_per_winner']+=any(won[n]>ordinary[n] for n in cards)
            summary['actual_award_checked']+=1;summary['actual_tied_any_pot']+=bool(ties)
            relevant=[(eligible,amt,lock(t,trace,stacks)) for t in tiers for _,_,eligible,amt in [t] if 'Hero' in eligible]
            key=','.join('-' if b is None else str(len(b)) for _,_,b in relevant)
            available[key]+=1
            # Verify only cases in which all hero-contested caps have identifiable locks;
            # mixed retained+resolved awards tested separately on minimum fixtures.
            if any(len(elig)>1 and (b is None or len(b)==5) for elig,amt,b in relevant):continue
            stage='rush' if '5-max' in raw.splitlines()[1] else 'final' if '9-max' in raw.splitlines()[1] else 'other'
            if any(b==() for _,_,b in relevant):
                if budget[(stage,key)]>=preflop_cap:continue
                budget[(stage,key)]+=1
            expected=Fraction(-paid['Hero'])
            for elig,amt,b in relevant:
                if len(elig)==1:
                    expected+=amt;continue
                val,n=native(cards,b,elig,amt);expected+=val;summary['layer_board_evaluations']+=n
                if len(b)==4 and summary['fresh_python_layers']<10:
                    assert value(cards,b,{elig:amt})==(val,n)
                    summary['fresh_python_layers']+=1
            ident=raw.split(':',1)[0].split('#')[1]
            row=con.execute('SELECT ev,ev_status,net FROM hands WHERE id=?',(ident,)).fetchone()
            assert row and row[1]=='adjusted' and row[2]==won['Hero']-paid['Hero']
            error=abs(row[0]-float(expected))
            assert error<1e-8, 'physical-lock EV differs from ledger'
            err=max(err,error);checked[key]+=1;summary['stored_ev_checked']+=1
            summary['multiway_with_sidepot']+=len(tiers)>1;summary['unequal_lock_streets']+=len({b for _,_,b in relevant if b is not None})>1
            summary['refund']+=bool(refund);summary['EV_checked_with_recorded_tie']+=bool(ties)
    summary['diagnosed_ambiguous_awards']=con.execute("SELECT COUNT(*) FROM ev_diagnostics WHERE reason='ambiguous_odd_chip'").fetchone()[0]
    con.close()
    return dict(counts=dict(summary),max_absolute_error_chips=err,eligible=dict(available),checked=dict(checked))

if __name__=='__main__':print(json.dumps(check(*sys.argv[1:]),indent=2))

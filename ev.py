"""Known-card all-in adjusted result with per-pot locks and coverage."""
import ctypes, sys, os
from pathlib import Path
from functools import lru_cache
import preflop_table

def card_id(c): return '23456789TJQKA'.index(c[0])*4+'cdhs'.index(c[1])
@lru_cache(maxsize=1)
def library():
    p=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/('equity.dll' if os.name=='nt' else 'equity.so')
    lib=ctypes.CDLL(str(p)); f=lib.exact_payout; ptr=ctypes.POINTER(ctypes.c_int)
    f.argtypes=[ctypes.c_int,ptr,ctypes.c_int,ptr,ctypes.c_int,ptr,ptr]; f.restype=ctypes.c_double
    return lib

def payout(players,board,masks,amounts):
    if len(masks)!=len(amounts) or any(a<0 or a>2147483647 for a in amounts):
        raise ValueError('invalid native pot amounts')
    cards=[card_id(c) for p in players for c in p.cards]
    if len(players)==2 and not board and all(len(p.cards)==2 for p in players):
        result=preflop_table.payout(cards,masks,amounts)
        if result is not None: return result
    arr=lambda x:(ctypes.c_int*len(x))(*x)
    return library().exact_payout(len(players),arr(cards),len(board),arr([card_id(c) for c in board]),len(masks),arr(masks),arr(amounts))

def adjusted(h):
    hero=h.hero; actual=hero.won-hero.paid
    if hero.folded: return float(actual),'actual'
    live=[n for n,p in h.players.items() if not p.folded]
    if len(live)<2 or not any(h.players[n].allin for n in live): return float(actual),'actual'
    names=['Hero']+[n for n in live if n!='Hero']; players=[h.players[n] for n in names]
    if any(len(p.cards)!=2 for p in players) or h.rake or len(h.board)!=5: return float(actual),'unresolved'
    groups={}; unresolved=False; complete=True; guaranteed=0; last=0
    for level in sorted({p.paid for p in h.players.values() if p.paid>0}):
        low=last; last=level; amount=(level-low)*sum(p.paid>=level for p in h.players.values()); eligible={n for n in names if h.players[n].paid>=level}
        if 'Hero' not in eligible: continue
        if len(eligible)==1: guaranteed+=amount; continue
        if not any(h.players[n].allin for n in eligible): complete=False; continue
        mask=sum(1<<i for i,n in enumerate(names) if n in eligible)
        board_lock=None
        for board,snapshot in h.snapshots:
            if not all(snapshot[n][0]>=level and not snapshot[n][1] for n in eligible): continue
            if not any(snapshot[n][2] for n in eligible): continue
            if any(not fold and paid>=level and n not in eligible for n,(paid,fold,_) in snapshot.items()): continue
            if sum(max(0,min(paid,level)-low) for paid,_,_ in snapshot.values())!=amount: continue
            board_lock=board; break
        if board_lock is None: unresolved=True; complete=False; continue
        if len(board_lock)==5: complete=False; continue
        masks,amounts=groups.setdefault(board_lock,([],[])); masks.append(mask); amounts.append(amount)
    delta=0.0; expected_total=0.0; resolved=0
    for board,(masks,amounts) in groups.items():
        expected=payout(players,board,masks,amounts); observed=payout(players,h.board,masks,amounts)
        if min(expected,observed)<0: unresolved=True; complete=False; continue
        delta+=expected-observed; expected_total+=expected; resolved+=1
    # If all contested winnings are covered, replace the actual collected
    # chips outright. A theoretical river split can differ from actual
    # integer odd-chip awards. Keep delta method for partially covered pots.
    if complete and resolved: delta=expected_total+guaranteed-hero.won
    return float(actual)+delta,('partial' if resolved else 'unresolved') if unresolved else ('adjusted' if resolved else 'river')

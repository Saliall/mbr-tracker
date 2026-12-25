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

def locked_plan(h,names):
    groups={}; unresolved=False; complete=True; guaranteed=0; last=0
    retained=[]
    for level in sorted({p.paid for p in h.players.values() if p.paid>0}):
        low=last; last=level; amount=(level-low)*sum(p.paid>=level for p in h.players.values()); eligible={n for n in names if h.players[n].paid>=level}
        if 'Hero' not in eligible: continue
        if len(eligible)==1: guaranteed+=amount; continue
        mask=sum(1<<i for i,n in enumerate(names) if n in eligible)
        if not any(h.players[n].allin for n in eligible): complete=False; retained.append((mask,amount)); continue
        board_lock=None
        for board,snapshot in h.snapshots:
            if not all(snapshot[n][0]>=level and not snapshot[n][1] for n in eligible): continue
            if not any(snapshot[n][2] for n in eligible): continue
            if any(not fold and paid>=level and n not in eligible for n,(paid,fold,_) in snapshot.items()): continue
            if sum(max(0,min(paid,level)-low) for paid,_,_ in snapshot.values())!=amount: continue
            board_lock=board; break
        if board_lock is None: unresolved=True; complete=False; retained.append((mask,amount)); continue
        if len(board_lock)==5: complete=False; retained.append((mask,amount)); continue
        masks,amounts=groups.setdefault(board_lock,([],[])); masks.append(mask); amounts.append(amount)
    return groups,retained,guaranteed,complete,unresolved

class InconsistentMixedAward(ValueError):
    """The recorded total lies outside even the conservative physical-pot bounds."""


def mixed_award(h,players,corrected,retained,guaranteed,*,validate=False):
    def bounds(layers):
        lo=hi=0
        # Dead chips fund a physical pot; a folded player's contribution cap
        # does not create another odd chip. Eligible masks distinguish actual pots.
        pots={}
        for mask,amount in layers:
            pots[mask]=pots.get(mask,0)+amount
        for mask,amount in pots.items():
            unit=payout(players,h.board,[mask],[1])
            if unit<0: return None
            if unit:
                # A recorded three-way split may give BOTH leftover chips
                # to one winner. A ceil cap silently rules that source out.
                tied=round(1/unit)
                base,rem=divmod(amount,tied)
                lo+=base
                hi+=base+rem
        return lo,hi
    a,b=bounds(corrected),bounds(retained)
    if a is None or b is None: return None
    total=h.hero.won-guaranteed
    low,high=max(b[0],total-a[1]),min(b[1],total-a[0])
    if low>high and validate:
        raise InconsistentMixedAward()
    return low if low == high else None

AMBIGUOUS_AWARD = 'ambiguous_odd_chip'

def _note_ambiguity(diagnostics):
    if diagnostics is not None: diagnostics.append(AMBIGUOUS_AWARD)

def _mixed_plan(h):
    if h.hero.folded: return None
    names=['Hero']+[n for n,p in h.players.items() if n!='Hero' and not p.folded]
    players=[h.players[n] for n in names]
    if len(players)<3 or any(len(p.cards)!=2 for p in players) or h.rake or len(h.board)!=5: return None
    groups,retained,guaranteed,complete,_=locked_plan(h,names)
    if complete or not groups: return None
    corrected=[(m,a) for masks,amounts in groups.values() for m,a in zip(masks,amounts)]
    return players,corrected,retained,guaranteed

def repair_stored_mixed(h,value,status,diagnostics=None):
    """Repair a stored legacy mixed-pot adjustment; retain fractional EV if ambiguous."""
    if value is None or status not in ('adjusted','partial'): return value,status
    plan=_mixed_plan(h)
    if plan is None: return value,status
    players,corrected,retained,guaranteed=plan
    old_observed=payout(players,h.board,[m for m,a in corrected],[a for m,a in corrected])
    if old_observed<0:
        return adjusted(h,diagnostics)
    award=mixed_award(h,players,corrected,retained,guaranteed)
    if award is None:
        _note_ambiguity(diagnostics)
        return value,status
    # Original value was actual + expected - fractional observed.
    change=old_observed+guaranteed+award-h.hero.won
    return (value+change if abs(change)>1e-9 else value),status

def recover_stored_mixed(h,value,status,diagnostics=None):
    """Recover discarded delta only for a possible alpha.24 mixed award failure."""
    if status!='unresolved' or value!=h.hero.won-h.hero.paid: return value,status
    plan=_mixed_plan(h)
    if plan is None or mixed_award(h,*plan) is not None: return value,status
    return adjusted(h,diagnostics)

def river_only(h):
    """Prove the first live all-in happened on a fully dealt river.

    Actual integer awards suffice: there was no random board left to run.
    Incomplete snapshots, fees and earlier locks remain on the existing path.
    """
    if h.rake or len(h.board) != 5 or not h.snapshots:
        return False
    if not {0, 3, 4, 5} <= {len(b) for b, _ in h.snapshots}:
        return False
    return all(not allin for board, snap in h.snapshots if len(board) < 5
               for _, folded, allin in snap.values() if not folded)


def repair_river_coverage(c):
    """Called under the owning migration transaction; never change monetary EV."""
    from core import parse
    repaired = 0
    for ident, raw, net in c.execute("""SELECT id,raw,net FROM hands
            WHERE ev_status='unresolved' AND ev=net AND stage IN ('rush','final')
            AND json_valid(board) AND json_array_length(board)=5"""):
        h = parse(raw)
        if h.id != ident or h.hero.won-h.hero.paid != net:
            raise ValueError("Stored river coverage evidence is inconsistent")
        live = [p for p in h.players.values() if not p.folded]
        if (not h.hero.folded and len(live) >= 2 and any(p.allin for p in live)
                and any(len(p.cards) != 2 for p in live) and river_only(h)):
            c.execute("UPDATE hands SET ev_status='river' WHERE id=?", (ident,))
            repaired += 1
    return repaired


def adjusted(h,diagnostics=None):
    hero=h.hero; actual=hero.won-hero.paid
    if hero.folded: return float(actual),'actual'
    live=[n for n,p in h.players.items() if not p.folded]
    if len(live)<2 or not any(h.players[n].allin for n in live): return float(actual),'actual'
    names=['Hero']+[n for n in live if n!='Hero']; players=[h.players[n] for n in names]
    if any(len(p.cards)!=2 for p in players):
        return float(actual), 'river' if river_only(h) else 'unresolved'
    if h.rake or len(h.board)!=5: return float(actual),'unresolved'
    groups,retained,guaranteed,complete,unresolved=locked_plan(h,names)
    delta=0.0; expected_total=0.0; resolved=0; corrected=[]
    for board,(masks,amounts) in groups.items():
        expected=payout(players,board,masks,amounts); observed=payout(players,h.board,masks,amounts)
        if min(expected,observed)<0: unresolved=True; complete=False; retained.extend(zip(masks,amounts)); continue
        corrected.extend(zip(masks,amounts))
        delta+=expected-observed; expected_total+=expected; resolved+=1
    # If all contested winnings are covered, replace the actual collected
    # chips outright. A theoretical river split can differ from actual
    # integer odd-chip awards. Keep delta method for partially covered pots.
    if complete and resolved: delta=expected_total+guaranteed-hero.won
    elif resolved:
        # PokerCraft records total awards, not the pot for each award. Infer
        # the retained integer award only when the observed totals constrain it
        # uniquely. Never assume a clockwise or seat-based odd-chip rule.
        try:
            retained_award = mixed_award(h,players,corrected,retained,guaranteed,validate=True)
        except InconsistentMixedAward:
            if diagnostics is not None: diagnostics.append('inconsistent_mixed_award')
            return float(actual),'unresolved'
        if retained_award is None:
            # Preserve expected minus fractional observed.
            # Uncertainty in integer allocation is separate from equity.
            _note_ambiguity(diagnostics)
        else:
            delta=expected_total+guaranteed+retained_award-hero.won
    return float(actual)+delta,('partial' if resolved else 'unresolved') if unresolved else ('adjusted' if resolved else 'river')


def repair_dead_cap_awards(c):
    """Called under the audit II migration transaction. Re-evaluate previously ambiguous AND seemingly unique tied mixed awards."""
    from core import parse
    repaired=0
    rows=c.execute("""SELECT h.id,h.raw,h.net,h.ev,h.ev_status,d.reason FROM hands h
        LEFT JOIN ev_diagnostics d ON d.hand_id=h.id
        WHERE h.ev_status IN ('partial','adjusted')
          AND (SELECT count(*) FROM players p WHERE p.hand_id=h.id AND NOT p.folded)>=3
          AND (SELECT min(paid)<max(paid) FROM players p WHERE p.hand_id=h.id AND NOT p.folded)""")
    for ident,raw,net,old,status,reason in rows:
        h=parse(raw)
        if h.id!=ident or h.hero.won-h.hero.paid!=net:
            raise ValueError('Stored mixed EV evidence is inconsistent')
        plan=_mixed_plan(h)
        if plan is None:
            continue
        players,corrected,retained,_=plan
        caps={mask for mask,_ in corrected+retained}
        # Only pots tied on the actual board can be sensitive to odd-chip allocation.
        # Even with no tie, conflicting collected totals need a visible unresolved status.
        if not any(0<payout(players,h.board,[mask],[1])<1 for mask in caps):
            try:
                mixed_award(h,*plan,validate=True)
            except InconsistentMixedAward:
                pass
            else:
                continue
        notes=[]
        value,state=adjusted(h,notes)
        new_reason=notes[0] if notes else None
        if (value,state,new_reason)==(old,status,reason):
            continue
        c.execute('UPDATE hands SET ev=?,ev_status=? WHERE id=?',(value,state,ident))
        from store import save_ev_diagnostics
        save_ev_diagnostics(c,ident,notes)
        repaired+=1
    return repaired

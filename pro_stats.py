"""Canonical extra opportunity predicates, evaluated on the action prefix."""
STREETS = ("", "Flop", "Turn", "River")
NEW_STATS = frozenset({
    "Open push", "Rejam", "Cold call", "Fold vs 4bet", "Call vs 4bet", "Iso",
    "Call direct push", "Fold direct push", "Call direct push · Cover",
    "Call direct push · Covered", "Call direct push · Equal",
    "Missed Flop cbet", "Delayed Turn cbet", "Turn probe",
    *(street + " check-raise" for street in STREETS[1:]),
})


def preflop(hand, actor, action, *, first, raises, callers, voluntary, aggression, clean_open,
            can_raise, tocall, push, pending_reraiser):
    p = hand.players[actor]
    raised, called, folded = (action == x for x in ("raises", "calls", "folds"))
    if first and not raises and not callers and can_raise and tocall:
        p.mark("Open push", raised and push)
    # Iso was already written by final_facts; use precisely its convention.
    if hand.table_size != 9 and not raises and callers and can_raise:
        p.mark("Iso", raised)
    if raises == 1 and tocall and actor not in voluntary and pending_reraiser:
        p.mark("Cold call", called)
    if raises == 1 and clean_open and not callers and tocall and can_raise and not hand.players[aggression[-1]].allin:
        p.mark("Rejam", raised and push)
    if raises == 3 and tocall and aggression[-2] == actor:
        p.mark("Fold vs 4bet", folded)
        p.mark("Call vs 4bet", called)
    if tocall and aggression:
        # Only a posted voluntary all-in raise, and only its direct responder
        # with no third live player. A forced short blind is not a shove.
        other = aggression[-1]
        q = hand.players[other]
        if other != actor and q.allin and not q.folded and sum(not x.folded for x in hand.players.values()) == 2:
            p.mark("Call direct push", called)
            p.mark("Fold direct push", folded)
            relation = "Cover" if p.stack > q.stack else "Covered" if p.stack < q.stack else "Equal"
            p.mark("Call direct push · " + relation, called)


def postflop(p, name, street, action, *, can_raise, price, tocall, first, checked, preflop_aggressor, delay):
    if street == 1 and name == preflop_aggressor and first and not price and can_raise:
        p.mark("Missed Flop cbet", action == "checks")
    if street == 2 and delay and first and not price and can_raise:
        if name == preflop_aggressor:
            p.mark("Delayed Turn cbet", action == "bets")
        elif preflop_aggressor not in checked:
            p.mark("Turn probe", action == "bets")
    if name in checked and tocall and can_raise:
        p.mark(STREETS[street] + " check-raise", action == "raises")

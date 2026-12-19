"""Final-only opportunity ledger. Called BEFORE committing each action."""


def position_map(h, sb, bb, others):
    if not 2 <= len(h.players) <= 9 or sb == bb or not 1 <= h.button <= 9:
        raise ValueError("invalid final table")
    if any(not 1 <= p.seat <= 9 or p.stack <= 0 for p in h.players.values()):
        raise ValueError("invalid final seat")
    h.players[bb].position = "BB"
    if sb:
        h.players[sb].position = "BTN/SB" if len(h.players) == 2 else "SB"
    # Clockwise from BB. A dead button must not promote the cutoff.
    if others and h.players[others[-1]].seat == h.button:
        h.players[others.pop()].position = "BTN"
    for n, pos in zip(reversed(others), ("CO", "HJ", "MP+1", "MP", "UTG+1", "UTG")):
        h.players[n].position = pos
    if len(others) >= 3:
        labels = {
            3: ("UTG",),
            4: ("UTG", "UTG+1"),
            5: ("UTG", "UTG+1", "MP"),
            6: ("UTG", "UTG+1", "MP", "MP+1"),
        }
        if len(others) not in labels:
            raise ValueError("ambiguous final positions")
        for n, pos in zip(others, labels[len(others)]):
            h.players[n].position = pos


def record(
    h,
    name,
    street,
    action,
    *,
    tocall,
    can_raise,
    first,
    raises,
    callers,
    opener,
    aggressor,
    preflop,
    checked,
    cbet,
    push,
    price,
):
    p = h.players[name]
    if not (tocall or can_raise):
        return
    live = [q for q in h.players.values() if not q.folded and q is not p]
    if not live:
        return
    jam = bool(aggressor and price and h.players[aggressor].allin)
    marks = {}

    def mark(stat, hit):
        marks[stat] = int(hit)
        p.mark(stat, hit)

    if street == 0:
        prior = (
            ("unopened" if not callers else "limped")
            if not raises
            else (
                ("open_call" if callers else "open")
                if raises == 1
                else "3bet"
                if raises == 2
                else "4bet+"
            )
        )
        raised = action == "raises"
        called = action == "calls"
        # Hand incidence (same convention as Rush), separate from legal raises.
        for stat, hit in [("VPIP", raised or called), ("PFR", raised)]:
            if hit or stat not in p.stats:
                p.stats[stat] = (int(hit), 1)
        if first and not raises and tocall:
            mark("Limp", called)
            if not callers and can_raise:
                mark("RFI", raised)
        if can_raise:
            if raised or "PFR legal" not in p.stats:
                p.stats["PFR legal"] = (int(raised), 1)
            mark("Raise", raised)
            mark("Push", raised and push)
            if raises in (1, 2):
                mark("3bet" if raises == 1 else "4bet", raised)
            if raises == 1 and callers:
                mark("Squeeze", raised)
            if not raises and callers:
                mark("Iso", raised)
        if tocall and raises:
            if raises == 1:
                mark("Fold vs open", action == "folds")
                mark("Call vs open", called)
            if raises == 2 and opener == name:
                mark("Fold vs 3bet", action == "folds")
                mark("Call vs 3bet", called)
            if jam:
                mark("Call push", called)
    else:
        h.postflop_actors.add(name)
        prior = "unbet" if not price else "facing_bet"
        label = ("", "Flop", "Turn", "River")[street]
        if not price and can_raise:
            mark(label + " bet", action == "bets")
        if tocall:
            mark(label + " fold facing wager", action == "folds")
            if can_raise:
                mark(label + " raise", action == "raises")
        if street == 1 and preflop:
            if not price and can_raise:
                if name == preflop:
                    mark("Flop cbet", action == "bets")
                elif (
                    not h.players[preflop].allin
                    and not h.players[preflop].folded
                    and preflop not in checked
                ):
                    mark("Flop donk", action == "bets")
            if tocall and cbet and aggressor == cbet and name != cbet:
                mark("Fold vs flop cbet", action == "folds")
        if name in checked and tocall and can_raise:
            mark("Check raise", action == "raises")
    if name == "Hero":
        effective = min(p.stack, max(q.stack for q in live)) / h.bb
        h.decisions.append(
            dict(
                street=street,
                prior=prior,
                facing_push=jam,
                active=len(live) + 1,
                effective_bb=effective,
                vs_bb=min(p.stack, h.players[aggressor].stack) / h.bb
                if aggressor and tocall
                else None,
                action_index=len(h.actions),
                remaining=p.stack - p.paid,
                all_in=push,
                action=action,
                can_raise=can_raise,
                to_call=tocall,
                marks=marks,
            )
        )

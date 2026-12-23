"""Read-only timeline adapter for finished, locally archived hands."""

import re
from types import SimpleNamespace

from core import HEADER, cards, integer
from decision_state import actual, decisions, pots
from night_analyzer import supported
from night_archive import equity_reason

STREETS = ("blinds", "preflop", "flop", "turn", "river")
BOARD_COUNT = (0, 0, 3, 4, 5)
PAYMENTS = {"the ante", "small blind", "big blind", "bets", "raises", "calls"}


def build_replay(raw, seats, bb, stage=None):
    """Project recorded movements; never derive advice, rankings or pot awards."""
    seats = sorted(seats, key=lambda seat: seat["seat"])
    names = [s["name"] for s in seats]
    if not raw or not 2 <= len(seats) <= 9 or "Hero" not in names or bb <= 0:
        raise ValueError("Archived roster or big blind is unavailable")
    outcome = actual(raw)
    if set(names) != set(outcome["players"]):
        raise ValueError("Archived roster does not match the recorded hand")

    # The strict engine can reject records the import parser supports. Such
    # hands still replay recorded actions, but do not claim snapshot coverage.
    try:
        anchors = {s["action_index"]: s for s in decisions(raw)}
        decision_state = "available"
    except ValueError:
        anchors = {}
        decision_state = "recorded_only"

    deal = re.search(r"^Dealt to Hero \[([^\]\n]+)\]\s*$", raw, re.MULTILINE)
    hole = list(cards(deal[1])) if deal else []
    positions = next(iter(anchors.values()), {}).get("players", {})
    seats = [
        dict(s, position=positions.get(s["name"], {}).get("position") or s["position"])
        for s in seats
    ]
    players = {
        s["name"]: dict(stack=s["stack"], bet=0, folded=False, all_in=False)
        for s in seats
    }
    paid = dict.fromkeys(names, 0)
    ante_piles = {}
    settled_layers = None
    shown = {}
    reveals = iter(outcome["reveals"])
    next_reveal = next(reveals, None)
    frames, pot, street, action_count, checked = [], 0, -1, 0, 0
    start_total = sum(p["stack"] for p in players.values())
    rake = outcome["rake"]

    def add(kind, player=None, amount=None):
        # Presentation projection: all visible piles partition the recorded pot.
        # Antes are separate only while posting; live bets already exclude antes.
        antes = ante_piles.copy() if street < 0 else {}
        bank = pot - sum(p["bet"] for p in players.values()) - sum(antes.values())
        transfer = dict(kind=kind, player=player, amount=amount) if kind in {"return", "collect"} else None
        frames.append(dict(
            chip_display=dict(bank=bank, antes=antes, transfer=transfer),
            event=dict(kind=kind, player=player, amount=amount),
            street=STREETS[street + 1],
            board=outcome["board"][:BOARD_COUNT[street + 1]],
            hero_cards=list(dict.fromkeys(hole + shown.get("Hero", []))) if street >= 0 else [],
            players={n: p.copy() for n, p in players.items()},
            pot=pot,
            action_count=action_count,
        ))
        if shown: frames[-1]["shown_cards"] = {n:list(c) for n,c in shown.items() if n!="Hero"}

    def reveal(to_street):
        nonlocal street
        while street < to_street:
            street += 1
            if street > 0:
                for p in players.values():
                    p["bet"] = 0
            add("street")

    def public_reveals():
        nonlocal next_reveal
        while next_reveal is not None and next_reveal[0] == action_count:
            _, st, player, visible = next_reveal
            reveal(st)
            shown[player] = list(visible)
            add("show",player)
            next_reveal = next(reveals,None)

    add("start")
    for action_street, name, kind, amount in outcome["actions"]:
        public_reveals()
        reveal(action_street)
        before = pot
        if anchor := anchors.get(action_count):
            if anchor["street"] != STREETS[street + 1] or name != "Hero" or kind == "collect":
                raise ValueError("Decision State action does not match the archive")
            if anchor["pot"] != pot or anchor["board"] != frames[-1]["board"] or any(
                (p["stack"], p["bet"], p["folded"], p["all_in"])
                != (q["stack"], q["live"], q["folded"], n in anchor["all_in"])
                for n, q in anchor["players"].items() for p in (players[n],)
            ):
                raise ValueError("Decision State snapshot disagrees with the archive")
            checked += 1
            if stage is not None:
                anchor["stage"] = stage
            opponents = anchor["effective"]
            effective = next(iter(opponents.values())) if len(opponents) == 1 else None
            call = anchor["call"]
            odds = eligible_pot = None
            if call > 0 and not players["Hero"]["folded"] and call <= players["Hero"]["stack"]:
                # Hypothetical *call only*, using the prefix. Hero can win only
                # contributions at or below their matched contribution cap.
                # This excludes every inaccessible side-pot slice and the
                # unmatched top contribution, including multiway cases.
                contributions = paid | {"Hero": paid["Hero"] + call}
                second = sorted(contributions.values(), reverse=True)[1]
                cap = min(contributions["Hero"], second)
                eligible_pot = sum(min(value, cap) for value in contributions.values())
                if eligible_pot >= call and cap >= contributions["Hero"]:
                    odds = call / eligible_pot
                else:
                    eligible_pot = None
            frames[-1]["decision"] = dict(
                action=action_count, call=call, odds=odds, eligible_pot=eligible_pot, effective=effective,
                reason=equity_reason(anchor), money_reason=supported(anchor),
            )

        p = players[name]
        if kind in PAYMENTS:
            p["stack"] -= amount
            p["all_in"] = p["stack"] == 0
            if kind == "the ante":
                ante_piles[name] = ante_piles.get(name, 0) + amount
            else:
                p["bet"] += amount
            pot += amount
            paid[name] += amount
        elif kind == "return":
            p["stack"] += amount
            if action_count in outcome["ante_refunds"]:
                ante_piles[name] -= amount
            else:
                p["bet"] = max(0, p["bet"] - amount)
            p["all_in"] = False
            pot -= amount
            paid[name] -= amount
        elif kind == "collect":
            if settled_layers is None:
                settled_layers = [layer["amount"] for layer in pots({n: dict(p, paid=paid[n]) for n, p in players.items()})["layers"]]
                frames[-1]["settled_layers"] = settled_layers
            p["stack"] += amount
            pot -= amount
            for q in players.values():
                q["bet"] = 0
                q["all_in"] = False
        elif kind == "folds":
            p["folded"], p["all_in"] = True, False
        elif kind != "checks":
            raise ValueError("Unsupported recorded replay action")
        if pot < 0 or p["stack"] < 0 or pot + sum(q["stack"] for q in players.values()) != start_total:
            raise ValueError("Recorded action does not conserve chips")
        action_count += 1
        add(kind, name, amount if amount else None)
        if kind in {"bets", "raises"} and before > 0:
            frames[-1]["bet_fraction"] = amount / before
        if kind == "collect":
            frames[-1]["settled_layers"] = settled_layers
    public_reveals()
    if pot != rake or any(p["stack"] != outcome["players"][n]["end"] for n, p in players.items()):
        raise ValueError("Recorded settlement does not reconcile")
    if rake:
        pot -= rake
        add("rake", amount=rake)
    live = [n for n in names if n not in outcome["folded"]]
    board = outcome["lock_board"]
    if len(live) == 2 and "Hero" in live and board is not None and len(board) >= 3:
        villain = next(n for n in live if n != "Hero")
        public_hero = frames[-1]["hero_cards"]
        public_villain = shown.get(villain, ())
        if len(public_hero) == len(public_villain) == 2:
            from ev import payout
            try:
                value = payout([SimpleNamespace(cards=x) for x in (public_hero, public_villain)], board, [3], [2])
                if 0 <= value <= 2:
                    frames[-1]["known_equity"] = dict(value=value/2, board=board)
            except OSError:
                pass  # Replay is still available without the optional native component.
    level,sb, _, ante = map(integer, HEADER.match(raw).group(4,5,6,7))
    return dict(raw=raw, seats=seats, frames=frames, bb=bb, checks=checked,level=level,
                blinds=dict(sb=sb, bb=bb, ante=ante),
                decision_state=decision_state)


def load_replay(connection, hand_id):
    """Load one hand from any stored stage without changing the catalog."""
    row = connection.execute("SELECT raw, bb, stage, net, ev, ev_status FROM hands WHERE id=?", (hand_id,)).fetchone()
    if row is None:
        raise ValueError("No stored hand with that ID")
    seats = [
        dict(s) for s in connection.execute(
            "SELECT name, position, seat, stack FROM players WHERE hand_id=? ORDER BY seat",
            (hand_id,),
        )
    ]
    return dict(build_replay(row["raw"], seats, row["bb"], row["stage"]), stage=row["stage"],
                result=dict(net=row["net"], ev=row["ev"], ev_status=row["ev_status"]))

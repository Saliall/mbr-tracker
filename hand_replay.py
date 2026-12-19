"""Read-only timeline adapter for finished, locally archived hands."""

import re

from core import cards
from decision_state import actual, decisions

STREETS = ("blinds", "preflop", "flop", "turn", "river")
BOARD_COUNT = (0, 0, 3, 4, 5)
PAYMENTS = {"the ante", "small blind", "big blind", "bets", "raises", "calls"}


def build_replay(raw, seats, bb):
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
    frames, pot, street, action_count, checked = [], 0, -1, 0, 0
    start_total = sum(p["stack"] for p in players.values())
    rake = outcome["rake"]

    def add(kind, player=None, amount=None):
        frames.append(dict(
            event=dict(kind=kind, player=player, amount=amount),
            street=STREETS[street + 1],
            board=outcome["board"][:BOARD_COUNT[street + 1]],
            hero_cards=hole if street >= 0 else [],
            players={n: p.copy() for n, p in players.items()},
            pot=pot,
            action_count=action_count,
        ))

    def reveal(to_street):
        nonlocal street
        while street < to_street:
            street += 1
            if street > 0:
                for p in players.values():
                    p["bet"] = 0
            add("street")

    add("start")
    for action_street, name, kind, amount in outcome["actions"]:
        reveal(action_street)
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

        p = players[name]
        if kind in PAYMENTS:
            p["stack"] -= amount
            p["all_in"] = p["stack"] == 0
            if kind != "the ante":
                p["bet"] += amount
            pot += amount
        elif kind == "return":
            p["stack"] += amount
            p["bet"] = max(0, p["bet"] - amount)
            p["all_in"] = False
            pot -= amount
        elif kind == "collect":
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
    if pot != rake or any(p["stack"] != outcome["players"][n]["end"] for n, p in players.items()):
        raise ValueError("Recorded settlement does not reconcile")
    if rake:
        pot -= rake
        add("rake", amount=rake)
    # Show recorded public reveals only at the end; never backfill earlier frames.
    shown = {}
    for match in re.finditer(r"^([^\n]+): shows \[([^\]\n]+)\]", raw, re.MULTILINE):
        name = match[1]
        if name in players:
            shown[name] = list(dict.fromkeys(shown.get(name, []) + list(cards(match[2]))))
    if shown.get("Hero"):
        frames[-1]["hero_cards"] = list(dict.fromkeys(hole + shown.pop("Hero")))
    frames[-1]["shown_cards"] = shown
    return dict(raw=raw, seats=seats, frames=frames, bb=bb, checks=checked,
                decision_state=decision_state)


def load_replay(connection, hand_id):
    """Load one hand from any stored stage without changing the catalog."""
    row = connection.execute("SELECT raw, bb, stage FROM hands WHERE id=?", (hand_id,)).fetchone()
    if row is None:
        raise ValueError("No stored hand with that ID")
    seats = [
        dict(s) for s in connection.execute(
            "SELECT name, position, seat, stack FROM players WHERE hand_id=? ORDER BY seat",
            (hand_id,),
        )
    ]
    return dict(build_replay(row["raw"], seats, row["bb"]), stage=row["stage"])

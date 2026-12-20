"""Alpha 15 v1. SQL truth values: unknown stays NULL through negation."""

import json
import math
import re
from collections import defaultdict
from functools import lru_cache

DECISIONS = ("checks", "bets", "calls", "raises", "folds")
ROLES = (
    "any",
    "first",
    "open",
    "limp",
    "call",
    "3bet",
    "4bet",
    "last",
    "push",
    "reply",
    "aggressor",
)
RANGES = {
    "stack": "p.stack*1.0/nullif(h.bb,0)",
    "players": "(SELECT nullif(count(*),0) FROM players x WHERE x.hand_id=h.id)",
    "net": "h.net",
}
FLAGS = {
    "adjusted": "h.ev_status='adjusted'",
    "missing": "h.ev_status IN ('partial','unresolved')",
}
EVENTS = (
    "seen",
    "acted",
    "end",
    "exit",
    "ip",
    "oop",
    "middle",
    "split",
    "allin",
    "limped",
)
MODES = ("exact", "fragment", "ordered", "hero", "villain")


def require(test):
    if not test:
        raise ValueError("Invalid line filter")


def bounds(node):
    lo, hi = node.get("min"), node.get("max")
    for x in lo, hi:
        require(
            x is None
            or (type(x) in (float, int) and abs(x) < 1e15 and math.isfinite(x))
        )
    require(lo is None or hi is None or lo <= hi)
    return lo, hi


def compile_tree(tree, args):
    from research_filters import POSITION

    require(
        isinstance(tree, dict) and tree.get("v") == 1 and len(json.dumps(tree)) <= 24000
    )
    count = 0

    def visit(n, depth):
        nonlocal count
        count += 1
        require(count <= 48 and depth <= 5 and isinstance(n, dict))
        k = n.get("kind")
        require(isinstance(k, str))
        if k in ("and", "or", "not"):
            children = n.get("items")
            require(
                isinstance(children, list)
                and children
                and (k != "not" or len(children) == 1)
            )
            expr = (" " + k + " ").join(
                "(" + visit(c, depth + 1) + ")" for c in children
            )
            return ("NOT " if k == "not" else "") + expr
        if k == "showdown":
            from popup_stats import result_case

            return f"""(SELECT CASE ({result_case("lf")}) WHEN 'showdown' THEN 1 WHEN 'non_showdown' THEN 0 END
              FROM (SELECT 1) LEFT JOIN stats lf ON lf.hand_id=h.id AND lf.name='Hero' AND lf.stat='WTSD')"""
        if k in FLAGS:
            return FLAGS[k]
        if k in RANGES:
            lo, hi = bounds(n)
            terms = []
            for op, x in ((">=", lo), ("<=", hi)):
                if x is not None:
                    terms.append(RANGES[k] + op + "?")
                    args.append(x)
            require(terms)
            return " AND ".join(terms)
        if k == "position":
            require(n.get("value") in POSITION)
            args.append(n["value"])
            return "nullif(p.position,'')=?"
        if k == "card":
            require(re.fullmatch("[2-9TJQKA][shdc]", str(n.get("value"))))
            args.append(n["value"])
            return "CASE WHEN json_array_length(p.cards)=2 THEN EXISTS (SELECT 1 FROM json_each(p.cards) WHERE value=?) END"
        st = n.get("street", 0)
        require(type(st) is int and 0 <= st <= 3)
        if k == "line":
            require(n.get("position", "") in POSITION | {""})
            require("position" not in n or not n["position"] or n.get("mode") != "hero")
            require(
                n.get("mode") in MODES
                and isinstance(n.get("steps"), list)
                and 1 <= len(n["steps"]) <= 24
            )
            for step in n["steps"]:
                require(
                    isinstance(step, dict)
                    and step.get("who") in ("hero", "villain", "any")
                )
                require(step.get("action") in (*DECISIONS, "push", "any"))
                require(
                    step.get("unit", "bb")
                    in ("bb", "chips", "percent", "toBB", "toChips")
                )
                bounds(step)
        elif k in ("role", "heroRole"):
            require(n.get("role") in ROLES and n.get("position", "") in POSITION | {""})
            require(n["role"] != "aggressor" or st > 0)
            bounds(n)
        elif k in ("raises", "participants"):
            require(bounds(n) != (None, None))
        else:
            require(k in EVENTS)
        args.append(json.dumps(n, sort_keys=True, separators=(",", ":")))
        # Without sizing, actor binding or a non-Hero push we need no player subquery.
        if (
            k == "line"
            and not n.get("position")
            and all(
                bounds(e) == (None, None)
                and (
                    e["action"] != "push"
                    or n["mode"] == "hero"
                    or (n["mode"] != "villain" and e["who"] == "hero")
                )
                for e in n["steps"]
            )
        ):
            return "mbr_decisions(?,h.actions,p.stack)"
        return """mbr_line(?,h.actions,h.board,h.bb,(SELECT json_group_array(json_array(x.name,x.position,x.stack,x.paid,x.won,x.folded)) FROM players x WHERE x.hand_id=h.id))"""

    return visit(tree, 0)


def between(n, x):
    return (n.get("min") is None or x >= n["min"]) and (
        n.get("max") is None or x <= n["max"]
    )


def decode(actions, board, bb, players):
    roster = {name: row for name, *row in json.loads(players)}
    if (
        "Hero" not in roster
        or len(roster) < 2
        or not bb
        or any(not p[1] for p in roster.values())
    ):
        raise ValueError
    paid = defaultdict(int)
    street_paid = defaultdict(int)
    lines = [[] for _ in range(4)]
    roles = defaultdict(set)
    roles["any"] = set(roster)
    pot = raises = 0
    ended = {0: 0, 3: 1, 4: 2, 5: 3}[len(json.loads(board))]
    exit_st = ended
    pushed_price = set()
    events = json.loads(actions)
    if not events:
        raise ValueError
    for s, name, kind, amount in events:
        if name not in roster or kind not in (
            *DECISIONS,
            "the ante",
            "small blind",
            "big blind",
            "return",
            "collect",
        ):
            raise ValueError
        if kind == "collect":
            continue
        if kind == "return":
            amount = -amount
        paid[name] += amount
        if kind != "the ante":
            street_paid[s, name] += amount
        push = amount > 0 and paid[name] == roster[name][1]
        if push:
            roles["allin"].add(name)
        if kind in DECISIONS:
            lines[s].append((name, kind, push, amount, street_paid[s, name], pot))
            if name == "Hero" and kind == "folds":
                exit_st = s
            if kind in ("bets", "raises"):
                roles["aggressor", s].add(name)
                if push:
                    pushed_price.add(s)
                else:
                    pushed_price.discard(s)
            if push:
                roles["push", s].add(name)
            if kind == "calls" and s in pushed_price:
                roles["reply", s].add(name)
            if s == 0:
                if kind == "raises":
                    raises += 1
                    if raises == 1 and not roles["limp"]:
                        roles["open"].add(name)
                    if raises <= 3:
                        roles[("first", "3bet", "4bet")[raises - 1]].add(name)
                    roles["last"] = {name}
                if kind == "calls":
                    roles["call" if raises else "limp"].add(name)
        pot += amount
    return roster, lines, roles, raises, ended, exit_st, bb


def line_matches(n, line, bb, opponent=None):
    mode = n["mode"]
    steps = n["steps"]

    def matches(step, event):
        name, kind, push, added, target, pot = event
        if (
            mode not in ("hero", "villain")
            and step["who"] != "any"
            and (name == "Hero") != (step["who"] == "hero")
        ):
            return False
        if (
            opponent
            and mode != "villain"
            and step["who"] == "villain"
            and name != opponent
        ):
            return False
        if step["action"] not in (kind, "any") and not (
            push and step["action"] == "push"
        ):
            return False
        if step.get("min") is None and step.get("max") is None:
            return True
        unit = step.get("unit", "bb")
        if unit == "percent" and not pot:
            return None
        return between(
            step,
            {
                "bb": added / bb,
                "chips": added,
                "percent": 100 * added / (pot or 1),
                "toBB": target / bb,
                "toChips": target,
            }[unit],
        )

    if mode in ("hero", "villain"):
        names = {a[0] for a in line if (a[0] == "Hero") == (mode == "hero")}
        if opponent:
            names &= {opponent}
        candidates = ([e for e in line if e[0] == name] for name in names)
    elif mode == "fragment":
        candidates = (line[i : i + len(steps)] for i in range(len(line)))
    elif mode == "ordered":
        possible = {0: True}
        for event in line:
            for i, known in list(possible.items()):
                if i == len(steps):
                    continue
                ok = matches(steps[i], event)
                if ok is not False:
                    possible[i + 1] = possible.get(i + 1) or (known and ok)
        return possible.get(len(steps), False)
    else:
        candidates = [line]
    result = False
    for events in candidates:
        if len(events) != len(steps):
            continue
        checks = [matches(step, e) for step, e in zip(steps, events)]
        if False not in checks:
            if None not in checks:
                return True
            result = None
    return result


def evaluate(n, facts):
    roster, lines, roles, raises, end, exit_st, bb = facts
    k = n["kind"]
    s = n.get("street", 0)
    if k == "line":
        if n.get("position"):
            found = False
            for name, (position, *_) in roster.items():
                if name == "Hero" or (position and position != n["position"]):
                    continue
                match = line_matches(n, lines[s], bb, name)
                if position and match:
                    return True
                if match is not False:
                    found = None
            return found
        return line_matches(n, lines[s], bb)
    if k in ("role", "heroRole"):
        role = n["role"]
        key = (role, s) if role in ("aggressor", "push", "reply") else role
        if k == "heroRole":
            return "Hero" in roles[key]
        unknown = False
        for name in roles[key] - {"Hero"}:
            pos, stack, *_ = roster[name]
            if not between(n, min(stack, roster["Hero"][1]) / bb):
                continue
            if not n.get("position") or pos == n["position"]:
                return True
            if not pos:
                unknown = True
        return None if unknown else False
    if k == "raises":
        return between(n, raises)
    if k == "participants":
        return (
            between(
                n,
                len(
                    set(roster)
                    - {e[0] for line in lines[:s] for e in line if e[1] == "folds"}
                ),
            )
            if s <= end
            else None
        )
    if k == "split":
        live = [row for row in roster.values() if not row[4]]
        if any(x[4] is None or x[3] is None or x[2] is None for x in roster.values()):
            return None
        if len({row[2] for row in live}) > 1:
            return None
        return sum(row[3] > 0 for row in live) > 1
    if k == "allin":
        return bool(roles["allin"])
    if k == "limped":
        return raises == 0 and bool(roles["limp"])
    if k == "end":
        return end == s
    if k == "exit":
        return exit_st == s
    if k == "seen":
        return exit_st >= s
    order = list(dict.fromkeys(e[0] for e in lines[s]))
    if k == "acted":
        return "Hero" in order
    if "Hero" not in order or len(order) < 2 or not s:
        return None
    return k == (
        "ip" if order[-1] == "Hero" else "oop" if order[0] == "Hero" else "middle"
    )


def decisions(node, raw, stack):
    if not stack:
        return None
    events = json.loads(raw)
    if not events:
        return None
    street = node.get("street", 0)
    # Unsized ordered predicates are binary. Matching the earliest valid event
    # always leaves the longest possible suffix for the remaining steps.
    ordered = node["mode"] == "ordered"
    steps = node["steps"]
    cursor = 0
    line = []
    invested = 0
    for s, name, kind, amount in events:
        if s > street:
            break
        if kind == "collect":
            continue
        if name == "Hero":
            invested += -amount if kind == "return" else amount
        if s == street and kind in DECISIONS:
            push = name == "Hero" and amount > 0 and invested == stack
            if ordered:
                step = steps[cursor]
                who = step["who"]
                if who != "any" and (name == "Hero") != (who == "hero"):
                    continue
                action = step["action"]
                if action in ("any", kind) or (action == "push" and push):
                    cursor += 1
                    if cursor == len(steps):
                        return True
            else:
                line.append((name, kind, push, amount, None, None))
    if ordered:
        return False
    return line_matches(node, line, None)


def register(connection):
    facts = lru_cache(1)(decode)
    parse = lru_cache(48)(json.loads)

    def predicate(rule, *data):
        try:
            return evaluate(parse(rule), facts(*data))
        except (TypeError, ValueError, KeyError, IndexError, ZeroDivisionError):
            return None

    def simple(rule, raw, stack):
        try:
            return decisions(parse(rule), raw, stack)
        except (TypeError, ValueError, KeyError, IndexError):
            return None

    connection.create_function("mbr_decisions", 3, simple, deterministic=True)
    connection.create_function("mbr_line", 5, predicate, deterministic=True)

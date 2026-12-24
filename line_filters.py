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
LINE_EXPR="mbr_line(?,h.actions,h.board,h.bb,(SELECT json_group_array(json_array(x.name,x.position,x.stack,x.paid,x.won,x.folded)) FROM players x WHERE x.hand_id=h.id))"
DECISION_EXPR="mbr_decisions(?,h.actions,p.stack)"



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
    from research_filters import POSITION, HOLDINGS

    require(
        isinstance(tree, dict) and type(tree.get("v")) is int and tree.get("v") == 1 and len(json.dumps(tree)) <= 24000
    )
    count = 0

    def visit(n, depth):
        nonlocal count
        count += 1
        require(count <= 48 and depth <= 5 and isinstance(n, dict))
        k = n.get("kind")
        require(isinstance(k, str))
        if "v" in n:
            require(type(n["v"]) is int and n["v"] == 1)
        allowed={"kind","v"}
        if k in ("and","or","not"):
            allowed.add("items")
        elif k in ("card","holding","position"):
            allowed.add("value")
        elif k in RANGES or k in ("raises","participants"):
            allowed.update(("street","min","max"))
        elif k in FLAGS or k in EVENTS or k=="showdown":
            allowed.add("street")
        elif k in ("role","heroRole"):
            allowed.update(("role","street","position","min","max"))
        elif k=="line":
            allowed.update(("mode","street","steps","position","role","roleStreet","min","max"))
        else:
            require(False)
        require(not set(n)-allowed)
        if k in ("and", "or", "not"):
            children = n.get("items")
            require(
                isinstance(children, list)
                and children
                and (k != "not" or len(children) == 1)
            )
            # Fuse siblings with the same per-hand source. A mixed group
            # keeps SQL-native leaves indexable. Pure action groups now read
            # the roster / decode events once instead of once per condition.
            compiled=[]
            for child in children:
                start=len(args)
                sql=visit(child,depth+1)
                compiled.append((sql,args[start:],child))
                del args[start:]
            if k in ("and","or"):
                for predicate in (LINE_EXPR,DECISION_EXPR):
                    matches=[i for i,(sql,_,_) in enumerate(compiled) if sql==predicate]
                    if len(matches)>1:
                        fused=(predicate,[json.dumps(dict(kind=k,items=[compiled[i][2] for i in matches]),sort_keys=True,separators=(",",":"))],None)
                        compiled=[fused if i==matches[0] else item for i,item in enumerate(compiled) if i not in matches[1:]]
            for _,params,_ in compiled:
                args.extend(params)
            expr=(" "+k+" ").join("("+sql+")" for sql,_,_ in compiled)
            return ("NOT " if k=="not" else "")+expr
        if k == "showdown":
            from research_filters import showdown_bucket
            return f"(CASE {showdown_bucket()} WHEN 'showdown' THEN 1 WHEN 'non_showdown' THEN 0 END)"
        if k in FLAGS:
            return "CASE WHEN h.ev_status IN ('actual','river','adjusted','partial','unresolved') THEN "+FLAGS[k]+" END"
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
            return "mbr_dealt_has(h.raw,?)"
        if k == "holding":
            require(n.get("value") in HOLDINGS)
            args.append(n["value"])
            return "mbr_dealt_holding(h.raw)=?"
        st = n.get("street", 0)
        require(type(st) is int and 0 <= st <= 3)
        if k == "line":
            require(n.get("position", "") in POSITION | {""})
            require(n.get("role", "any") in ROLES)
            role_street=n.get("roleStreet", st)
            require(type(role_street) is int and 0 <= role_street <= 3)
            require(n.get("role") != "aggressor" or role_street > 0)
            bounds(n)
            require(
                n.get("mode") in MODES
                and isinstance(n.get("steps"), list)
                and 1 <= len(n["steps"]) <= 24
            )
            for step in n["steps"]:
                require(
                    isinstance(step, dict) and not set(step)-{"who","action","unit","min","max"}
                    and step.get("who") in ("hero", "villain", "any")
                )
                require(step.get("action") in (*DECISIONS, "push", "any"))
                require(
                    step.get("unit", "bb")
                    in ("bb", "chips", "percent", "toBB", "toChips")
                )
                bounds(step)
            if bound_line(n):
                require(n["mode"] == "villain" or
                        (n["mode"] != "hero" and any(step["who"] == "villain" for step in n["steps"])))
        elif k in ("role", "heroRole"):
            require(n.get("role") in ROLES and n.get("position", "") in POSITION | {""})
            require(n["role"] != "aggressor" or st > 0)
            bounds(n)
            if k == "heroRole":
                require(not n.get("position") and bounds(n) == (None,None))
        elif k in ("raises", "participants"):
            require(bounds(n) != (None, None))
        else:
            require(k in EVENTS)
        args.append(json.dumps(n, sort_keys=True, separators=(",", ":")))
        # Without sizing, actor binding or a non-Hero push we need no player subquery.
        if (
            k == "line"
            and not bound_line(n)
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
            return DECISION_EXPR
        return LINE_EXPR

    return visit(tree, 0)


def bound_line(n):
    return bool(n.get("position") or n.get("role") or n.get("min") is not None or n.get("max") is not None)


def role_key(role, street):
    return (role, street) if role in ("aggressor", "push", "reply") else role


def between(n, x):
    return (n.get("min") is None or x >= n["min"]) and (
        n.get("max") is None or x <= n["max"]
    )


def decode(actions, board, bb, players, *, allow_unknown_stack=False):
    roster = {name: row for name, *row in json.loads(players)}
    if (
        "Hero" not in roster
        or len(roster) < 2
        or not bb
        or (not allow_unknown_stack and any(not p[1] for p in roster.values()))
    ):
        raise ValueError
    from core import forced_ante_refund
    paid = defaultdict(int)
    antes = defaultdict(int)
    folded = set()
    stacks = {name: row[1] for name,row in roster.items()}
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
        # The parser records posts before the hole-card marker at -1.
        # Blinds are nevertheless preflop street contributions; antes are
        # part of the pot and total commitment but not the raise-to amount.
        if s == -1 and kind in ("the ante", "small blind", "big blind"):
            s=0
        if type(s) is not int or not 0 <= s <= 3 or type(amount) is not int or amount < 0:
            raise ValueError
        # Keep chip accounting literal, but do not manufacture a choice
        # when only a nominal settlement/fold remains in the raw export.
        pre_decision = False
        if s == 0 and kind in DECISIONS:
            hero_live = stacks[name] is None or paid[name] < stacks[name]
            pre_decision = hero_live and any(
                n != name and n not in folded and (
                    stack is None or paid[n] < stack or street_paid[0,n] > street_paid[0,name])
                for n,stack in stacks.items())
        if kind == "return":
            refund_ante = forced_ante_refund(s,name,amount,antes,paid,stacks,roles["acted",0],folded)
            amount = -amount
        else:
            refund_ante = False
        paid[name] += amount
        if kind == "the ante" or refund_ante:
            antes[name] += amount
        else:
            street_paid[s, name] += amount
        push = amount > 0 and paid[name] == roster[name][1]
        if push:
            roles["allin"].add(name)
        if kind in DECISIONS:
            lines[s].append((name, kind, push, amount, street_paid[s, name], pot))
            if kind == "folds":
                folded.add(name)
                if name == "Hero":
                    exit_st = s
            if s == 0 and not pre_decision:
                pot += amount
                continue
            if s == 0:
                roles["acted",0].add(name)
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
    return roster, lines, roles, raises, ended, exit_st, bb, actions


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


def logic(n, leaf):
    k=n["kind"]
    if k=="not":
        value=logic(n["items"][0],leaf)
        return None if value is None else not value
    if k not in ("and","or"):
        return leaf(n)
    unknown=False
    for child in n["items"]:
        value=logic(child,leaf)
        if value is (k=="or"):
            return value
        unknown |= value is None
    return None if unknown else k=="and"


def evaluate(n, facts):
    return logic(n,lambda leaf:evaluate_leaf(leaf,facts))


def evaluate_leaf(n, facts):
    roster, lines, roles, raises, end, exit_st, bb, raw = facts
    k = n["kind"]
    s = n.get("street", 0)
    if k == "line":
        if bound_line(n):
            found = False
            role = n.get("role","any")
            for name in roles[role_key(role,n.get("roleStreet",s))]-{"Hero"}:
                position, stack, *_ = roster[name]
                if n.get("position") and position and position != n["position"]:
                    continue
                if not between(n,min(stack,roster["Hero"][1])/bb):
                    continue
                match = line_matches(n, lines[s], bb, name)
                if match is True and (not n.get("position") or position):
                    return True
                if match is not False:
                    found = None
            return found
        return line_matches(n, lines[s], bb)
    if k in ("role", "heroRole"):
        role = n["role"]
        key = role_key(role, s)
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
        winners=sum(row[3] > 0 for row in live)
        if winners==1:
            return False
        if winners==0 or len({row[2] for row in live}) > 1:
            return None
        return True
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
    from postflop_context import contexts
    if not s:
        if k=="acted": return "Hero" in roles["acted",0]
        return None
    records=[x for x in contexts(raw,roster)[s] if x["actor"]=="Hero" and x["legal"]]
    if k=="acted": return bool(records)
    values={x["relative"] for x in records}-{"unknown"}
    return k in values if values else None



def decisions(node, raw, stack):
    if not stack:
        return None
    events = json.loads(raw)
    if not events:
        return None
    return logic(node,lambda leaf:decisions_leaf(leaf,events,stack))


def decisions_leaf(node,events,stack):
    street=node.get("street",0)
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

    from postflop_context import contexts, direct_shove
    def relative(raw, players, street, mode, position, action):
        try:
            roster={name: row for name,*row in json.loads(players)}
            checked=False
            for x in contexts(raw,roster)[street]:
                if x["actor"]!="Hero" or not x["legal"]:
                    continue
                kind=x["kind"]
                # A subsequent reraise is not itself a check-raise. Bind
                # only the first response to a wager after Hero checks.
                check_raise=checked and kind=="raises"
                if kind in ("folds","calls","raises","checks"):
                    checked=kind=="checks"
                if (action=="check_raise" and not check_raise
                        or action not in ("","check_raise") and kind!=action
                        or mode and x["relative"]!=mode):
                    continue
                if not position or x["players"]=="hu" and any(roster[n][0]==position for n in x["opponents"]):
                    return True
            return False
        except (ValueError,TypeError,KeyError,IndexError):return None
    def shove(raw, players, bb, field):
        try:
            roster={name: row for name,*row in json.loads(players)}
            n=direct_shove(raw,roster)
            if not n:return None
            return roster[n][0] if field=="position" else min(roster[n][1],roster["Hero"][1])/bb
        except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError):return None
    def aggressor(raw, players, stat):
        counts={"3bet":1,"Squeeze":1,"Cold call":1,"Call vs open":1,"Fold vs open":1,
                "Rejam":1,"4bet":2,"Fold vs 3bet":2,"Call vs 3bet":2,
                "Fold vs 4bet":3,"Call vs 4bet":3,"3Bet vs Steal":1,"Fold vs Steal":1,"Call vs Steal":1}
        target=counts.get(stat)
        if target is None:return None
        try:
            roster={name: row for name,*row in json.loads(players)}
            raises=0;last=None
            for st,n,k,_ in json.loads(raw):
                if st>0:break
                if n=="Hero" and k in DECISIONS and raises==target and last!="Hero":
                    return roster[last][0]
                if k=="raises":raises+=1;last=n
        except (ValueError,TypeError,KeyError,IndexError):return None
        return None
    connection.create_function("mbr_preflop_aggressor",3,aggressor,deterministic=True)
    from dealt_holding import has_card, holding
    connection.create_function("mbr_dealt_holding",1,holding,deterministic=True)
    connection.create_function("mbr_dealt_has",2,has_card,deterministic=True)
    connection.create_function("mbr_relative",6,relative,deterministic=True)
    connection.create_function("mbr_direct_shove",4,shove,deterministic=True)
    connection.create_function("mbr_decisions", 3, simple, deterministic=True)
    connection.create_function("mbr_line", 5, predicate, deterministic=True)

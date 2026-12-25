"""Detached pre-action snapshots for completed PokerCraft archives only."""

import json
import re
from copy import deepcopy
from types import SimpleNamespace

import core
from core import HEADER, TABLE, NUM, cards, integer
from final_facts import position_map


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _positions(ps, posts, button, size):
    bb, sb = posts.get("big blind"), posts.get("small blind")
    require(
        bb and bb != sb and 2 <= len(ps) <= size <= 9 and 1 <= button <= size,
        "invalid table or missing BB",
    )
    order = sorted(ps, key=lambda n: ps[n]["seat"])
    cut = order.index(bb) + 1
    others = [n for n in order[cut:] + order[:cut] if n not in (sb, bb)]
    proxy = SimpleNamespace(
        button=button,
        players={n: core.Player(p["seat"], p["start"]) for n, p in ps.items()},
    )
    position_map(proxy, sb, bb, others)
    for n, p in ps.items():
        pos = proxy.players[n].position
        p["position"] = (
            "UTG" if size == 5 and len(ps) == 5 and pos == "HJ" else pos or None
        )


def pots(players):
    """Layer paid chips at live all-in caps. Separate any unpaired top slice."""
    paid = {n: p["paid"] for n, p in players.items()}
    top, second = sorted(paid.values(), reverse=True)[:2]
    caps = {
        p["paid"]
        for p in players.values()
        if not p["stack"] and not p["folded"] and 0 < p["paid"] < second
    }
    layers = []
    low = 0
    for high in sorted(caps | ({second} if second else set())):
        parts = {n: min(v, high) - low for n, v in paid.items() if v > low}
        eligible = [n for n in parts if not players[n]["folded"]]
        layers.append(
            dict(cap=high, amount=sum(parts.values()), parts=parts, eligible=eligible)
        )
        low = high
    excess = {n: top - second for n, v in paid.items() if v > second}
    require(
        sum(x["amount"] for x in layers) + sum(excess.values()) == sum(paid.values()),
        "layer imbalance",
    )
    return dict(layers=layers, unmatched=excess)


def scenario(state, paid, folded=()):
    """Project supplied terminal gross totals, not a betting sequence or prediction."""
    ps = deepcopy(state["players"])
    folded = set(folded)
    require(set(paid) == set(ps) and folded <= set(ps), "scenario roster")
    for n, p in ps.items():
        v = paid[n]
        require(type(v) is int and p["paid"] <= v <= p["start"], "scenario payment")
        require(not p["folded"] or v == p["paid"], "folded investment")
        p["folded"] |= n in folded
        require(not p["folded"] or v < p["start"], "folded all-in")
        p.update(paid=v, stack=p["start"] - v)
    split = pots(ps)
    if split["unmatched"]:
        require(
            not any(
                p["stack"] and not p["folded"] and n not in split["unmatched"]
                for n, p in ps.items()
            ),
            "unanswered terminal wager",
        )
    matched = {n: p["paid"] - split["unmatched"].get(n, 0) for n, p in ps.items()}
    top = max(matched.values())
    require(
        top
        and all(
            (not p["folded"] and (not p["stack"] or matched[n] == top))
            or (p["folded"] and n not in split["unmatched"])
            for n, p in ps.items()
        ),
        "unmatched terminal call",
    )
    require(all(layer["eligible"] for layer in split["layers"]), "empty pot")
    return split


def settle(state, paid, awards, folded=()):
    """Account for explicit integer layer awards. No ranking, ICM or bounty policy."""
    split = scenario(state, paid, folded)
    stacks = {
        n: p["start"] - paid[n] + split["unmatched"].get(n, 0)
        for n, p in state["players"].items()
    }
    layers = split["layers"]
    require(len(awards) == len(layers), "missing awards")
    for layer, wins in zip(layers, awards):
        require(
            set(wins) <= set(layer["eligible"])
            and all(type(v) is int and v > 0 for v in wins.values())
            and sum(wins.values()) == layer["amount"],
            "illegal award",
        )
        for n, v in wins.items():
            stacks[n] += v
    require(
        sum(stacks.values()) == sum(p["start"] for p in state["players"].values()),
        "chip imbalance",
    )
    busts = {}
    for n, v in stacks.items():
        if v:
            continue
        i = max(i for i, pot in enumerate(layers) if n in pot["eligible"])
        busts[n] = dict(start=paid[n], last_layer=i, recipients=list(awards[i]))
    return dict(stacks=stacks, busts=busts, awards=deepcopy(awards), **split)


def _options(ps, name, price, step, acted):
    p = ps[name]
    opponents = [q for n, q in ps.items() if n != name and not q["folded"]]
    responsive = any(q["stack"] for q in opponents)
    facing = price if responsive else max((q["live"] for q in opponents), default=0)
    due = max(0, facing - p["live"])
    call = min(due, p["stack"])
    opened = name not in acted or price - acted[name] >= step
    can_raise = opened and responsive and p["stack"] > due
    maximum = p["live"] + p["stack"] if can_raise else None
    minimum = min(price + step, maximum) if can_raise else None
    legal = ["fold", "call"] if due else ["check"] if responsive else []
    if can_raise:
        legal.append("raise" if price else "bet")
    return dict(
        legal=legal,
        call=call,
        to_call=due,
        raise_right=opened,
        can_raise=can_raise,
        min_to=minimum,
        max_to=maximum,
        short_only=bool(can_raise and maximum < price + step),
        all_in_legal=bool(can_raise or call == p["stack"]),
    )


def _snapshot(
    meta, ps, actions, street, hole, board, price, step, acted, options, index
):
    stacks = {n: p["stack"] for n, p in ps.items()}
    starts = {n: p["start"] for n, p in ps.items()}
    pot = sum(p["paid"] for p in ps.values())
    require(sum(stacks.values()) + pot == sum(starts.values()), "chip imbalance")
    live = [n for n, p in ps.items() if not p["folded"]]
    covers = {n: [k for k in live if n != k and starts[n] >= starts[k]] for n in live}
    effective = {
        n: dict(
            start=min(starts[n], starts["Hero"]), behind=min(stacks[n], stacks["Hero"])
        )
        for n in live
        if n != "Hero"
    }
    unknown = [
        k for k in ("payouts", "bounty", "field_size", "fee_usd") if meta[k] is None
    ]
    if any(not p["position"] for p in ps.values()):
        unknown.append("positions")
    if not any(p["position"] in ("SB", "BTN/SB") for p in ps.values()):
        unknown.append("small_blind_seat")
    if hole is None or None in hole:
        unknown.append("hole")
    if None in board:
        unknown.append("board")
    if meta["stage"] == "unknown":
        unknown.append("stage")
    return deepcopy(
        dict(
            **meta,
            index=index,
            action_index=len(actions),
            street=street,
            board=board,
            hole=hole,
            players=ps,
            actions=actions,
            pot=pot,
            price=price,
            last_full_raise=step,
            acted_at=acted,
            all_in=[n for n in live if not stacks[n]],
            covers=covers,
            effective=effective,
            unknown=unknown,
            **options,
            **pots(ps),
        )
    )


def _cards(text, count):
    tokens = text.split()
    require(len(tokens) == count, "invalid card count")
    require(
        all(cards(x) == (x,) or x in ("??", "XX", "?") for x in tokens), "invalid card"
    )
    return [x if cards(x) else None for x in tokens]


def _closed(ps, acted, price, ending=False):
    live = [(n, p) for n, p in ps.items() if not p["folded"]]
    require(live, "everyone folded")
    if len(live) == 1:
        require(ending, "board after folds")
        return
    able = [(n, p) for n, p in live if p["stack"]]
    if len(able) > 1:
        require(
            all(n in acted and p["live"] == price for n, p in able),
            "unclosed betting round",
        )
    elif able:
        require(
            able[0][1]["live"] >= max(p["live"] for _, p in live), "unanswered all-in"
        )


def _replay(raw):
    body, marker, summary = raw.strip().partition("*** SUMMARY ***")
    require(
        marker and re.search(r"(?m)^Total pot [\d,]+ \| Rake [\d,]+", summary),
        "missing completion marker",
    )
    lines = body.splitlines()
    require(len(lines) >= 2, "missing header")
    m, t = HEADER.fullmatch(lines[0]), TABLE.fullmatch(lines[1])
    require(m and t, "unsupported header/table")
    sb, bb, ante = map(integer, m.group(5, 6, 7))
    size, button = int(t[2]), int(t[3])
    require(bb > 0 and sb <= bb, "invalid blind")
    meta = dict(
        version=1,
        hand_id="BR" + m[1],
        tournament_id=m[2],
        buyin_usd=m[3],
        level=int(m[4]),
        played=m[8],
        stage={5: "rush", 9: "final"}.get(size, "unknown"),
        table_size=size,
        button=button,
        sb=sb,
        bb=bb,
        ante=ante,
        payouts=None,
        bounty=None,
        fee_usd=None,
    )
    ps, posts, acted = {}, {}, {}
    antes = {}
    actions = []
    street = hole = None
    board = []
    price = index = collected = 0
    step = bb
    finished = False
    for line in lines[2:]:
        refund_is_ante = False
        if not line.strip():
            continue
        if x := re.fullmatch(r"Seat (\d+): (.+) \(" + NUM + r" in chips\)", line):
            seat, stack = int(x[1]), integer(x[3])
            require(
                not street
                and x[2] not in ps
                and 1 <= seat <= size
                and stack > 0
                and all(p["seat"] != seat for p in ps.values()),
                "duplicate/late/invalid seat",
            )
            ps[x[2]] = dict(
                seat=seat, start=stack, stack=stack, paid=0, live=0, folded=False
            )
            continue
        if line == "*** HOLE CARDS ***":
            require("Hero" in ps and not street, "missing Hero or duplicate deal")
            require(not ante or set(antes) == set(ps), "missing ante")
            # Explicit terminal summary seat marking is allowed to recover a
            # blind assignment only when forced ante left no stack to post.
            seat_ids={n:p["seat"] for n,p in ps.items()}
            exhausted={n for n,p in ps.items() if p["start"]>0 and p["start"]==antes.get(n) and not p["stack"]}
            inferred=set()
            for role in ("small blind", "big blind"):
                if role not in posts:
                    owner=core.exhausted_blind_seat(summary,seat_ids,exhausted,role)
                    if owner:
                        posts[role]=owner
                        inferred.add(role)
            core.validate_inferred_blinds(seat_ids,button,size,posts.get("small blind"),posts.get("big blind"),inferred)
            require(size == 9 or "small blind" in posts, "missing SB")
            _positions(ps, posts, button, size)
            meta.update(participants=len(ps), field_size=len(ps) if size == 9 else None)
            cursor = ps[posts["big blind"]]["seat"]
            street = "preflop"
            price = bb
            continue
        if line.startswith("Dealt to "):
            require(street == "preflop" and not acted, "late deal")
            if x := re.fullmatch(r"Dealt to Hero \[([^]]+)\]\s*", line):
                require(hole is None, "duplicate deal")
                hole = _cards(x[1], 2)
                require(hole[0] is None or hole[0] != hole[1], "duplicate card")
            continue
        if x := re.match(r"\*\*\* (FLOP|TURN|RIVER) \*\*\*", line):
            _closed(ps, acted, price)
            new = x[1].lower()
            require(
                {"preflop": "flop", "flop": "turn", "turn": "river"}.get(street) == new,
                "invalid street",
            )
            exposed = _cards(
                " ".join(re.findall(r"\[([^]]*)\]", line)),
                {"flop": 3, "turn": 4, "river": 5}[new],
            )
            require(exposed[: len(board)] == board, "changed board")
            known = [c for c in exposed + (hole or []) if c]
            require(len(set(known)) == len(known), "duplicate card")
            cursor = button
            board, street = exposed, new
            price, step = 0, bb
            acted.clear()
            for q in ps.values():
                q["live"] = 0
            continue
        if line in ("*** SHOWDOWN ***", "*** SHOW DOWN ***"):
            finished = True
            continue
        if ": shows " in line:
            continue
        if line.endswith(": mucks hand"):
            name=line[:-len(": mucks hand")]
            require(street=="river" and name in ps and not ps[name]["folded"] and sum(not p["folded"] for p in ps.values())>1,"muck outside completed showdown")
            _closed(ps,acted,price,ending=True)
            finished=True
            continue
        if x := re.fullmatch(r"(.+) collected " + NUM + r" from pot", line):
            require(x[1] in ps and not ps[x[1]]["folded"], "invalid collector")
            finished = True
            collected += integer(x[2])
            continue
        if x := re.fullmatch(r"Uncalled bet \(" + NUM + r"\) returned to (.+)", line):
            name, kind, delta = x[2], "return", -integer(x[1])
            require(
                name in ps
                and not ps[name]["folded"]
                and delta < 0  # Refunds can include an unmatched ante.
                and all(q["folded"] or not q["stack"] for n, q in ps.items() if n != name)
                and ps[name]["paid"] + delta
                >= max((p["paid"] for n, p in ps.items() if n != name), default=0),
                "invalid return",
            )
            refund_is_ante = core.forced_ante_refund(
                0 if street == "preflop" else -1, name, -delta,
                {n: antes.get(n, 0) for n in ps}, {n: q["paid"] for n, q in ps.items()},
                {n: q["start"] for n, q in ps.items()}, acted,
                [n for n, q in ps.items() if q["folded"]],
            )
            if refund_is_ante:
                antes[name] += delta
        else:
            name, _, text = line.partition(": ")
            require(
                name in ps and not finished, "unknown player or event after showdown"
            )
            p = ps[name]
            if x := re.fullmatch(
                r"posts (the ante|small blind|big blind) "
                + NUM
                + r"( and is all-in)?",
                text,
            ):
                kind, delta = x[1], integer(x[2])
                require(
                    not street
                    and delta
                    == min(
                        p["stack"],
                        {"the ante": ante, "small blind": sb, "big blind": bb}[kind],
                    ),
                    "invalid post",
                )
                require(not x[3] or delta==p["stack"],"forced all-in inconsistent with stack")
                if kind == "the ante":
                    require(name not in antes, "duplicate ante")
                    antes[name] = delta
                else:
                    require(kind not in posts, "duplicate blind")
                    posts[kind] = name
            else:
                x = re.fullmatch(
                    r"(folds|checks|calls|bets|raises)(?: "
                    + NUM
                    + r")?(?: to "
                    + NUM
                    + r")?( and is all-in)?",
                    text,
                )
                require(x and street, "unsupported action")
                kind = x[1]
                forced = (
                    not p["stack"]
                    and kind == "folds"
                    and street == "preflop"
                    and name not in acted
                )
                require(not p["folded"] and (p["stack"] or forced), "inactive actor")
                require(name not in acted or acted[name] < price, "duplicate action")
                if size == 9 and not forced:
                    # Final tables have no Rush fast-fold queue. A missing fold can
                    # leave pot totals unchanged while corrupting ranges and coverage.
                    pending = [
                        n
                        for n, q in ps.items()
                        if not q["folded"]
                        and q["stack"]
                        and (n not in acted or acted[n] < price)
                    ]
                    require(
                        pending
                        and name
                        == min(
                            pending, key=lambda n: (ps[n]["seat"] - cursor - 1) % size
                        ),
                        "missing or out-of-turn action",
                    )
                    cursor = p["seat"]
                opt = _options(ps, name, price, step, acted)
                if name == "Hero" and not forced and opt["legal"]:
                    yield _snapshot(
                        meta,
                        ps,
                        actions,
                        street,
                        hole,
                        board,
                        price,
                        step,
                        acted,
                        opt,
                        index,
                    )
                    index += 1
                require(
                    (kind == "raises") == (x[3] is not None)
                    and (kind in ("checks", "folds")) == (x[2] is None),
                    "invalid amount format",
                )
                amount = integer(x[2] or "0")
                delta = integer(x[3]) - p["live"] if x[3] else amount
                if kind == "checks":
                    require(not opt["call"], "check facing bet")
                if kind == "calls":
                    require(
                        delta > 0
                        and delta in (opt["call"], min(p["stack"], price - p["live"])),
                        "invalid call",
                    )
                if kind == "folds":
                    p["folded"] = True
                if kind in ("bets", "raises"):
                    target = p["live"] + delta
                    require(
                        kind[:-1] in opt["legal"]
                        and target - price == amount
                        and opt["min_to"] <= target <= opt["max_to"],
                        "invalid raise",
                    )
                    step = max(step, target - price)
                    price = target
                require(not x[4] or delta == p["stack"], "incorrect all-in")
                acted[name] = price
        p = ps[name]
        require(-p["paid"] <= delta <= p["stack"], "invalid contribution")
        p["stack"] -= delta
        p["paid"] += delta
        if kind != "the ante" and not refund_is_ante:
            p["live"] = max(0, p["live"] + delta)
        if kind == "return" and not refund_is_ante:
            price = max(q["live"] for q in ps.values())
        actions.append(dict(street=street, player=name, kind=kind, delta=delta))
    require(street, "missing deal")
    _closed(ps, acted, price, ending=True)
    require(
        street == "river" or sum(not p["folded"] for p in ps.values()) == 1,
        "incomplete runout",
    )
    total = re.search(r"(?m)^Total pot " + NUM + r" \| Rake " + NUM, summary)
    require(
        total
        and integer(total[1])
        == sum(q["paid"] for q in ps.values())
        == collected + integer(total[2]),
        "pot imbalance",
    )


def decisions(raw):
    """Validate through the end of one archive; return all independent snapshots."""
    return list(_replay(raw))


def decision(raw, index):
    """Stop before applying the selected action. Use decisions for whole-hand checks."""
    for s in _replay(raw):
        if s["index"] == index:
            return s
    raise IndexError(index)


def actual(raw):
    """Isolated outcome path. Never called by snapshot construction."""
    h = core.parse(raw)
    return dict(
        hand_id=h.id,
        tournament_id=h.tournament,
        pot=h.pot,
        rake=h.rake,
        board=list(h.board),
        lock_board=None if h.lock_board is None else list(h.lock_board),
        folded=[n for n,p in h.players.items() if p.folded],
        actions=h.actions,
        reveals=h.reveals,
        ante_refunds=h.ante_refunds,
        players={
            n: dict(
                cards=list(p.cards),
                won=p.won,
                net=p.won - p.paid,
                end=p.stack + p.won - p.paid,
            )
            for n, p in h.players.items()
        },
    )


def batch(hands):
    """Yield one envelope per raw, including failures. No deduplication."""
    for i, raw in enumerate(hands):
        try:
            states = decisions(raw)
        except (ValueError, KeyError, IndexError) as exc:
            yield dict(row=i, states=None, error=str(exc))
        else:
            yield dict(row=i, states=states, error=None)


def dumps(state):
    return json.dumps(state, sort_keys=True, allow_nan=False)

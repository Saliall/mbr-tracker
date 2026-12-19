"""Offline, complete-table MBR math. Money in USD, chairs clockwise from index 0."""

import json
from math import isfinite, fsum
from pathlib import Path
from dataclasses import dataclass

RULES = json.loads(Path(__file__).with_name("rules.json").read_text("utf8"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def economy(buyin):
    data = RULES["limits"].get(f"{buyin:g}")
    require(data and float(buyin) == float(f"{buyin:g}"), "unsupported limit")
    counts = data["counts"]
    d = RULES["denominator"]
    require(sum(counts) == d and min(counts) >= 0, "bad frequencies")
    cents = sum(round(a * 100) * b for a, b in zip(data["usd"], counts, strict=True))
    return tuple(data["payouts"]), cents / (100 * d)


@dataclass(frozen=True)
class State:
    places: tuple
    usd: tuple
    bi: tuple


def icm(stacks, buyin, payouts=None):
    s = tuple(stacks)
    prizes = tuple(payouts) if payouts is not None else economy(buyin)[0]
    require(
        0 < buyin < float("inf")
        and prizes
        and all(isfinite(x) and x >= 0 for x in prizes),
        "invalid payouts or buy-in",
    )
    require(
        1 <= len(s) <= 18
        and all(isfinite(x) and x >= 0 for x in s)
        and 0 < sum(s) <= 2**53,
        "invalid table",
    )
    alive = [i for i, x in enumerate(s) if x]
    cols = len(prizes)
    p = [[0.0] * cols for _ in s]
    layer = {0: 1.0}
    for rank in range(min(cols, len(alive))):
        nxt = {}
        for mask, prob in layer.items():
            left = [i for i in alive if not mask & (1 << i)]
            total = sum(s[i] for i in left)
            for i in left:
                mass = prob * s[i] / total
                p[i][rank] += mass
                if rank + 1 < cols:
                    key = mask | (1 << i)
                    nxt[key] = nxt.get(key, 0.0) + mass
        layer = nxt
    money = tuple(fsum(a * b for a, b in zip(row, prizes)) for row in p)
    return State(tuple(map(tuple, p)), money, tuple(x / buyin for x in money))


def risk(stacks, buyin, i, j):
    require(
        i != j
        and 0 <= min(i, j)
        and max(i, j) < len(stacks)
        and min(stacks[i], stacks[j]) > 0,
        "invalid pair",
    )
    base = icm(stacks, buyin).usd[i]
    size = min(stacks[i], stacks[j])
    n = sum(x > 0 for x in stacks)

    def value(delta):
        s = list(stacks)
        s[i] += delta
        s[j] -= delta
        if not s[i]:
            return economy(buyin)[0][n - 1] if n <= 3 else 0
        return icm(s, buyin).usd[i]

    loss, gain = base - value(-size), value(size) - base
    require(min(loss, gain) > 0, "degenerate risk")
    return loss / gain, loss / (loss + gain) - 0.5


@dataclass(frozen=True)
class Outcome:
    stacks: tuple
    pots: tuple
    ranks: dict
    shares: tuple


def settle(stacks, paid, scores, *, stage, button=None, eligible=None, odd_order=None):
    """Scores higher wins, None folded. Chips integral. No inference from actual hole cards."""
    n = len(stacks)
    ids = range(n)
    require(n == len(scores) == len(paid) and 2 <= n <= 18, "shape")
    require(
        all(
            type(x) is int and type(y) is int and 0 <= y <= x
            for x, y in zip(stacks, paid)
        )
        and sum(stacks) > 0,
        "chip inputs",
    )
    require(all(x is None or isfinite(x) for x in scores), "invalid score")
    require(button is None or button in ids, "button")
    require(
        all(
            not (stacks[i] and paid[i] == stacks[i] and scores[i] is None) for i in ids
        ),
        "folded all-in",
    )
    high, matched = sorted(paid, reverse=True)[:2]
    require(high > 0 and any(stacks[i] and scores[i] is not None for i in ids),
            "missing terminal pot or survivor")
    require(all(paid[i] <= matched or scores[i] is not None for i in ids),
            "folded unmatched bet")
    require(all(scores[i] is None or paid[i] == stacks[i] or paid[i] == high for i in ids),
            "unanswered wager")
    end = [a - b for a, b in zip(stacks, paid)]
    pots, last = [], {}
    prev = 0
    # Dead chips add value but never create another odd-chip allocation.
    if high > matched:
        end[paid.index(high)] += high - matched
    caps = {paid[i] for i in ids if scores[i] is not None and 0 < paid[i] < matched}
    for cap in sorted(caps | ({matched} if matched else set())):
        contributors = [i for i in ids if paid[i] >= cap]
        amount = sum(max(0, min(x, cap) - prev) for x in paid)
        prev = cap
        live = [i for i in contributors if scores[i] is not None]
        require(live, "unresolved pot")
        top = max(scores[i] for i in live)
        winners = tuple(i for i in live if scores[i] == top)
        part, odd = divmod(amount, len(winners))
        if odd:
            require(
                odd_order is not None and sorted(odd_order) == list(ids),
                "provide odd chip priority",
            )
            winners = tuple(sorted(winners, key=odd_order.index))
        for pos, i in enumerate(winners):
            end[i] += part + (pos < odd)
        for i in contributors:
            last[i] = winners
        pots.append((cap, amount, winners))
    require(sum(end) == sum(stacks), "conservation")
    bust = [i for i in ids if stacks[i] and not end[i]]
    if len(set(stacks[i] for i in bust)) < len(bust):
        require(button is not None, "button needed for equal stacks")
    bust.sort(key=lambda i: (-stacks[i], (i - (button or 0) - 1) % n))
    left = sum(x > 0 for x in end)
    ranks = dict(zip(bust, range(left + 1, left + 1 + len(bust))))
    require(stage in ("final", "rush", "transition"), "stage")
    require(stage != "final" or left + len(bust) <= 9, "too many finalists")
    if stage == "transition":
        require(
            eligible is not None and set(eligible) <= set(bust),
            "confirm eligible transition knockouts",
        )
        targets = set(eligible)
    else:
        require(eligible is None, "eligibility only for transition")
        targets = bust if stage == "final" else []
    shares = [0.0] * n
    for i in targets:
        for j in last[i]:
            shares[j] += 1 / len(last[i])
    return Outcome(tuple(end), tuple(pots), ranks, tuple(shares))


def future(stacks, buyin):
    """Approximation only: distribute future KO expectation by chip fraction."""
    icm_total = sum(stacks)
    require(
        isfinite(icm_total) and icm_total > 0 and min(stacks) >= 0 and sum(x > 0 for x in stacks) <= 9,
        "final only",
    )
    pool = (sum(x > 0 for x in stacks) - 1) * economy(buyin)[1]
    return tuple(pool * x / icm_total for x in stacks)


@dataclass(frozen=True)
class Branch:
    probability: float
    paid: tuple
    scores: tuple
    odd_order: tuple | None = None


def checked(branches):
    rows = tuple(branches)
    require(
        all(0 <= r.probability <= 1 for r in rows)
        and abs(fsum(r.probability for r in rows) - 1) < 1e-12,
        "branch probabilities",
    )
    return rows


def awarded(out, i, prizes):
    k = out.ranks.get(i, 0)
    return prizes[k - 1] if 0 < k <= len(prizes) else 0.0


def evaluate(stacks, buyin, hero, actions, *, button=None):
    """Final only. Action -> distribution of hypothetical terminal hand outcomes."""
    prizes, mu = economy(buyin)
    require(0 <= hero < len(stacks) and stacks[hero] > 0 and actions, "hero/actions")
    before = icm(stacks, buyin).usd[hero]
    results = {}
    for name, branches in actions.items():
        require(name in ("fold", "call", "raise", "shove", "check", "bet"), "action")
        chips = prize = now = later = 0.0
        for b in checked(branches):
            out = settle(
                stacks,
                b.paid,
                b.scores,
                stage="final",
                button=button,
                odd_order=b.odd_order,
            )
            require(
                (b.scores[hero] is None) == (name == "fold"), "inconsistent hero fold"
            )
            p = b.probability
            chips += p * (out.stacks[hero] - stacks[hero])
            prize += p * (icm(out.stacks, buyin).usd[hero] + awarded(out, hero, prizes))
            now += p * mu * out.shares[hero]
            later += p * future(out.stacks, buyin)[hero]
        results[name] = dict(
            chip_ev=chips,
            prize_icm_usd=prize,
            prize_delta_usd=prize - before,
            immediate_usd=now,
            future_usd=later,
            future_model="chip_proportional_approximation",
            total_modeled_usd=prize + now + later,
        )
    return results


def fgs(stacks, buyin, button, levels, policy):
    """Experimental prize only. Button is first simulated dealer. Per-player ante first."""
    prizes, _ = economy(buyin)
    n = len(stacks)
    require(
        0 <= button < n and stacks[button] > 0 and sum(x > 0 for x in stacks) <= 9,
        "dealer/final",
    )

    def visit(s, d, t):
        seats = [(d + k) % n for k in range(n) if s[(d + k) % n]]
        if t == len(levels) or len(seats) == 1:
            return icm(s, buyin).usd
        sb, bb, ante = levels[t]
        require(0 <= sb <= bb and bb > 0 and ante >= 0, "blinds")
        small, big = seats[:2] if len(seats) == 2 else seats[1:3]
        forced = tuple(
            min(x, ante + sb * (i == small) + bb * (i == big)) for i, x in enumerate(s)
        )
        values = [0.0] * n
        for b in checked(policy(s, d, small, big, forced, t)):
            require(all(a >= f for a, f in zip(b.paid, forced)), "mandatory posts")
            out = settle(
                s, b.paid, b.scores, stage="final", button=d, odd_order=b.odd_order
            )
            nxt = next(i for i in seats[1:] + seats[:1] if out.stacks[i])
            tail = visit(out.stacks, nxt, t + 1)
            for i, x in enumerate(tail):
                values[i] += b.probability * (x + awarded(out, i, prizes))
        return tuple(values)

    return visit(tuple(stacks), button, 0)


def evaluate_state(state, actions, *, complete=False, profile=None):
    """Final only. Branch paid/scores are keyed by name, odd_order uses names.
    The caller confirms the full roster and GG-EU terms. Never read a hand suffix.
    Terminal projections do not validate an entire hypothetical betting sequence.
    """
    from decision_state import scenario

    require(complete is True and profile == "GG-EU", "confirm roster and payout profile")
    ps = state["players"]
    require(state["stage"] == "final" and state["table_size"] == 9
            and 2 <= len(ps) <= 9 and state["field_size"] == state["participants"] == len(ps)
            and "Hero" in ps, "incomplete Final table")
    names = sorted(ps, key=lambda n: ps[n]["seat"])
    seats = [ps[n]["seat"] for n in names]
    require(len(set(seats)) == len(names) and all(1 <= i <= 9 for i in seats)
            and 1 <= state["button"] <= 9, "invalid seats")
    # For a dead button, use the preceding occupied chair for clockwise priority.
    button = sum(i <= state["button"] for i in seats) - 1
    stacks = tuple(ps[n]["start"] for n in names)
    require(all(p["start"] > 0 and p["stack"] >= 0 and p["paid"] >= 0
                and p["stack"] + p["paid"] == p["start"] for p in ps.values())
            and sum(p["paid"] for p in ps.values()) == state["pot"], "inconsistent prefix")
    hero = ps["Hero"]
    converted = {}
    for action, rows in actions.items():
        require(action in state["legal"] or (action == "shove" and state["all_in_legal"]),
                "illegal action")
        converted[action] = []
        for b in rows:
            require(set(b.scores) == set(b.paid) == set(names), "missing branch data")
            folds = {n for n in names if b.scores[n] is None}
            require(all(not p["folded"] or n in folds for n, p in ps.items()), "revived fold")
            scenario(state, b.paid, folds)
            extra = b.paid["Hero"] - hero["paid"]
            if action == "fold":
                require(extra == 0, "fold adds chips")
            elif action == "shove":
                require(extra == hero["stack"], "incomplete shove")
            elif action in ("raise", "bet"):
                require(extra + hero["live"] >= state["min_to"], "short raise")
            elif action == "call":
                require(extra >= state["call"], "short call")
            odd = None if b.odd_order is None else tuple(names.index(n) for n in b.odd_order)
            converted[action].append(Branch(b.probability, tuple(b.paid[n] for n in names),
                                            tuple(b.scores[n] for n in names), odd))
    return evaluate(stacks, float(state["buyin_usd"]), names.index("Hero"), converted,
                    button=button % len(names))

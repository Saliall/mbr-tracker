"""Opt-in, offline Final calculation facade. Archive outcomes are not inputs."""
from decimal import Decimal, InvalidOperation
from math import fsum
from fractions import Fraction

from decision_state import decisions
from mbr_math import RULES, awarded, icm, settle

MODEL = "mbr-final-0.3.0-a1"
EU = "gg-eu-mbr-2026-12-19"


def decimal(value):
    try:
        x = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("Invalid numeric input") from None
    if not x.is_finite() or not 0 <= x <= 10_000_000:
        raise ValueError("Number outside the supported range")
    return x


def profile(buyin, config):
    """USD prize schedule and full bounty probability mass; no implicit defaults."""
    if not isinstance(config,dict):
        raise ValueError("Explicit rules profile must be an object")
    stake = decimal(buyin)
    if not stake:
        raise ValueError("Invalid tournament buy-in")
    if config.get("official") == EU:
        deck = RULES["limits"].get(format(stake.normalize(), "f"))
        if not deck:
            raise ValueError("No matching GG EU limitation table")
        payouts = deck["payouts"]
        outcomes = list(zip(deck["usd"], (Decimal(n) / RULES["denominator"] for n in deck["counts"]), strict=True))
        meta = dict(id=EU, room="GGPoker EU", source=RULES["source"],
                    verified="Official publication snapshot; historical effective period unknown",
                    valid_from=None, valid_to=None)
    elif config.get("room") and config.get("payouts") and config.get("outcomes"):
        payouts, outcomes = config["payouts"], config["outcomes"]
        meta = dict(id="custom-v1", room=str(config["room"])[:80],
                    source="User entry", verified="User-supplied, not independently verified",
                    valid_from=str(config.get("valid_from") or "")[:30] or None,
                    valid_to=str(config.get("valid_to") or "")[:30] or None)
    else:
        raise ValueError("Explicit payout and bounty profile is required")
    if not isinstance(payouts, list) or not 1 <= len(payouts) <= 9 or not isinstance(outcomes, list) or not 1 <= len(outcomes) <= 256:
        raise ValueError("Enter 1–9 prizes and 1–256 bounty outcomes")
    prizes = tuple(decimal(x) for x in payouts)
    if not prizes[0] or sorted(prizes, reverse=True) != list(prizes):
        raise ValueError("Payouts must be nonincreasing and first prize positive")
    mass = []
    for row in outcomes:
        if not isinstance(row, (tuple, list)) or len(row) != 2:
            raise ValueError("Each bounty requires an amount and probability")
        x, p = map(decimal, row)
        if p > 1 or p.as_tuple().exponent < -16:
            raise ValueError("Use probability from 0 to 1, with at most 16 decimal places")
        mass.append((x, p))
    if sum(Fraction(p) for _, p in mass) != 1:
        raise ValueError("Bounty probabilities must sum to exactly 1")
    if len({x for x, _ in mass}) != len(mass):
        raise ValueError("Duplicate bounty amounts; combine their probabilities")
    mu = sum(x*p for x, p in mass)
    return dict(meta, model=MODEL, format="Mystery Battle Royale", currency="USD", buyin=float(stake),
                payouts=tuple(map(float, prizes)), outcomes=[[str(x), str(p)] for x, p in mass],
                mean=float(mu), variance=float(sum((x-mu)**2*p for x,p in mass)))


def prefix(raw, index):
    # Validate that the input really is a complete archive. No suffix cards,
    # payoff, or later actions are copied into the decision snapshot.
    states = decisions(raw)
    if type(index) is not int or not 0 <= index < len(states):
        raise ValueError("No such recorded Hero decision")
    s = states[index]
    if s["stage"] != "final":
        raise ValueError("Decision models support Final only")
    return s


def roster(state, complete):
    p = state["players"]
    if complete is not True:
        raise ValueError("Confirm that the full remaining tournament roster is recorded")
    if (state["stage"] != "final" or state["table_size"] != 9
            or not 2 <= len(p) <= 9
            or len(p) != state["field_size"] or len(p) != state["participants"]):
        raise ValueError("Incomplete Final roster")
    names = sorted(p, key=lambda n: p[n]["seat"])
    return names, tuple(p[n]["start"] for n in names)


def describe(state, config, complete):
    names, start = roster(state, complete)
    rule = profile(state["buyin_usd"], config)
    values = icm(start, rule["buyin"], rule["payouts"]).usd
    return dict(rule=rule, field_size=len(names), phase=state["street"], pot=state["pot"],
                players=[dict(name=n, **state["players"][n], initial_icm=values[i],
                              effective=state["effective"].get(n)) for i,n in enumerate(names)],
                notes=["ICM baseline uses hand-start stacks, not behind stacks with pot money removed.",
                       "Roster completeness is explicitly confirmed by the analyst.",
                       "No future bounty is included by default."])


def resolve(stacks, paid, scores, rule, *, button, odd_order=None, future=False):
    out = settle(stacks, paid, scores, stage="final", button=button, odd_order=odd_order)
    prizes = rule["payouts"]
    rem = icm(out.stacks, rule["buyin"], prizes).usd
    values = tuple(x + awarded(out, i, prizes) for i,x in enumerate(rem))
    budget = fsum(prizes[:len(stacks)])
    if abs(fsum(values) - budget) > 1e-8 * max(1, budget):
        raise ValueError("Payout conservation failed")
    mu = rule["mean"]
    later = None
    if future:
        pool = (sum(x > 0 for x in out.stacks) - 1) * mu
        later = tuple(pool * x / sum(stacks) for x in out.stacks)
    return dict(stacks=out.stacks, prize_values=values, shares=out.shares,
                bounty_values=tuple(s * mu for s in out.shares), future_values=later,
                ranks=out.ranks, pots=out.pots)

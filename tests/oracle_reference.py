"""Independent exact reference: permutations and individual chip layers."""
from fractions import Fraction
from itertools import permutations


def icm_reference(stacks, prizes):
    active = [i for i, x in enumerate(stacks) if x]
    values = [Fraction(0) for _ in stacks]
    for order in permutations(active, min(len(active), len(prizes))):
        probability = Fraction(1)
        remaining = sum(stacks)
        for i in order:
            probability *= Fraction(stacks[i], remaining)
            remaining -= stacks[i]
        for i, prize in zip(order, prizes):
            values[i] += probability * prize
    return values


def settlement_reference(stacks, paid, scores):
    """Integer chips; ascending seat odd priority; split last-pot bounty."""
    end = [s - p for s, p in zip(stacks, paid)]
    groups = {}
    for level in range(1, max(paid) + 1):
        contributors = [i for i, p in enumerate(paid) if p >= level]
        if len(contributors) == 1:
            end[contributors[0]] += 1
            continue
        live = tuple(i for i in contributors if scores[i] is not None)
        if not live:
            raise ValueError("empty eligible layer")
        groups[live] = groups.get(live, 0) + len(contributors)
    last = {}
    for live, amount in groups.items():
        winners = [i for i in live if scores[i] == max(scores[j] for j in live)]
        q, rem = divmod(amount, len(winners))
        for k, i in enumerate(winners):
            end[i] += q + (k < rem)
        for i in live:
            last[i] = winners
    shares = [Fraction(0) for _ in stacks]
    for i, x in enumerate(end):
        if stacks[i] and not x:
            for j in last[i]:
                shares[j] += Fraction(1, len(last[i]))
    return tuple(end), shares
